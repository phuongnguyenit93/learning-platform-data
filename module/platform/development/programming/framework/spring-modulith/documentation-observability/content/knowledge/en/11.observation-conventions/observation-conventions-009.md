# Avoiding Convention Changes That Break Dashboards

In a Spring Boot application built with **Spring Modulith**, changing how *observations*, *metrics*, or *tags* are named can stop dashboards and alerts from displaying data even when business flows continue working normally. For example, a development team renames an observation from `shop.order.place` to `shop.orders.placement` to make it "more readable." After deployment, legacy Prometheus queries looking for `shop_order_place_seconds_count` no longer match; charts suddenly go blank and alerts built on that data become ineffective.

This situation is not necessarily a bug in Spring Modulith or Prometheus. It is an **observability contract change** that consumers such as Grafana dashboards, PromQL alerts, SLO reports, and incident response runbooks depend on.

This lesson belongs to the **Observation convention** chapter of the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` learning module. The module teaches generating *application module* boundary documentation and observing interactions across parts of a Spring Boot application via the module graph, Actuator, event metrics, tracing, and context propagation. Here, the focus is **keeping conventions stable during development and upgrades**, or performing controlled migrations when changes are unavoidable.

After this lesson, you will be able to explain what components make up a convention; point out impacts on metrics/traces/dashboards; build versioned naming and tagging conventions; verify via Actuator/Prometheus; and execute safe migrations across local, staging, and production.

> **Example scope:** Spring Boot 3.x Micrometer Observation model, combined with Spring Modulith 1.4.x to illustrate registering `ModulithObservationConvention`. Meter names, API packages, and default configurations may vary in other Spring Boot/Modulith lines; always verify dependency management and live output from your project's exact version.

## 1. Observation Conventions Are a Contract Between Code and Monitoring Systems

An `ObservationConvention` in Micrometer defines the names and metadata of an observed operation type. Key methods include:

| Method | Role | Consequence of changing |
| --- | --- | --- |
| `getName()` | Technical name of the observation, usually used to form meter/timer names | Metric queries using the old name may lose data |
| `getContextualName(context)` | Contextual name, typically used as readable span names in traces | Span searches or filters using the old name may stop matching |
| `getLowCardinalityKeyValues(context)` | Bounded key/value pairs | Metric labels, grouping dimensions, alerts, and dashboards may change |
| `getHighCardinalityKeyValues(context)` | High-variance metadata, typically for traces | Detailed trace queries or incident correlation may be affected |
| `supportsContext(context)` | Selects the context types supported by the convention | Incorrect conditions can stop the convention from applying or apply it too broadly |

**Distinguish the two names:** `getName()` and `getContextualName(...)` are not synonymous. Changing the span display name does not necessarily change the meter name, whereas changing the technical name can create an entirely different metric family. In applications with tracing, low-cardinality key values are typically also added to spans; high-cardinality values go to tracing and do not become meter tags in standard handlers.

```mermaid
flowchart LR
    APP["Application module: order"]
    OBS["Observation + Convention"]
    METER["Micrometer meter registry"]
    TRACE["Tracing bridge"]
    PROM["Prometheus time series"]
    GRAF["Grafana dashboard / Alert"]
    BACK["Trace backend"]
    APP --> OBS
    OBS -->|"name + low-cardinality keys"| METER --> PROM --> GRAF
    OBS -->|"contextual name + low/high keys"| TRACE --> BACK
```

You can think of metric names and tags like **the schema of a database table**. Renaming `order.channel` to `sales.channel` is much like renaming a column: the program still writes data, yet queries relying on the old column must be updated.

### Scope of a "Convention"

Beyond the `ObservationConvention` API, the monitoring contract is also shaped by:

- Per-backend naming rules: Micrometer name `shop.order.place` may export to Prometheus as `shop_order_place_seconds_count` or an equivalent name, depending on meter type and registry.
- `MeterFilter` instances that can rewrite meter IDs, rename tags, remap values, or deny meters.
- Common tags such as `application`, `environment`, or `region`.
- Spring Modulith event counter names and module/event tags.
- Collection/exporter settings and external dashboards/recording rules outside the app.

Therefore, verify **both the original name in Actuator and the transformed name in the backend**.

## 2. Example of a Rename Breaking Charts

Suppose the `order` module is instrumented with an observation named `shop.order.place`. The app uses a Micrometer Timer and Prometheus registry. The measurement may export as series like:

```text
# Illustrative Prometheus names; verify at /actuator/prometheus in a real project.
shop_order_place_seconds_count{order_channel="web",outcome="success"} 100
shop_order_place_seconds_sum{order_channel="web",outcome="success"} 14.2
```

A Grafana dashboard uses:

```promql
sum by (order_channel) (
  rate(shop_order_place_seconds_count[5m])
)
```

A developer later changes the convention:

```text
Before: getName() -> "shop.order.place"
After:  getName() -> "shop.orders.placement"
```

With the same Prometheus registry, series names shift to:

```text
shop_orders_placement_seconds_count
shop_orders_placement_seconds_sum
```

The old dashboard no longer finds the hardcoded series name. If an alert relies on the old series, it may enter **no data**, break, or transition differently depending on the alerting engine's evaluation rules.

```mermaid
flowchart TD
    OLD["Dashboard query: shop_order_place_seconds_count"]
    DEPLOY["Deploy observation name change"]
    NEW["App exports shop_orders_placement_seconds_count"]
    NODATA["Old query stops matching"]
    ALERT["Blank charts / silent alerts"]
    DEPLOY --> NEW
    OLD --> NODATA
    NEW --> NODATA --> ALERT
```

**Crucial point:** missing metrics do not prove order requests stopped running. To confirm the root cause, check meters present on the app, Prometheus payloads, scrape health, and queries used in dashboards.

### Other Contract-Breaking Changes

| Change | Example | Impact |
| --- | --- | --- |
| Rename observation | `shop.order.place` → `shop.orders.placement` | Queries using the old metric name lose results |
| Rename tag key | `module.identifier` → `module.id` | `sum by(...)`, filters/alerts, and dashboard labels break |
| Change tag value | `channel=mobile` → `channel=app` | Historical and new series split apart |
| Remove a tag | Drop `operation.result` | Can no longer filter by success/failure as before |
| Add a low-cardinality tag | Add `region` | Expands series count; aggregation queries need dimension review |
| Put IDs into low tags | `order.id=...` | Increases cardinality, cost, and data-leakage risk |
| Change contextual name | `place order` → `order workflow` | Trace backend filters by span name may miss results |
| Change meter type/unit | Timer in seconds to another metric | Rate/latency queries become wrong or meaningless |
| BOM upgrade shifts semantic conventions | Micrometer/Boot/Modulith version change | Requires re-checking metric names, tags, and exported data |

Not every change needs backward compatibility forever, yet you must **assess who depends on the old schema** before making edits.

## 3. Spring Modulith Specifics

Spring Modulith observes interactions between *application modules*, such as the `order` module calling public APIs of `payment` or `inventory`. With appropriate observability components, the framework can create observations/spans at module boundaries.

According to Spring Modulith docs, module-related metadata may include:

| Key appearing in module entry observation/span | Meaning |
| --- | --- |
| `module.identifier` | Logical identifier of the application module |
| `module.name` | Module name for display |
| `module.invocation-type` | Invocation kind, such as bean method or event listener |
| `module.method` | Method executed |

Whether these keys appear as meter tags or span attributes must be checked against **the convention and instrumentation of your exact version**. Do not assume all keys above are low cardinality. For example, `module.method` can take many more values than `module.identifier`, and recording it as a metric tag affects cost.

Spring Modulith **1.4.x** provides the interface `org.springframework.modulith.observability.support.ModulithObservationConvention` to customize module observations. You can register a bean of this type in Spring:

```java
@Configuration(proxyBeanMethods = false)
class ModulithObservabilityConfiguration {

    @Bean
    ModulithObservationConvention modulithObservationConvention() {
        return new ReviewedModulithObservationConvention();
    }
}
```

The snippet above illustrates the **extension point**, assuming you defined `ReviewedModulithObservationConvention` with proper imports. It is not a complete standalone Java class. Implementing the convention must define `getName()`, `getContextualName(...)`, low/high key values, and how values are derived from `ModulithContext`. If you only want to adjust dashboard presentation, change display labels in Grafana **without** altering the convention emitted by the application.

**Do not copy package names verbatim from 1.4.x examples into Spring Modulith 2.x**. In current release lines, `ModulithObservationConvention`'s package may differ. Nor is 1.4.x's `DefaultModulithObservationConvention` a public class meant to be subclassed arbitrarily from application code; rely on published APIs.

### Modulith Conventions and Event Metrics Customizers Are Different

Spring Modulith also maintains counters for domain event publications:

- `module.events.published`: aggregate metric.
- `module.events.published.$moduleIdentifier.$simpleEventTypeName`: per-event-type metric.

`ModulithEventMetricsCustomizer` adds tags to **individual event counters**. It is **not synonymous** with `ModulithObservationConvention`, which customizes observations for calls across module boundaries. During upgrades, inventory **both groups** if dashboards use them.

For instance, a dashboard filtering `module_identifier="order"` in Prometheus may rely on the original `module.identifier` tag normalized by the registry. If a team renames identifier `order` to `sales` or changes tag normalization, queries and historical data can be impacted. Changing a module's display name is only a presentation change in architecture, yet when display names are used directly as metric tag values, that change can also spawn new series.

## 4. Writing a Stable Convention for Application-Owned Observations

Before touching framework default conventions, practice with **an application-defined business observation**. For example, `shop.order.place` is treated as a stable technical name; order channel is low cardinality, while a correlation ID is trace-only when data policies permit.

Create a dedicated `Observation.Context` so the convention has strongly typed inputs:

```java
package com.example.shop.observation;

import io.micrometer.observation.Observation;

final class PlaceOrderContext extends Observation.Context {

    private final String channel;
    private final String correlationId;

    PlaceOrderContext(String channel, String correlationId) {
        this.channel = channel;
        this.correlationId = correlationId;
    }

    String channel() {
        return channel;
    }

    String correlationId() {
        return correlationId;
    }
}
```

Define the convention:

```java
package com.example.shop.observation;

import io.micrometer.common.KeyValues;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationConvention;

public final class PlaceOrderObservationConvention
        implements ObservationConvention<PlaceOrderContext> {

    public static final String NAME = "shop.order.place";

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof PlaceOrderContext;
    }

    @Override
    public String getName() {
        // Metric contract name; do not rename just to change a dashboard title.
        return NAME;
    }

    @Override
    public String getContextualName(PlaceOrderContext context) {
        // Readable name in traces; if changed, check span-name queries.
        return "place order";
    }

    @Override
    public KeyValues getLowCardinalityKeyValues(PlaceOrderContext context) {
        return KeyValues.of("order.channel", context.channel());
    }

    @Override
    public KeyValues getHighCardinalityKeyValues(PlaceOrderContext context) {
        return KeyValues.of("order.correlation_id", context.correlationId());
    }
}
```

Using this convention inside a service:

```java
// Code inside a service with ObservationRegistry injected.
// channel must be a normalized value: web, mobile, or pos.
// correlationId is a simulated ID permitted in traces.

Observation.createNotStarted(
        new PlaceOrderObservationConvention(),
        () -> new PlaceOrderContext(channel, correlationId),
        observationRegistry)
    .observe(() -> {
        // Execute order placement logic here.
    });
```

The syntax uses Micrometer Observation's `Observation.createNotStarted(ObservationConvention<T>, Supplier<T>, ObservationRegistry)` overload. Variables `channel`, `correlationId`, and `observationRegistry` exist in the service; this snippet illustrates the call site rather than a standalone compilable class.

**Key rule in this example:** keep `NAME` and key `order.channel` stable because dashboards rely on them. When you want to localize or rephrase "place order" in Grafana, edit the **panel title** first; change `getContextualName(...)` only after checking span-name trace filters.

### Why Choose Low/High Like This?

- `order.channel` takes only three values and works well for grouping metrics and traces.
- `order.correlation_id` can vary per execution, so keep it as a high-cardinality attribute if needed; never put it in metric labels.
- `correlationId` must never contain tokens, emails, or unauthorized personal data. High cardinality does not mean automatically safe.
- The name `shop.order.place` should reflect an **operation category**, not a dynamic name like `shop.order.place.ORD-12345`.

An observation may also receive extra tags from Spring Boot common tags or other observation filters. Therefore, verify the full actual label set after handlers and meter filters run.

## 5. Sharing and Governing Naming/Tagging Contracts Like an API

Conventions require deliberate governance. Maintain an "observability contract" table right inside architectural docs or internal guidelines:

| Contract element | Stable example | Rule |
| --- | --- | --- |
| Observation/meter name | `shop.order.place` | Contains no IDs or per-request values |
| Meter type | Timer | Duration measured in registry-normalized units |
| Low tag key | `order.channel` | Consistent naming across modules |
| Low tag values | `web`, `mobile`, `pos` | Controlled enum/mapping |
| Low tag key | `operation.result` | Bounded vocabulary |
| High attribute | `order.correlation_id` | Trace-only if policy permits |
| Data source | Actuator/Micrometer | Designated Prometheus/Grafana backend |
| Consumers | Panels/alerts/recording rules/SLOs | Owned and reviewed on changes |
| Compatibility policy | Preserved within release line | Breaking changes require a migration plan |

Within a development team, changes to **meter name, tag key, tag values, unit, or metric type** should be reviewed just like API changes. When upgrading libraries, compare **runtime output** against the table above because leaving source code untouched does not guarantee default semantic conventions stayed immutable.

### Practical Naming Rules

1. Use stable nouns/actions for observation names, such as `shop.order.place`; avoid version numbers in names without a clear strategy.
2. Low-cardinality keys express bounded grouping dimensions, such as `order.channel` or `operation.result`.
3. Normalize tag values before recording (lowercase, enum definitions, explicit rule for `unknown`).
4. Document units for timers, counters, or gauges and check how backends convert units.
5. Do not use localized human display names as technical tags if they are frequently edited in documentation.
6. Never use raw URL paths, exception messages, order IDs, or customer emails as metric tags.
7. Centralize shared names and tags in constants, conventions, or shared docs so each module does not invent its own style.

## 6. Why Can Changing a Tag Key or Tag Value Also "Break" Dashboards?

Suppose a counter uses tags:

```text
module.identifier=order
operation.result=success
```

A dashboard filters:

```promql
sum(
  rate(shop_order_place_seconds_count{
    module_identifier="order",
    operation_result="success"
  }[5m])
)
```

Depending on registry and metric type, actual names may differ from the example above. If `module.identifier=order` changes to `sales`, expressions hardcoding `order` stop receiving new data. If key `operation.result` changes to `outcome`, queries filtering `operation_result` also stop matching.

**Also revisit business questions when adding tags.** For instance, adding `region` to a timer multiplies series by region. A dashboard aggregating with `sum(rate(...))` still adds up accurately if scraping is complete, whereas dashboards using `sum by (...)` or narrow filters may shift meaning. If a tag has unbounded values, series count can surge even while charts still look plausible.

### Difference Between Display-Only Changes and Data Changes

| Need | Lowest-impact change |
| --- | --- |
| Rename the "Place Order" panel in Grafana | Edit **panel title** |
| Display `web` as "Website" on a chart | Use dashboard value mapping/legend |
| Improve span name readability | Review span-name queries and search rules first |
| Rename a metric | Requires versioned migration and query/alert updates |
| Retire an old tag | Audit consumers, deprecation, and historical retention |
| Break down further by `region` | Add a bounded low tag, check cardinality, and adjust aggregations |

Specifically, **Prometheus series with different tag sets are treated as separate series**. The moment labels shift, historical graphs break when dashboards filter on the old label.

## 7. Inventorying Consumers Dependent on the Convention

Before any change, know everywhere current names and tags are used. There is rarely just a single Grafana dashboard.

```mermaid
flowchart TD
    CONTRACT["Metric contract v1"]
    CONTRACT --> PANEL["Grafana panels"]
    CONTRACT --> ALERT["Alert rules / paging"]
    CONTRACT --> RECORD["Prometheus recording rules"]
    CONTRACT --> SLO["SLO / burn-rate calculations"]
    CONTRACT --> REPORT["Capacity / billing reports"]
    CONTRACT --> LINK["Runbooks and troubleshooting docs"]
```

A minimal inventory table:

| Consumer | Example dependency | Who to coordinate with |
| --- | --- | --- |
| Dashboard | `shop_order_place_seconds_count`, `order_channel` | Dashboard owners |
| Alert | Alerts on latency spikes or missing metrics | On-call/SRE |
| Recording rule | Pre-aggregated series for SLOs | Monitoring owners |
| Trace search | `span.name="place order"` | Tracing operations team |
| Runbook | Instructions querying old meter names | Dev and ops teams |
| Integration tests | Assertions on specific meters and tags | Automated test maintainers |

When you cannot locate all consumers, **treat convention changes as potentially breaking** and prepare an observed transition phase instead of renaming everything at once and hoping dashboards adapt.

## 8. Safe Migration Strategy

An intentional name/tag change should proceed through clear phases.

### Phase A — Baseline and Impact Assessment

1. Capture original meter names via `/actuator/metrics`.
2. Record series, labels, and units in `/actuator/prometheus` or the live backend.
3. Save PromQL expressions from related dashboards, alerts, recording rules, and SLOs.
4. Identify which dashboards need continuous historical data and check retention windows.
5. Determine whether the change touches observation name, contextual span name, tag key, tag value, unit, or metric type.

### Phase B — Testing with the New Contract

Deploy the change to local or staging using the same Spring Boot/Modulith/Micrometer versions intended for production. Generate representative traffic and confirm new names/tags are emitted. If the backend normalizes names, update your Micrometer-to-Prometheus mapping after inspecting live output.

For **adding a low-cardinality tag**, you can keep the metric name and existing tags while adding the new tag, though aggregation queries must be reviewed. For **renaming a metric or removing a tag**, consider parallel emission or a transition compatibility layer depending on tooling and cost.

### Phase C — Migrating Dashboards and Alerts

Two rollout models are common:

- **Synchronous cutover in one release:** use only when the app and all consumers can update nearly simultaneously with a clear rollback path.
- **Phased transition:** keep old output for a bounded period, add new output, validate both, then migrate consumers one by one.

When emitting old and new meters concurrently, **do not sum both as if they were two independent business sources**. If Prometheus stores both series for the same operation, `sum(rate(old[5m])) + sum(rate(new[5m]))` double-counts. Know when each metric is active and select the matching query.

A safe way to review dashboards during transition is having **two clearly labeled panels/series "v1" and "v2"** compared under identical workload. Switch primary queries only after explaining any discrepancy and confirming cutover timing.

### Phase D — Time-Bounded Cleanup

Once all consumers have migrated:

1. Confirm new alerts work and critical charts display data.
2. Verify runbooks, dashboard maps, and aggregation pipelines contain no stale references.
3. Account for retention: historical data may still carry old names/tags until expiry.
4. Remove compatibility code emitting legacy metrics to stop ongoing cost; archive change records.
5. Keep rollback procedures ready if the new deployment or dashboard fails.

Do not delete legacy metrics merely because code changed; first confirm **the last consumer has migrated**.

## 9. Checking Conventions at Runtime with Actuator and Prometheus

For **local** or internal staging environments, expose Actuator metrics and Prometheus according to security policies:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus"
```

Example inspection commands:

```bash
# Inspect meter names known to Actuator in this process
curl -s http://localhost:8080/actuator/metrics

# Query original Micrometer name
curl -s http://localhost:8080/actuator/metrics/shop.order.place

# Filter by a tag confirmed in availableTags
curl -s 'http://localhost:8080/actuator/metrics/shop.order.place?tag=order.channel:web'

# Inspect names/labels in live exported Prometheus format
curl -s http://localhost:8080/actuator/prometheus
```

In a Prometheus backend, look for normalized names. You may see:

```text
Name in Actuator:     shop.order.place
Name in Prometheus:   shop_order_place_seconds_count
Tag in Actuator:      order.channel
Prometheus label:     order_channel
```

The output above shows a **common pattern for a Timer**, not a guarantee of exact names. Meter type, base unit, Micrometer registry, and version can produce different names. Spring Boot instructs calling `/actuator/metrics/{name}` with **the name in code**, not the backend-normalized name.

### Verifying No Label Dimensions Are Missed

Suppose the app has three channels `web`, `mobile`, `pos`. A query calculating rate by channel might be:

```promql
sum by (order_channel) (
  rate(shop_order_place_seconds_count[5m])
)
```

If you rename `order.channel` to `sales.channel`, the Prometheus label may change to `sales_channel`. Old queries using `order_channel` do not understand the new label automatically. When verifying, check:

- Do series still cover all three defined values?
- Does the total measurement count after the convention change match executed operations?
- Do dashboard queries still group properly by each channel?
- Have alerts been tested with input data representing failure scenarios?
- Across multiple instances, are counts under- or over-counted due to scrape configuration?

**Note:** do not run `curl` against a single instance and assume system-wide totals are right; Prometheus usually scrapes and aggregates across multiple instances.

## 10. Automated Contract Checks in Tests

You can write a small test using `SimpleMeterRegistry` to catch name/tag changes introduced by your own application code. Illustrative example for `PlaceOrderObservationConvention` from section 4:

```java
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class PlaceOrderObservationContractTest {

    @Test
    void keepsNameAndLowCardinalityTags() {
        SimpleMeterRegistry meters = new SimpleMeterRegistry();
        ObservationRegistry observations = ObservationRegistry.create();

        observations.observationConfig()
                .observationHandler(new DefaultMeterObservationHandler(meters));

        Observation.createNotStarted(
                new PlaceOrderObservationConvention(),
                () -> new PlaceOrderContext("web", "demo-correlation-1"),
                observations)
            .observe(() -> { /* simulated operation */ });

        Timer timer = meters.find("shop.order.place")
                .tag("order.channel", "web")
                .timer();

        assertNotNull(timer);
        assertEquals(1L, timer.count());

        // High-cardinality ID does not become a metric label.
        assertTrue(meters.find("shop.order.place")
                .tag("order.correlation_id", "demo-correlation-1")
                .meters().isEmpty());
    }
}
```

This is a **sample test** that must sit in the same package or adjust visibility/imports of the example classes, with matching Micrometer and JUnit on the test classpath. It catches regressions in **meter names and tags of application-owned observations**; it does not replace exporter/Prometheus integration tests or tests of Spring Modulith instrumentation.

To test metrics auto-generated by Spring Modulith, run a test application with proper auto-configuration and module model, execute calls across module boundaries, and assert on actual meters/spans. Do not mock a counter and treat it as end-to-end proof.

### Schema Snapshot When Upgrading Dependencies

Beyond unit tests, a team can maintain an intentional snapshot like:

```text
Metric name: shop.order.place
Type: timer
Required low tags: order.channel
Allowed channel values: web, mobile, pos
Prohibited meter tags: order.id, customer.email
Consumers: dashboard Order Overview, alert Order Place Latency
```

When upgrading Spring Boot, Micrometer, or the Spring Modulith BOM, compare the snapshot against staging output. For framework-owned meters, distinguish **changes announced by the framework** from application config accidentally altering the schema.

## 11. Avoiding Risks When Changing Conventions in Practice

### 11.1. Keep Keys Stable and Separate Display Labels

To adopt new terminology in dashboards, edit panel titles or legend mappings first. Technical meter/label names should have a more stable lifecycle than human-facing prose. Likewise, an application module's display name may change for communication needs, whereas its identifier is usually better suited for long-term grouping.

### 11.2. Do Not Mix Identifier and Display Name

In Spring Modulith, `module.identifier=order` and `module.name=Order Management` describe two aspects of a module. Renaming the display name to "Orders" can break a dashboard hardcoding `module.name="Order Management"`. If a team needs a stable label for filtering/alerting, consider a technical key like `module.identifier`. Verify that the key is available and exported in the meter series you use.

### 11.3. Be Careful with `MeterFilter`

Spring Boot supports `MeterFilter` to customize meters conditionally, such as renaming tags. This is a valid tool, yet applying a new application-wide filter can affect many meters and alter schemas for other dashboards too.

Illustrative API example:

```java
@Bean
MeterFilter renameOrderTag() {
    // Do not apply to production before migrating dashboards/alerts.
    return MeterFilter.renameTag(
        "shop.order.place", "order.channel", "sales.channel");
}
```

Note: the snippet illustrates only **a breaking change**, omitting imports and security settings. A filter does not automatically create an alias for the old tag so both queries work simultaneously; normally it alters the meter ID used by the registry.

### 11.4. Do Not Patch Queries to "Mask" Missing Metrics

When a panel goes blank, quickly swapping the series name may make lines reappear while hiding changes in units, scraped instance counts, or calculation semantics. Verify **measurement semantics**, especially for timers, histogram buckets, and counters. Mean latency is not p95; a counter is not a gauge.

### 11.5. Verify Thoroughly Across Environments

- **Local:** run a business flow to inspect meters and tags right after editing conventions.
- **Staging:** verify Prometheus, Grafana, trace search, and alert rules close to production; run both old/new versions during concurrent rollouts.
- **Production:** monitor no-data conditions, series counts, scrape errors, ingest volume, histogram coverage, and alert behavior post-deploy.

For event-driven modules, inspect `module.events.published` and per-event-type counters separately. Renaming an event's Java class can also alter per-event metrics carrying the event name; audit dashboards depending on those names.

## 12. Practice Lab: Detecting and Handling a Dashboard-Breaking Migration

**Context:** a Spring Boot application with Spring Modulith contains `order`, `inventory`, and `payment`. The team already has dashboards tracking order counts by channel, latency of the `shop.order.place` observation, and the `module.events.published` counter.

Perform sequentially:

1. **Establish baseline:** record Micrometer names of each meter in use, tag keys and values, actual Prometheus names, and PromQL queries for at least one panel and one alert.
2. **Define a stable convention:** create `PlaceOrderObservationConvention` as shown, using `getName()="shop.order.place"` and low-cardinality `order.channel`; do not add order IDs to metrics.
3. **Write a contract test:** use `SimpleMeterRegistry` or an appropriate integration test to assert the meter name and legacy tag; test changing channel values.
4. **Introduce an experimental change:** change `getName()` to `shop.orders.placement` on a learning branch, rerun, and confirm legacy charts/rules stop matching.
5. **Test renaming a tag:** rename `order.channel` to `sales.channel`; check the label name in Prometheus and note which dashboards/alerts are impacted.
6. **Draft a migration plan:** choose synchronous update or phased rollout, specifying owners for each consumer, cutover timing, and rollback conditions.
7. **Check double-counting:** if both old and new meters measure the same business flow during transition, explain why summing them unconditionally is wrong.
8. **Restore and verify:** revert names/tags to the agreed contract or complete a controlled migration; confirm panels, alerts, and runbooks work with live data.
9. **Cross-check Modulith:** generate the module graph or inspect module metadata to find current identifiers and display names; explain why metric schemas alone do not prove valid architectural boundaries.
10. **Inspect broader observability:** if tracing is enabled, inspect span names/attributes; for async listeners, check context propagation and trace ID correlation. Explain why changing a convention does not fix propagation bugs on its own.

**Completion criteria:** learners can identify what constitutes the metrics/tracing contract, predict which changes cause missing data in dashboards or alerts, inspect live names/tags at runtime, and build a migration with baseline, testing, cutover, rollback, and post-release monitoring.

## References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module observations, event metrics, and `ModulithObservationConvention`.
- [Spring Modulith 1.4 — `ModulithObservationConvention`](https://docs.spring.io/spring-modulith/docs/1.4.x/api/org/springframework/modulith/observability/support/ModulithObservationConvention.html): interface applied to `ModulithContext`.
- [Micrometer — Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): lifecycle, contexts, conventions, filters, and handlers.
- [Micrometer — Observation Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): naming and low/high cardinality.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): observation registry, conventions, and metric/trace tags.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): meter naming, `MeterFilter`, and Actuator metrics endpoint.
- [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate()` and handling counter series.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): viewing and testing PromQL queries in dashboards.

**Key takeaway:** conventions are the data interface operators rely on every day. Every change to a name, key, value, unit, or meter type should be treated like an API change: backed by clear rationale, inventoried consumers, automated tests, and a migration plan.
