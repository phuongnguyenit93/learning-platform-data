# Meter Explosion from Dynamic Tags and Memory Impact

Micrometer manages meters in a `MeterRegistry` using an identity consisting of the meter name and tag set. When an application records repeatedly to the same identity, the registry can return the already-registered meter. However, if each request produces a new tag value—such as a user ID, request ID, session ID, timestamp, or a URL containing resource identifiers—each new combination can create another meter.

This phenomenon is called **high cardinality**. It causes the number of meters in the JVM to grow with traffic and data diversity, driving up heap memory, garbage collection, registration/lookup time, export payload size, and monitoring backend storage costs. For a `Timer` or `DistributionSummary` with histograms, a single logical meter can also be exported as multiple time series.

Within the **OBSERVABILITY_INSTRUMENTATION_MICROMETER** module, this lesson explains how dynamic tags increase meter counts, how to estimate cardinality, impacts on memory and performance, detection via `HighCardinalityTagsDetector`, and techniques for normalizing tags and capping meter registration.

## 1. Meters Are Identified by Name and Tags

For example, these two recording calls use the same name and tags:

~~~java
registry.counter(
        "orders.created",
        "channel", "web"
).increment();

registry.counter(
        "orders.created",
        "channel", "web"
).increment();
~~~

Both calls resolve to the same meter. Incrementing the `Counter` a second time does not create a new meter.

If you change a tag value:

~~~java
registry.counter(
        "orders.created",
        "channel", "web",
        "customerId", "C-1001"
).increment();

registry.counter(
        "orders.created",
        "channel", "web",
        "customerId", "C-1002"
).increment();
~~~

Two different tag combinations create two distinct meters. If every customer has a unique ID and the system serves millions of customers, the meter count can grow nearly proportionally to the number of customers seen.

Remember these rules:

- Same name and same tag set: reuses the registered meter.
- Same name but different tag values: a different meter.
- Different meter name: a different meter.
- A meter recorded millions of times remains a single meter if name and tags do not change.

`MeterRegistry` retains registered meters for lookup and recording. In a long-lived registry, do not expect per-request meters to disappear automatically when a request finishes. Typically, meters live as long as the registry unless explicitly removed or the registry is closed.

## 2. Cardinality Is the Number of Possible Tag Value Combinations

Cardinality describes the number of distinct values or value combinations of a dimension or set of dimensions. For a meter with multiple tags, potential combinations grow as the product of the number of values for each tag.

Suppose a meter has these tags:

| Tag | Possible Values |
|---|---:|
| tenant | 5,000 |
| route | 30 |
| method | 5 |
| outcome | 5 |

Theoretical maximum combinations:

\[
5,000 \times 30 \times 5 \times 5 = 3,750,000
\]

This is a combinatorial upper bound, meaning not every combination necessarily occurs. Even if the application records a notable fraction of them, the registry can still end up creating hundreds of thousands or millions of meters.

A single tag such as `requestId` can have millions of unique values. If every request creates a new meter, meter count scales with observed requests. Combined with `status`, `tenant`, or `route`, the combination count can climb even higher.

Cardinality must be evaluated at the level of meter name and actual tag set together, rather than looking at each tag in isolation. A tag with 20 values may appear safe, yet combined with several other tags it can produce millions of combinations.

## 3. Dynamic Tags That Commonly Cause Meter Explosion

The following values are generally unsuitable as metric tags:

| Tag Value | Why It Is Dangerous | Alternative Value |
|---|---|---|
| `userId`, `customerId` | Every user can produce a unique value | `customer.tier` or `user.type` with a finite set |
| `requestId`, `correlationId` | Nearly every request has a unique ID | Keep in traces/logs |
| `sessionId` | Every session can create an extra meter | Session category such as `authenticated`/`anonymous` |
| `orderId`, `transactionId` | Transaction counts grow over time | `order.type` or `payment.method` |
| `timestamp` | Continuously changing values | Normalized duration or time window |
| Full URL | URLs often contain IDs or dynamic parameters | Route template such as `/orders/{id}` |
| Exception message | Free-form text that may include request data | Exception class or bounded error category |
| SQL with literals | Each query value can differ | Operation name or normalized query |

Not all dynamic tags are dangerous. A tag with a bounded and controlled value set—such as HTTP method or status class—is generally fine. What must be avoided are tag values that grow per entity or per request.

## 4. Anti-Pattern Example: Creating a Separate Meter per Request

The following code puts the actual URL and user ID into tags:

~~~java
public void recordRequest(
        HttpServletRequest request,
        String userId,
        MeterRegistry registry) {

    registry.counter(
            "http.server.requests",
            "uri", request.getRequestURI(),
            "userId", userId
    ).increment();
}
~~~

Suppose requests arrive as:

~~~text
GET /orders/10001  userId=U-100
GET /orders/10002  userId=U-101
GET /orders/10003  userId=U-102
~~~

Each request can create a new `uri`/`userId` combination. As traffic rises, meter count and time series count rise with it.

Another anti-pattern is embedding an ID inside the meter name:

~~~java
registry.counter("orders.created." + orderId).increment();
~~~

This case is even harder to detect with `HighCardinalityTagsDetector`, because the detector groups meters by identical name. If the meter name changes continuously, each meter may appear only once under a distinct name.

Meter names should describe the quantity being measured; tags should describe classification dimensions with bounded value sets. Individual request or entity IDs belong in traces, logs, or business data stores.

## 5. Writing Instrumentation with Low-Cardinality Tags

For HTTP servers, use route templates instead of raw URIs. The example below targets Spring MVC:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.servlet.HandlerMapping;

public class HttpRequestMetrics {

    private final MeterRegistry registry;

    public HttpRequestMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void record(
            HttpServletRequest request,
            int status) {

        Object pattern = request.getAttribute(
                HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE
        );

        String route = pattern != null
                ? pattern.toString()
                : "UNKNOWN";

        String method = normalizeMethod(request.getMethod());
        String outcome = status / 100 + "xx";

        registry.counter(
                "application.http.requests",
                "method", method,
                "route", route,
                "outcome", outcome
        ).increment();
    }

    private String normalizeMethod(String method) {
        return switch (method) {
            case "GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS" ->
                    method;
            default -> "OTHER";
        };
    }
}
~~~

In this example, `route` is extracted from the pattern provided by Spring MVC, such as `/orders/{id}`. The `method` and `outcome` dimensions have finite value sets. Every request is still counted, while requests sharing the same route/method/outcome reuse the meter.

In applications using Spring Boot Actuator, automatic HTTP server instrumentation may already provide request metrics and route templates. Check existing metrics before creating manual instrumentation that duplicates functionality.

If you need to analyze specific requests, keep `requestId` or `userId` in traces/logs. With `Observation`, use high-cardinality key-values for detailed data and low-cardinality key-values for data permitted to become metric tags.

## 6. Estimating Meter Count Before Deployment

Before adding a tag, list its possible values and estimate the number of combinations.

Example:

| Tag | Expected Values | Cardinality |
|---|---|---:|
| method | GET, POST, PUT, DELETE, OTHER | 5 |
| route | Application route templates | 40 |
| outcome | 2xx, 3xx, 4xx, 5xx | 4 |
| region | Deployment regions | 3 |

Maximum combinations:

\[
5 \times 40 \times 4 \times 3 = 2,400
\]

This number is far easier to manage than adding `userId` with hundreds of thousands of values.

Estimation formula:

\[
N_{\text{meters}} \leq
\prod_{i=1}^{k} C_i
\]

Where \(C_i\) is the number of possible values of tag \(i\). Actual meter count equals the number of distinct registered name/tag combinations, so it can be lower than the theoretical upper bound.

You must also add different meter names and meters generated by binders or auto-instrumentation. If multiple `MeterRegistry` instances are used in a `CompositeMeterRegistry`, each target registry maintains its own meter structures.

## 7. Impact on Heap Memory

Each registered meter may require data structures such as:

- The concrete meter object: `Counter`, `Gauge`, `Timer`, or `DistributionSummary`.
- `Meter.Id` storing the name and tags.
- Tag objects and collections holding tags.
- Map entries in `MeterRegistry` for meter lookups.
- Measurement state such as counters, accumulators, or statistical buffers.
- Registry/exporter-specific state.

Thus, increasing meter count means increasing live objects on the heap. There is no single fixed byte count per meter applicable to every application: size depends on meter type, tag count, registry, distribution statistics, JVM, and library version.

This can be modeled qualitatively:

\[
M_{\text{heap}} \approx
N_{\text{meters}} \times
M_{\text{average meter}}
+
M_{\text{registry/exporter}}
\]

This is only a trend estimation model, not an exact capacity formula. A `Timer` with histograms or percentiles usually requires more state than a simple `Counter`.

When meters are created per request, heap usage can steadily rise over time even when concurrent request volume does not increase. This is why high cardinality sometimes looks like a memory leak.

## 8. Histograms Multiply Exported Time Series

Distinguish the number of meters in the JVM from the number of time series at the backend.

A `Timer` with a histogram can be exported as many series: buckets, `count`, `sum`, and additional statistics depending on the registry/backend. `DistributionSummary` can also emit multiple series when histograms are enabled.

For example, if a `Timer` has thousands of tag combinations and its histogram is configured with many buckets, the number of series received by the backend can be many times larger than the number of logical meters.

Impact appears on both sides:

- The JVM retains meter state and distribution statistics.
- The exporter must generate and serialize more samples.
- Scrape or push payloads become larger.
- The backend must index more label sets and store more series.
- Queries, dashboards, and alert rules must process more series.

You cannot take the meter count and assume it equals the final time series count. Inspect the meter type, histogram configuration, and how the backend represents metrics.

## 9. Impact on CPU, Garbage Collection, and Export

High cardinality impacts performance across multiple paths:

| Area | Impact |
|---|---|
| Meter registration | Object creation, tag normalization, running `MeterFilter`, and map updates |
| Meter lookup | Every write must look up by ID if instrumentation uses dynamic tags |
| Heap | Many long-lived `Meter`, `Id`, tag, and statistical state objects |
| Garbage collection | Creating many new meters/tags increases allocations and GC pressure |
| Scrape/export | More series increase response generation and serialization time |
| Network | Larger metrics payloads |
| Monitoring backend | Higher index, metadata, ingestion, storage, and query costs |

Micrometer recommends keeping created meters bounded. When names and tags do not change, you can store meter references in fields to avoid repeated lookups on very hot write paths. When tag values vary within a finite set, the registry can look up and reuse the corresponding meter.

Do not try to optimize lookup cost by keeping an unbounded map keyed by `userId` or `requestId`. That simply shifts cardinality storage from `MeterRegistry` into an application map and still consumes memory.

## 10. HighCardinalityTagsDetector Detects Abnormal Meter Growth

Micrometer provides `HighCardinalityTagsDetector` to identify meter names whose meter counts exceed a threshold. The detector counts meters sharing the same name in the registry and warns when the count exceeds `threshold`.

Configuring periodic monitoring with the Micrometer 1.18 API:

~~~java
import java.time.Duration;

import io.micrometer.core.instrument.HighCardinalityTagsDetector;
import io.micrometer.core.instrument.MeterRegistry;

public class CardinalityMonitoring {

    public CardinalityMonitoring(MeterRegistry registry) {
        registry.config().withHighCardinalityTagsDetector(r ->
                new HighCardinalityTagsDetector.Builder(r)
                        .threshold(1000)
                        .delay(Duration.ofMinutes(5))
                        .build()
        );
    }
}
~~~

In this example, the detector checks periodically and alerts when a meter name has more than 1,000 meters. This threshold is only an example; pick it according to application scale and memory budget.

You can enable defaults with:

~~~java
registry.config().withHighCardinalityTagsDetector();
~~~

When configured via `MeterRegistry`, the registry manages the detector lifecycle. If you construct a standalone detector for a one-off check, you must close the detector after use.

The detector helps locate meter names with many tag combinations. It does not automatically fix tags or block new meter registrations. Use it as a detection tool, combined with filters and instrumentation fixes for prevention.

## 11. Limitations of HighCardinalityTagsDetector

Understand the detector's limitations:

- It counts meters sharing a name, so it does not detect cases where the metric name changes on every request.
- It does not detect other sources of memory leaks.
- Until the meter count exceeds `threshold`, the detector does not warn.
- It may return the first meter exceeding the threshold; if multiple meters have issues, investigate and fix them iteratively.
- The threshold is a heuristic, not a guaranteed memory limit.

Example of a dynamic metric name:

~~~java
registry.counter("request." + requestId).increment();
~~~

Each name has only one meter, so counting by name will not see any name exceed the threshold. Therefore, keeping metric names stable is essential for the detector to be effective.

Do not raise the threshold just to silence warnings. Inspect meter names, tag values, and meter creation sites before adjusting thresholds.

## 12. Using the Detector in Instrumentation Tests

You can create multiple meters with different `userId` values and assert that the detector identifies the high-cardinality meter name:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.micrometer.core.instrument.HighCardinalityTagsDetector;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class MeterCardinalityTest {

    @Test
    void detectsMetersWithTooManyTagValues() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();

        try (HighCardinalityTagsDetector detector =
                     new HighCardinalityTagsDetector.Builder(registry)
                             .threshold(10)
                             .build()) {

            for (int i = 0; i < 15; i++) {
                registry.counter(
                        "orders.created",
                        "userId",
                        "user-" + i
                ).increment();
            }

            assertTrue(detector.findFirst().isPresent());
            assertEquals(
                    "orders.created",
                    detector.findFirst().get()
            );
        }
        finally {
            registry.close();
        }
    }
}
~~~

This test confirms that 15 `userId` values created 15 meters with the same name and that the detector identifies that name. In real projects, add tests for normalized instrumentation to verify that meter counts do not grow with the number of users or requests.

The detector does not replace cardinality assertions in tests. For dynamic meter names, also assert total meter count or inspect the list of registered meters.

## 13. Dropping Unnecessary Tags with MeterFilter

If you cannot modify the instrumentation producing high-cardinality tags, you can strip that tag at the registry level:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.config.MeterFilter;

public class MeterFilterConfiguration {

    public MeterFilterConfiguration(MeterRegistry registry) {
        registry.config()
                .meterFilter(MeterFilter.ignoreTags("userId"));
    }
}
~~~

This filter removes the `userId` tag key from meter IDs. Meters that previously differed only by `userId` can collapse into the same identity once the filter applies to new registrations.

This is an emergency measure when instrumentation cannot be fixed immediately. Before dropping a tag, verify whether dashboards and queries actually rely on that breakdown dimension. Dropping the tag removes per-`userId` slicing in metrics, while identifying data can still be retained in traces/logs.

Register filters before meters are created. Existing meters do not automatically disappear or get rebuilt just because a filter is added afterward.

## 14. Limiting Tag Values with maximumAllowableTags

`MeterFilter.maximumAllowableTags` caps the number of distinct values for a tag key on meters whose names match a prefix:

~~~java
registry.config().meterFilter(
        MeterFilter.maximumAllowableTags(
                "http.server.requests",
                "route",
                100,
                MeterFilter.deny()
        )
);
~~~

In this example, at most 100 `route` values are accepted for meters matching the `http.server.requests` prefix. Once the limit is exceeded, new meters with additional `route` values will be denied.

You can supply a custom `MeterFilter` as `onMaxReached` to log or handle overflow separately. Rate-limit logging; if every rejected request emits a warning log, the safeguard itself can create extra pressure.

This limit only controls a single tag key. If a meter has other high-cardinality tags, total combinations can still grow large. Therefore, control every dimension and monitor total meter count.

## 15. Capping Total Meters with maximumAllowableMetrics

You can add a total meter limit to the registry:

~~~java
registry.config().meterFilter(
        MeterFilter.maximumAllowableMetrics(10_000)
);
~~~

When the registry reaches the limit, new meters are denied. This is a last line of defense against unbounded meter growth.

Be cautious with global limits:

- Meters registered before reaching the threshold remain present.
- Meters registered after hitting the threshold may be rejected, including critical meters.
- The outcome depends on meter registration order.
- The application may still interact with NOOP `Counter`/`Timer` instances; rejected metrics will not be recorded.

Do not use `maximumAllowableMetrics` as a substitute for proper tag design. Setting the limit too low can drop vital metrics during startup or when many binders are active.

## 16. Normalizing Tag Values Before Registering Meters

A better approach is mapping input data into a finite set of values before recording metrics.

Example of status normalization:

~~~java
private String normalizeStatus(int status) {
    if (status >= 200 && status < 300) {
        return "2xx";
    }
    if (status >= 300 && status < 400) {
        return "3xx";
    }
    if (status >= 400 && status < 500) {
        return "4xx";
    }
    if (status >= 500 && status < 600) {
        return "5xx";
    }
    return "other";
}
~~~

Example of normalizing customer tier:

~~~java
private String normalizeCustomerTier(String tier) {
    return switch (tier) {
        case "FREE", "STANDARD", "PREMIUM", "ENTERPRISE" -> tier;
        default -> "OTHER";
    };
}
~~~

Unexpected or invalid values are grouped into `OTHER`. This protects the registry from anomalous inputs and prevents a tag from receiving millions of unintended values.

Do not normalize by arbitrarily truncating strings if doing so merges business groups meaninglessly. Define categories based on the operational questions dashboards must answer.

## 17. Using Observation to Preserve Detailed Data Without Increasing Metric Cardinality

When you need to correlate a metric with a specific request or entity, the `Observation` API distinguishes low-cardinality and high-cardinality key-values:

~~~java
Observation observation = Observation.createNotStarted(
        "orders.process",
        observationRegistry
)
.lowCardinalityKeyValue("order.type", "online")
.lowCardinalityKeyValue("outcome", "success")
.highCardinalityKeyValue("order.id", orderId)
.highCardinalityKeyValue("customer.id", customerId);
~~~

Low-cardinality key-values can be used as metric tags. High-cardinality key-values are intended for handlers or backends capable of handling granular data such as tracing and logging; `DefaultMeterObservationHandler` does not emit them as metric tags.

Trace IDs should be linked to metrics via exemplars when supported by the registry/backend, rather than adding trace IDs as `Timer` or `Counter` tags. This lets you pick a metric sample to open a specific trace without creating per-trace time series.

## 18. Distinguishing Meter Growth from Other Memory Leaks

When heap usage grows over time, do not assume high cardinality is the cause by default. Cross-check multiple signals:

| Symptom | Possibility to Investigate |
|---|---|
| Meter count in registry grows continuously | Dynamic tag values or metric names |
| Meters with the same name grow with users/requests | High-cardinality tag |
| Distinct meter names grow rapidly | Dynamically constructed metric names |
| Meter count is stable yet heap keeps rising | Memory leak in another component, queue, cache, or business objects |
| Meter count is stable yet export is slow | Histograms, bucket count, registry/backend, or network |
| Heap grows with number of histogram meters | Distribution state and percentile/histogram settings |
| Each instance has reasonable meters yet backend total is huge | Series multiplied across instances, deployments, or target registries |

You can observe meter count via `registry.getMeters().size()` in diagnostics or tests. Combine with heap dumps or JFR to inspect meter classes, `Meter.Id`, `Tag`, map entries, and distribution objects. Do not rely on a single overall heap metric to draw conclusions.

If using `CompositeMeterRegistry`, each target registry can maintain its own registrations. Registry count and statistics settings also contribute to total memory usage.

## 19. Workflow When Meter Count Grows Abnormally

When you detect rising heap or rapid meter growth:

1. Read `HighCardinalityTagsDetector` warnings and identify affected meter names.
2. List tag keys and distinct tag value counts.
3. Locate the instrumentation site producing those tags or meter names.
4. Identify which tag values are IDs, timestamps, full URLs, or free-form data.
5. Replace them with route templates, categories, or bounded outcomes.
6. Move granular identifiers to traces/logs or high-cardinality `Observation` key-values.
7. Add `MeterFilter` tag/meter caps if guardrails are needed.
8. Write tests confirming meter count stays capped at expected levels.
9. Monitor heap, GC, meter count, export payloads, and backend series after deployment.

If old meters were already created in a running registry, adding a filter does not necessarily remove them. You may need to remove matching meters via the registry API or restart instances after fixing instrumentation. Removing meters at runtime must be weighed carefully because it can disrupt time series continuity and dashboards.

## 20. Tag Design and Memory Management Checklist

Before shipping instrumentation to production, verify:

- Metric names are stable and contain no request IDs or entity IDs.
- Tag values come from a finite set and are normalized.
- `userId`, `requestId`, `sessionId`, `traceId`, and timestamps are not placed into metric tags.
- URLs are replaced with route templates.
- Exceptions are classified by exception class or a bounded error category, never messages.
- The Cartesian product of combined tag cardinalities has been estimated.
- Extra series introduced by histograms or percentiles have been accounted for.
- `MeterRegistry` and the number of target registries are factored into the heap budget.
- `MeterFilter`s are registered before meters are created.
- `maximumAllowableTags` and `maximumAllowableMetrics` are used solely as guardrails.
- `HighCardinalityTagsDetector` is enabled appropriately with reasonable thresholds.
- Tests confirm meter count does not increase with request or user volume.
- Heap/JFR and backend metrics are observed under representative load.

Meter explosion happens when instrumentation turns per-request or per-entity data into part of the meter identity. Every new name/tag combination can allocate more objects in the registry; histograms multiply exported series further. Keeping metric names stable, normalizing tags, shifting granular data to traces/logs, enabling detectors, and setting proper guardrails keep heap, garbage collection, and monitoring backend costs under control.

## References

- [Micrometer - High Cardinality Tags Detector](https://docs.micrometer.io/micrometer/reference/concepts/high-cardinality-tags-detector.html)
- [Micrometer - Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html)
- [Micrometer - Registry](https://docs.micrometer.io/micrometer/reference/concepts/registry.html)
- [Micrometer - Performance: criticality of code paths](https://github.com/micrometer-metrics/micrometer/wiki/Performance:-criticality-of-code-paths)
- [Micrometer - Observation API](https://docs.micrometer.io/micrometer/reference/observation.html)
