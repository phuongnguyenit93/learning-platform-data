# Difference Between Registry Lookup Names and Published External Names

In Micrometer, a meter has an identifying name inside the application and a transformed name when the registry publishes metrics to a backend. These two names can differ even though they describe the exact same measurement. For example, an application registers the meter `http.server.requests`; Spring Boot Actuator looks up the meter by this name, whereas Prometheus typically receives series such as `http_server_requests_seconds_count` and `http_server_requests_seconds_sum`.

This difference stems from Micrometer's role as a backend-independent metrics API. Java code should name meters after application semantics; the registry adapter is responsible for converting names, units, and data structures to the receiving system's conventions. Understanding both naming layers helps prevent querying the wrong endpoint, writing broken PromQL, and accidentally creating duplicate meters.

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, this rule applies to counters, gauges, timers, and distribution summaries. It also relates directly to Spring Boot integration, cardinality control, instrumentation testing, and interpreting operational measurements.

## 1. Identifying Names of Meters in Micrometer

When registering a meter, the application provides a meaningful name, usually lowercase with components separated by dots. This name is the canonical name in the Micrometer API and serves as the basis for the registry to manage the meter.

Examples:

| Canonical Name | Meaning |
| --- | --- |
| `orders.created` | Number of created orders |
| `orders.processing` | Order processing time |
| `http.server.requests` | Incoming HTTP requests to the server |
| `cache.requests` | Cache access attempts |
| `queue.pending` | Number of items currently pending in the queue |

A canonical name should express the measured quantity or event, remain stable over time, and contain no dynamic values. Grouping under prefixes like `orders`, `http.server`, or `cache` gives related meters an easy-to-follow structure.

When creating a meter, the name is passed to the builder:

```java
Counter created = Counter.builder("orders.created")
        .description("Number of successfully created orders")
        .tag("channel", "web")
        .register(registry);

Timer processing = Timer.builder("orders.processing")
        .description("Time spent processing an order")
        .register(registry);
```

In this example, `orders.created` and `orders.processing` are the meter names used by application code. The registry stores each meter along with its type, tags, description, and related metadata. When you need to find an already registered meter, use the canonical name:

```java
Counter existing = registry.find("orders.created")
        .tag("channel", "web")
        .counter();
```

`find` searches the registry; if no matching meter exists, the result is `null`. Check the result before using it. By contrast, creation-or-lookup APIs such as `registry.counter(...)` or a builder's `register(registry)` can register a new meter if none matches yet. Distinguishing lookup operations from registration operations helps avoid creating unintended meters in diagnostic code.

## 2. Registries Transform Names When Publishing Metrics

Canonical names are designed for consistent use across the Micrometer API. Each registry can apply its own `NamingConvention` to convert names and tags into the format required by the backend.

```mermaid
flowchart LR
    A[Java instrumentation] --> B[Meter ID\norders.created]
    B --> C[MeterRegistry]
    C --> D[NamingConvention]
    D --> E[Registry adapter]
    E --> F[Backend]
    F --> G[Prometheus metric\norders_created_total]
```

With Prometheus, dots in names are normally replaced with underscores. The registry may also append suffixes indicating meter type or unit. Thus, the meter `orders.created` is commonly published as the counter `orders_created_total`. This is an example based on Prometheus conventions; exact names should be verified on the running registry's endpoint.

Common examples:

| Meter in Micrometer | Common Published Form for Prometheus | Notes |
| --- | --- | --- |
| Counter `orders.created` | `orders_created_total` | Counters typically get a `_total` suffix |
| Timer `http.server.requests` | `http_server_requests_seconds_count`, `http_server_requests_seconds_sum` | Timers convert time to seconds; may also include `_max` and histogram buckets |
| Gauge `jvm.memory.used` with base unit bytes | `jvm_memory_used_bytes` | Dots are converted to `_`, and unit may appear in the name |
| Distribution summary `payload.size` with base unit bytes | `payload_size_bytes_count`, `payload_size_bytes_sum` | Distribution series depend on configuration and registry |

Published names are not new names that the application should use in Java. Do not change a builder from `orders.created` to `orders_created_total` just because you saw that name in Prometheus. Doing so can cause the registry to convert underscores or append suffixes again, producing confusing names and coupling application code to a single backend.

## 3. Why Are Names Converted?

Backends have different naming rules. One system uses underscores, while another accepts dots or enforces specific rules for characters, suffixes, and units. Micrometer keeps a shared API and lets the registry handle those differences.

Conversions may include:

- **Separators:** dots in canonical names may be converted to underscores or characters supported by the backend.
- **Units:** timers representing duration may be normalized to seconds; quantities with base unit bytes may get a `_bytes` suffix.
- **Meter type:** counters may be published with a `_total` suffix; timers or distribution summaries may be represented as multiple series such as count, sum, max, and buckets.
- **Tag names:** tag keys may also be converted to comply with the backend's naming rules.
- **Distribution structure:** histograms and percentiles are represented differently depending on the registry and configuration.

Not every registry applies the same transformations. Even when two backends receive the same meter, the names and data structures they publish can differ. That is why business code should work with the Micrometer API and canonical names.

## 4. Looking Up via Spring Boot Actuator and Prometheus

Spring Boot Actuator exposes the `/actuator/metrics` endpoint to inspect meters managed by the application. Detail paths use Micrometer's canonical meter name.

For example, to inspect the HTTP meter:

```bash
curl http://localhost:8080/actuator/metrics/http.server.requests
```

To inspect the orders counter:

```bash
curl http://localhost:8080/actuator/metrics/orders.created
```

If a meter has tags, the metrics endpoint returns available tag values. You can filter by tag using a query parameter, for example:

```bash
curl "http://localhost:8080/actuator/metrics/orders.created?tag=channel:web"
```

In contrast, the `/actuator/prometheus` endpoint returns metrics in Prometheus format using names already converted by the Prometheus registry:

```bash
curl http://localhost:8080/actuator/prometheus
```

In the output, look for names like `orders_created_total` or `http_server_requests_seconds_count`. These are the names to use in PromQL queries. Do not use `orders.created` as a Prometheus metric name if the actual output has converted it to `orders_created_total`.

| Goal | Where to Inspect | Name to Use |
| --- | --- | --- |
| Check a meter registered in the application | `/actuator/metrics/{name}` | Canonical name, e.g., `orders.created` |
| Check metric series scraped by Prometheus | `/actuator/prometheus` | Published name, e.g., `orders_created_total` |
| Write PromQL queries | Prometheus | Published name and labels exactly as scraped |

For these endpoints to work, the application needs Actuator, the corresponding registry, and proper exposure configuration. The fact that canonical names are used on the metrics endpoint does not mean the Prometheus endpoint keeps those names unchanged.

## 5. Meter Names and Timer Units

Timer is a common source of confusion because in addition to separator conversion, the registry normalizes time units. In Java code, a timer is named after a business concept:

```java
Timer.builder("http.server.requests")
        .description("Duration of incoming HTTP requests")
        .register(registry);
```

Application code records durations using `Duration`, `TimeUnit`, or the timer's record API. When publishing, the Prometheus registry represents time values in seconds. Consequently, series can have names like `http_server_requests_seconds_count`, `http_server_requests_seconds_sum`, and `http_server_requests_seconds_max`.

When histograms are enabled, the registry may also export buckets such as `http_server_requests_seconds_bucket` with an `le` label indicating the bucket upper bound. Do not manually append `_seconds` to the canonical name in Java; the unit is meter metadata or inferred and applied by the registry upon publishing.

Example p95 query on an exported histogram:

```promql
histogram_quantile(
  0.95,
  sum by (le) (rate(http_server_requests_seconds_bucket[5m]))
)
```

If histograms are not enabled or the registry does not export buckets, `_bucket` series will not exist. In that case, review the distribution configuration and the data type received by the backend before using bucket-based percentile queries.

## 6. Meter Names Do Not Replace Tags

The canonical name describes the measurement; tags partition the measurement along dimensions with controlled value sets. For example, do not create meters `orders.created.web`, `orders.created.mobile`, and `orders.created.partner` when the only difference is the sales channel. Keep one name `orders.created` and use a `channel` tag:

```java
Counter.builder("orders.created")
        .tag("channel", channel)
        .register(registry)
        .increment();
```

With Prometheus, the metric name can be `orders_created_total`, while `channel` is represented as a label:

```promql
sum by (channel) (rate(orders_created_total[5m]))
```

A stable meter name combined with tags allows analysis along needed dimensions without creating many near-identical meter names. However, tags must have finite value sets. Do not put order IDs, user IDs, request IDs, emails, or arbitrary input data into tags, because each label combination can create an additional time series and increase cardinality.

Canonical names should also not embed environment, host, or instance if that information is already supplied via common tags or backend metadata. Putting distinguishing dimensions into tags makes dashboards and aggregate queries easier to reuse.

## 7. Distinguishing NamingConvention and MeterFilter

`NamingConvention` and `MeterFilter` can both affect meters, but they solve two different problems:

| Mechanism | Role | Example Use |
| --- | --- | --- |
| `NamingConvention` | Converts meter name, tag keys, and some metadata to the registry's naming rules | Turning `orders.created` into `orders_created_total` when publishing for Prometheus |
| `MeterFilter` | Selects, denies, transforms, or bounds meters before the registry finishes registration | Dropping unnecessary meters; limiting tag value counts; renaming meters by policy |

A naming convention is a translation layer at the boundary between the registry and the backend. A MeterFilter is a policy applied to meters during registration. Do not use a custom naming convention to solve cardinality issues; bound tags via instrumentation design and appropriate filters.

If meters must be renamed according to an organization-wide convention, do so in one unified configuration point with tests and documented mappings. Do not rename arbitrarily across multiple services, or the same concept may be published under inconsistent names.

## 8. Testing Canonical Names and Published Names

You can use `SimpleMeterRegistry` to test canonical names, types, and tags inside the application. This registry is useful for unit tests because it requires no external backend:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class MeterNamingTest {
    @Test
    void registersMeterWithCanonicalName() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            Counter.builder("orders.created")
                    .tag("channel", "web")
                    .register(registry)
                    .increment();

            Counter found = registry.find("orders.created")
                    .tag("channel", "web")
                    .counter();

            assertThat(found).isNotNull();
            assertThat(found.count()).isEqualTo(1.0);
        }
    }
}
```

This test confirms that instrumentation code registers the meter with the name `orders.created` and the right tag. It does not verify the Prometheus name, because `SimpleMeterRegistry` is not a Prometheus registry and does not emit Prometheus exposition format.

To verify published names, write an integration test using the real registry adapter, or boot the application in a test environment and read the export endpoint. For Prometheus, inspect `/actuator/prometheus` and verify names, suffixes, labels, and units. You can assert on the output if published names are part of an operational contract that dashboards or alerts depend on.

Do not try to verify exported names by calling `registry.find("orders_created_total")` on a Prometheus registry. Micrometer lookup methods operate on canonical meter names, whereas exported names have gone through registry rules. Use the endpoint or the registry's scrape API to inspect the actual published data format.

## 9. Troubleshooting Workflow When a Metric Is Missing

When a metric does not appear in a dashboard or a Prometheus query returns empty results, check layer by layer:

1. **Check instrumentation:** confirm the business flow actually calls `increment`, `record`, or updates the state referenced by a gauge.
2. **Check canonical name:** look up the meter in the registry using the original name such as `orders.created`; in Spring Boot, inspect `/actuator/metrics/orders.created`.
3. **Check tags:** verify the tag set and tag values. A query with the wrong label filter can return empty even when the metric exists.
4. **Check registry export:** inspect `/actuator/prometheus` for the normalized name, suffix, and actual unit.
5. **Check distribution config:** for timers or summaries, confirm histograms/buckets are enabled if the query expects `_bucket`.
6. **Check scraping and queries:** verify Prometheus scrapes the right target, then use the exact published name and labels in PromQL.

For example, if `/actuator/metrics/orders.created` returns data while PromQL `orders.created` returns nothing, the application may be working normally and the issue is simply using the canonical name instead of the published name. Inspect the Prometheus endpoint to determine the exact name, such as `orders_created_total`, and update the query.

If neither the metrics endpoint nor the export endpoint shows the meter, check instrumentation, execution conditions, and registry configuration. If the metrics endpoint has the meter but the export endpoint does not, check the adapter, filters, and registry state. If the export endpoint has the metric but the dashboard does not display it, check scrape targets, query time ranges, names, and labels.

## 10. Common Confusions

| Confusion | Consequence | Correct Understanding |
| --- | --- | --- |
| Using `orders_created_total` in `registry.find(...)` | Meter cannot be found by exported name | Use the canonical name `orders.created` for lookups in Micrometer |
| Using `orders.created` in PromQL | Does not match normalized Prometheus name | Use the actual name from `/actuator/prometheus` |
| Manually appending `_total` or `_seconds` to builder names | Can produce duplicated suffixes or wrong semantics on export | Use canonical names; let the registry apply conventions and units |
| Thinking all registries convert names like Prometheus | Queries or dashboards break when switching backends | Check the naming convention of the registry in use |
| Creating multiple meter names for each tag value | Multiplies meters and complicates aggregation | Keep the name stable and use bounded-cardinality tags |
| Assuming `SimpleMeterRegistry` tests Prometheus output | Unit tests miss discrepancies in the export step | Verify canonical names in unit tests and export output in integration tests |

## 11. Practical Guidelines

When naming a new meter, follow one consistent workflow:

1. Choose a concise, lowercase canonical name with dot-separated segments describing a single quantity or event.
2. Determine the required type, base unit, description, and tags.
3. Register the meter using its canonical name through the injected `MeterRegistry`.
4. Use the canonical name when looking up meters in code, tests, and the Actuator metrics endpoint.
5. Use the converted published name when writing PromQL, configuring dashboards, and setting alerts for that backend.
6. Verify the mapping via the actual export endpoint after changing registries, Micrometer versions, or naming convention settings.

Canonical names keep instrumentation decoupled from backends; published names let monitoring systems ingest data under their own rules. Distinguishing these two layers properly allows Java code to maintain stable names while the registry handles format, unit, and data-structure conversions. This makes switching backends, testing instrumentation, and investigating metrics in operations far clearer.
