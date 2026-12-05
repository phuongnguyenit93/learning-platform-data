# Checking Cardinality Before Deploying to Production

## 1. Context: The System Runs Fine, Yet Metrics Cause Overload

A Spring Boot e-commerce application is divided into **application modules** `orders`, `inventory`, and `payments`. The development team uses Spring Modulith to verify the module graph, record **event publication metrics**, create module-entry observations, and inspect tracing across modules.

In development, the team adds an `order.id` tag to the `OrderPlaced` event counter to look up metrics per order. Ten test orders work fine. Once deployed to production, hundreds of thousands of orders are created; each UUID becomes a new tag value, and each value can spawn another **metric time series**. The consequences can include rising JVM memory, Prometheus ingesting many new series, high storage costs, and slow dashboard queries.

This scenario shows: **having accurate metric values does not mean the metric design is safe under load**. Before pushing observability to production, you must verify cardinality using data close to real traffic.

The lesson **“Checking Cardinality Before Deploying to Production”** belongs to the **Cardinality** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. The module uses Spring Modulith to generate documentation of application module boundaries and observe interactions via the module graph, Actuator, event metrics, tracing, and context propagation. This lesson focuses on verifying **how many metric series can be generated** when enabling or changing instrumentation, especially domain event metrics.

After this lesson, learners will be able to:

1. Distinguish the cardinality of a tag, the meter count in one JVM, the active series count on the backend, and **series churn** over time.
2. Identify tags with finite value sets prior to deployment and spot dynamic IDs/URIs prone to high cardinality.
3. Establish a **series budget** per metric family, instance count, and infrastructure-added labels.
4. Test cardinality directly inside the Spring-managed `MeterRegistry` and verify through Spring Boot Actuator.
5. Measure series counts and newly appearing series over time in Prometheus or an equivalent backend.
6. Use `MeterFilter` as a controlled guardrail without treating meter denial as fixing the root cause.
7. Build a **GO / NO-GO** criteria table along with a rollback plan if metric explosions appear after deployment.

> **Scope:** Metric names, tags, and Spring Modulith APIs follow the referenced official documentation; load figures, budgets, and series counts below are **hypothetical data for practicing calculations**. Production thresholds must be determined from your specific environment, backend architecture, and operational budget.

## 2. Four Concepts You Must Distinguish

### 2.1. Cardinality of a Tag

**Tag cardinality** is the number of **distinct values** that can appear under the same tag key.

| Tag | Example Value Set | Assessment |
| --- | --- | --- |
| `module.identifier` | `orders`, `inventory`, `payments` | Usually low, tied to module count |
| `module.event.type` | Event types defined in code | Usually low if backed by a finite class set |
| `sales.channel` | `web`, `mobile`, `pos` | Low if drawn from a fixed enum |
| `outcome` | `success`, `failure`, `skipped` | Low with a clear contract |
| `order.id` | A different UUID per order | High; grows with business volume |
| `user.id` | A different value per user | High; grows with account count |
| `trace.id` | Nearly one value per trace | High; never use as a metric tag |
| `uri` containing IDs | `/orders/1`, `/orders/2`, ... | High; use a route template instead |
| `error.message` | Error string with dynamic parameters | Can be very high and leak data |

**String length does not determine cardinality.** Three fixed long values have low cardinality; one million distinct short codes still have high cardinality. Nor should you assume tags named `region`, `partner`, or `status` are always finite: inspect actual generated values and grouping rules.

### 2.2. Meter Identity and Series Count in One Registry

Micrometer identifies meters by **name** and **tag set**; for the same metric name, two different tag-value combinations normally have different `Meter.Id`s.

Conceptual example:

```text
module.events.published.orders.OrderPlaced{
  module.identifier="orders", sales.channel="web"
}

module.events.published.orders.OrderPlaced{
  module.identifier="orders", sales.channel="pos"
}
```

These two entries represent **two series**, despite sharing one counter name. If `order.id` is added with a distinct UUID per order, the number of identities can grow with order volume.

On the JVM, `MeterRegistry.getMeters()` lets you inspect registered meters. This check reflects **the current instance only**; it excludes labels added by Prometheus, other instances, backend-stored series, and histogram bucket expansion.

### 2.3. Active Series vs. Series Appearing Over a Time Range

- **Active series at a point in time:** metric name + label set pairs currently receiving fresh samples on the backend.
- **Distinct series over a time window:** label sets that appeared at any point during a window such as 24 hours.
- **Series churn:** the rate at which new series are created or vanish over time, e.g., due to containers cycling continuously or runtime IDs in labels.

A chart reporting only **500 active series** can hide **50,000 distinct series that appeared over the day**. Churn increases index, compaction, and storage overhead even when concurrent active series stay moderate.

### 2.4. Series Count Can Differ from JVM Meter Count

Prometheus and similar backends may attach extra labels such as `job`, `instance`, `cluster`, `namespace`, `pod`, and `environment`. Each distinct combination is stored as a separate series. In addition:

- A counter may gain a `_total` suffix when exported through Prometheus.
- A timer or histogram can export **multiple series** for count, sum, and individual buckets.
- Percentiles or SLO buckets can multiply series by bucket count and tag set.
- A multi-instance application exporting the same meter name creates separate series per instance/target.

Therefore, **never rely solely on the meter count in `MeterRegistry` to determine total backend cardinality**.

## 3. Estimating Series Before Measuring: Model and Limits

### 3.1. Upper-Bound Formula for Budgeting

For a **metric family**, suppose tags have `c1, c2, ..., ck` values respectively, across `N` instances:

\[
S_{\text{upper}} \le N \times \prod_{i=1}^{k} c_i
\]

In this formula, `S_upper` is the naive maximum number of combinations assuming independent dimensions. For histograms, multiply/adjust further by the number of series emitted by the exporter per label set.

**Do not treat the formula as measured series count.** For example, `module.identifier` and `module.name` have a one-to-one mapping; 6 modules usually produce 6 identifier–name pairs, not 36. A domain event type also normally belongs to a specific module; not every module × event type pair exists.

### 3.2. Example Calculation for the Aggregate Counter

Suppose an application has 4 modules, each publishing 3 distinct event types, running across 6 instances with 2 environment labels. The aggregate counter `module.events.published` groups by `module.identifier`, `module.name`, and `module.event.type` by default.

A **coarse upper bound** would be:

\[
4 \times 4 \times 12 \times 6 \times 2 = 2\,304
\]

However, reality dictates each identifier matches exactly one display name and each event type belongs to one module. Hence, if all 12 module–event pairs appear on every instance across both environments, a tighter estimate is:

\[
12 \times 6 \times 2 = 144\ \text{series}
\]

The figure 144 is still an **assumption**: some events may not have fired yet so their meters do not exist, or the exporter adds extra labels. Runtime verification is required for exact counts.

### 3.3. Explosion Example When Adding an Uncontrolled Tag

Suppose the dedicated counter `module.events.published.orders.OrderPlaced` has `sales.channel` with three values across 6 instances. Then there are at most roughly:

\[
3 \times 6 = 18\ \text{series}
\]

If a developer adds `order.id` with 50,000 UUIDs appearing over an interval, where each UUID pairs with one channel and each event is emitted from one instance, series count for this dedicated counter family can approach **50,000**, even though it is not `50,000 × 3 × 6` by independent multiplication.

This illustrates two lessons:

- **Actual series are combinations that occurred**, reflecting correlations among tags.
- **A single unique-ID tag can dominate total cardinality**, even when all other tags are low.

### 3.4. Do Not Forget Histograms

Suppose a module-entry observation is converted into a timer by the metrics handler. If the same meter name/tag set exports `B` buckets, the backend can store roughly `B` bucket series **plus** count and sum (depending on histogram type and exporter).

Thus, adding labels to a histogram-enabled timer can be far more expensive than adding labels to a plain counter. When budgeting, inspect settings such as `management.metrics.distribution.percentiles-histogram`, SLOs, and active distribution statistics for your exact Spring Boot version.

## 4. Spring Modulith Event Metrics: Right Counter Family and Tag Set

### 4.1. Two Counter Families

Spring Modulith records domain event publications with two families:

| Micrometer Name | Role | Default Low-Cardinality Tags |
| --- | --- | --- |
| `module.events.published` | Aggregate counter of all instrumented event publications | `module.event.type`, `module.identifier`, `module.name` |
| `module.events.published.<moduleIdentifier>.<simpleEventTypeName>` | Per-event-type counter per module | `module.identifier`, `module.name` |

For example, an `OrderPlaced` event from the `orders` module can produce a dedicated counter named:

```text
module.events.published.orders.OrderPlaced
```

Notice the difference: **`module.event.type` belongs to the default tags of the aggregate counter**, not the default tags documented for the per-event counter. The per-event counter already encodes the event type in the metric name.

**Do not sum counts from both families to get total events**, since the same publish can be recorded in both.

### 4.2. Why Are the Default Tags Suitable?

- `module.identifier` is the module's technical identifier, usually drawn from the module set defined in the architecture model.
- `module.name` is the module display name, usually correlated with the identifier.
- `module.event.type` classifies event classes/contracts defined in source code.

These three tags **usually have low cardinality** when module metadata and event types are stably governed. If custom logic assigns dynamic event/module names per request, re-verify; tag names alone do not guarantee safe values.

### 4.3. `ModulithEventMetricsCustomizer` Is Where Risky Tags Easily Creep In

Spring Modulith supports `ModulithEventMetricsCustomizer` to attach tags to **per-event-type counters**. A customizer reading `OrderPlaced.channel()` from an enum is sound; reading `OrderPlaced.orderId()` and attaching `order.id` is a cardinality mistake.

Do not confuse this customizer with `ModulithObservationConvention`. Conventions govern module-entry observations; the event metrics customizer governs event publication counters. A tag on a module-entry span **does not automatically become a tag on event publication counters**.

### 4.4. Traces Carry IDs, but Metrics Should Not

Sampled traces follow **one** execution flow and can carry granular metadata within security policies. Metrics aggregate across **many** executions.

Do not put `orderId`, `customerEmail`, `userId`, or `traceId` into event counter tags just to look up one request. Use trace/log correlation and business stores for that purpose, while keeping secrets/PII out of every signal.

## 5. Before Deployment: Establish a Tag Contract

### 5.1. Every Metric Needs an Ownership and Purpose Spec

Do not start by adding a bunch of tags and checking later if they are useful. For every important metric family, document upfront:

| Contract Field | Example |
| --- | --- |
| Metric family | `module.events.published` |
| Purpose | Analyze publish rate by module and event type |
| Unit | Event publication count |
| Owners | Application team and operations team |
| Allowed tag keys | `module.identifier`, `module.name`, `module.event.type` |
| Value sources | Spring Modulith application-module model and event types |
| Value bounds | Controlled module and event class counts |
| Forbidden tags | `order.id`, `user.id`, `trace.id`, payload, email |
| Listener outcomes | **Not measured by publication counters** |
| Sample query | Publish rate by `module.identifier` |
| Budget threshold | Derived from baseline and permitted growth |

For the dedicated `OrderPlaced` counter, the contract can add `sales.channel∈{web,mobile,pos}` and forbid UUIDs as tags.

### 5.2. Use a Tag Triage Table Before Expanding

| Proposal | Initial Verdict | Condition |
| --- | --- | --- |
| `module.identifier` | Accept | Uses values from Modulith metadata |
| `module.event.type` | Accept for aggregate counter | Event types come from a finite class/contract set |
| `sales.channel` | Acceptable | Values controlled via enum/allowlist |
| `result` | Acceptable | Clear success/failure semantics at measurement point |
| `region` | Acceptable | Controlled value set, included in budget |
| `partner.id` | Needs review | Partner count may grow quickly with business |
| `order.id` | Reject | A new value for every order |
| `error.message` | Reject | Dynamic string, prone to leaking sensitive data |
| `uri` like `/orders/123` | Reject | Use template `/orders/{id}` at web instrumentation layer |
| `pod.uid` | Do not use as business metric tag | Use infrastructure labels at scrape layer if needed |

An enum with 3 values today can grow to 30 over a few years. Therefore, contracts must be reviewed whenever new enum values, modules, or domain event types are added.

### 5.3. For Each Tag, Answer Seven Questions

1. Which **operational question** does this tag answer?
2. Can the maximum value set over the next 6–12 months be estimated?
3. Do values come from an enum/metadata or from free-form text/IDs?
4. Does the tag duplicate an already existing classification dimension?
5. Which **counter** receives the tag, and does it really belong on every event type?
6. Does Prometheus/the backend add labels that multiply combinations further?
7. If we drop this tag to cut series, which dashboards/alerts are affected?

If there is no clear purpose or the value set cannot be bounded, **keep the tag out of the metric**.

## 6. Setting Budgets and GO / NO-GO Criteria

### 6.1. Budget Categories to Maintain

A budget is not a single universal number across all systems. Define it across layers:

| Budget | Unit | What to Measure |
| --- | --- | --- |
| Per-tag cardinality | Distinct value count | E.g., at most 3 sales channels |
| Per-meter-family | Active series count | E.g., for dedicated `OrderPlaced` counter |
| Per-service | Total active series | All metrics exported by the service |
| Series churn | New series per 1h/24h | Impact of IDs, restarts, and pods |
| Ingestion | Samples/sec or bytes/day | Scrape/storage cost |
| Query latency | Dashboard/alert execution time | Query responsiveness after change |

**Illustrative budget example:** Before the change, equivalent-scale staging has 5,000 active series for the service; the customizer change may add at most 150 active series under standard load and create no more than 10% extra churn vs. baseline over the same window. This is **not a universal recommended threshold**. Organizations must pick their own numbers based on load, retention, backend pricing, SLO goals, and headroom.

### 6.2. Record a Comparable Baseline

Before deploying a new build, record:

- Commit/build version, instrumentation configuration, exporter, and scrape interval.
- Instance/pod count, environment, infrastructure labels, and traffic load.
- Active series per service and per metric family.
- Distinct series observed over 1h/24h, if supported by the backend.
- Ingestion sample rate, storage volume, or associated cost.
- Runtime of critical queries/dashboards.
- Data from a representative load window, not only idle periods.

**Compare like-for-like.** If instance count doubles, total series growth is expected. To isolate a code change, normalize by instance count, traffic profile, and scrape configuration.

### 6.3. NO-GO Conditions

Block a change before production if any of the following evidence appears:

- User IDs, order IDs, tokens, timestamps, or raw URLs appear in metric tags.
- Series count exceeds the agreed budget under test load.
- New series creation rate climbs continuously with no explainable cap.
- A `MeterFilter` has to reject valid business tag values.
- Dashboards misinterpret counts or double-count both event counter families.
- There is no way to measure/verify in the registry or suitable backend.
- No owner is accountable for labels and the monitoring/rollback plan.

Exceeding a budget should be tied to **concrete measurements**, not vague remarks like “looks like lots of labels.”

## 7. Example of a Safe Customizer for `OrderPlaced`

### 7.1. Domain Event and Finite Channel

Example `orders` module:

```java
package com.example.shop.orders;

import java.util.UUID;

public enum SalesChannel {
    WEB, MOBILE, POS
}
```

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId, SalesChannel channel) {
}
```

`orderId` remains in the payload so business logic can identify the order; it **is not placed in meter tags**. `SalesChannel` has only three values.

### 7.2. Registering `ModulithEventMetricsCustomizer`

When declaring a bean using Spring Modulith's compile-time API, e.g. with Gradle:

```groovy
dependencies {
    implementation 'org.springframework.modulith:spring-modulith-observability-api'
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

The project must use a compatible Spring Boot plugin/BOM and Spring Modulith BOM; do not mix versions from different release lines. If using HTTP Actuator or Prometheus, add the web/registry dependencies required by your application.

Bean:

```java
package com.example.shop.orders;

import java.util.Locale;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;

@Configuration(proxyBeanMethods = false)
class OrderEventMetricsConfiguration {

    @Bean
    ModulithEventMetricsCustomizer eventMetricsCustomizer() {
        return metrics -> metrics.customize(
            OrderPlaced.class,
            (event, builder) -> builder.tag(
                "sales.channel",
                event.channel().name().toLowerCase(Locale.ROOT)
            )
        );
    }
}
```

In this case, `sales.channel` comes solely from `web/mobile/pos`. There is no need to re-add `module.identifier` or `module.name`, because Spring Modulith supplies the default module tags on the per-event counter.

**Important:** The `Counter.Builder.tag(...)` callback **does not automatically know** whether a value is high-cardinality. If `event.channel()` were replaced by `event.orderId()`, the application could generate huge numbers of meter identities. Code review and tests are essential—do not blindly trust the word “customizer.”

### 7.3. Define Rules for Abnormal Data

For example, `event.channel() == null` causes `name()` to throw an exception. Do not silently turn invalid inputs into strings holding dynamic details. Pick an explicit policy:

- Reject invalid events **before publishing**.
- If business rules permit, normalize to **one** `UNKNOWN` enum/bucket.
- Count invalid-data occurrences with a counter carrying **bounded tags**, and log details securely.

Never let a customizer become a source of millions of unexpected tag values.

## 8. Pre-Deploy Testing Directly in `MeterRegistry`

### 8.1. Why Test the Registry?

It is the layer closest to the measurement source: you can inspect the **actual `Meter.Id`s registered** before Actuator, Prometheus, or dashboards.

An integration test should:

1. Boot the Spring Boot application context with real instrumentation.
2. Inject the **actual Spring-managed `MeterRegistry`**.
3. Publish a representative set of events, with different UUIDs sharing channels.
4. Read all meters matching the target name family.
5. Assert forbidden tags are absent and only allowed channels appear.
6. Measure the count of distinct meter identities after running, comparing against the per-instance budget.

Do not spin up a standalone `SimpleMeterRegistry` and manually increment a counter to claim the Spring Modulith customizer works. Such a test only checks Micrometer syntax.

### 8.2. Example Event-Publishing Service

```java
package com.example.shop.orders;

import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ApplicationEventPublisher events;

    public OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void place(UUID id, SalesChannel channel) {
        // Assume business constraints have already been validated.
        events.publishEvent(new OrderPlaced(id, channel));
    }
}
```

In real application code, business logic may need transactions, persistence, and idempotency; those concerns are outside this cardinality test's scope.

### 8.3. Test Verifying Allowed Values and Forbidden IDs

Example with JUnit 5, Spring Boot, and AssertJ:

```java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.Set;
import java.util.UUID;
import java.util.stream.Collectors;

import com.example.shop.orders.OrderService;
import com.example.shop.orders.SalesChannel;
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.MeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest(
    classes = ShopApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.NONE
)
class EventCardinalityIntegrationTests {

    private static final String EVENT_METER =
        "module.events.published.orders.OrderPlaced";

    @Autowired
    OrderService orders;

    @Autowired
    MeterRegistry registry;

    @Test
    void eventCounterUsesOnlyBoundedTagValues() {
        for (int i = 0; i < 20; i++) {
            SalesChannel channel = SalesChannel.values()[i % 3];
            orders.place(UUID.randomUUID(), channel);
        }

        var meters = registry.getMeters().stream()
            .filter(m -> m.getId().getName().equals(EVENT_METER))
            .toList();

        assertThat(meters).isNotEmpty();

        Set<String> channels = meters.stream()
            .map(m -> m.getId().getTag("sales.channel"))
            .collect(Collectors.toSet());

        assertThat(channels)
            .isSubsetOf("web", "mobile", "pos")
            .contains("web", "mobile", "pos");

        assertThat(meters).allSatisfy(meter -> {
            Meter.Id id = meter.getId();

            assertThat(id.getTag("module.identifier"))
                .isEqualTo("orders");

            assertThat(id.getTag("sales.channel"))
                .isNotNull();

            assertThat(id.getTag("order.id")).isNull();
            assertThat(id.getTag("user.id")).isNull();
            assertThat(id.getTag("trace.id")).isNull();
            assertThat(id.getTag("customer.email")).isNull();
        });

        // With one source module and 3 finite channels,
        // this fixture must not spawn new series per UUID.
        assertThat(meters.size()).isLessThanOrEqualTo(3);
    }
}
```

**Test limitations:**

- The snippet assumes technical module identifier `orders` and the dedicated counter name format above. If your project alters module detection, fetch the actual name from the registry and update the test contract.
- Projects with extra common tags can produce additional meter identities depending on configuration; thus, the `≤3` bound applies to **a single-context/single-instance fixture with the described tags**. If other code attaches arbitrary tags, the test should fail so the team investigates.
- The test verifies cardinality **on one JVM and a sample event batch**, not replacing multi-instance staging/prod measurements.
- To prevent flakiness, do not run concurrent tasks that also increment the meters under test.
- This test must be **executed in your real project** to verify; an example in documentation is not an executed test result.

### 8.4. Check Delta Count to Avoid Confusing Cardinality Bugs with Event Measurement Bugs

You can add a test checking publish counts on the dedicated counter:

```java
@Test
void aPublishedEventIncrementsExistingChannelSeries() {
    String name = "module.events.published.orders.OrderPlaced";

    var before = registry.find(name)
        .tags("sales.channel", "web")
        .counter();

    double beforeCount = before == null ? 0.0 : before.count();

    orders.place(UUID.randomUUID(), SalesChannel.WEB);

    var after = registry.find(name)
        .tags("sales.channel", "web")
        .counter();

    assertThat(after).isNotNull();
    assertThat(after.count()).isEqualTo(beforeCount + 1.0);
}
```

`registry.find(...)` **does not create a meter**, making it suitable for verifying instrumentation. Never call `registry.counter(...)` in assertions because it can register a new counter and produce false positives.

**Series count** and **event publications** are different quantities: 1,000 `WEB` events can increment one counter 1,000 times without creating 1,000 series.

### 8.5. Check Every Critical Metric Family

Testing only `OrderPlaced` is insufficient if the service also has:

- HTTP request timers and route tags.
- JDBC/query/client instrumentation.
- Module-entry timers/observations.
- Other event types with other customizers.
- JVM, executor, and cache metrics.
- Histograms, SLO buckets, or percentiles.
- Common tags across all meters.

Maintain at least one **registry-wide** report grouped by metric prefix and distinct `Meter.Id` count per family, paired with per-group thresholds. Never conclude “the service is safe” from a single event counter test.

## 9. Actuator: Verifying Runtime Meter Names and Tag Values

### 9.1. Staging Endpoint Configuration

With Spring Boot Actuator and appropriate Modulith support, example staging configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,modulith,prometheus"
```

`prometheus` is available only with the corresponding registry; `modulith` is available only when Modulith Actuator support is registered. **Exposure does not equal access authorization**: enforce authentication, authorization, and proper management network restrictions.

### 9.2. Inspecting Registered Meters

Call:

```bash
curl -i http://localhost:8080/actuator/metrics
curl -s http://localhost:8080/actuator/metrics/module.events.published
curl -s http://localhost:8080/actuator/metrics/module.events.published.orders.OrderPlaced
```

The Metrics endpoint response has the structure:

```json
{
  "name": "module.events.published.orders.OrderPlaced",
  "measurements": [
    { "statistic": "COUNT", "value": 20.0 }
  ],
  "availableTags": [
    { "tag": "module.identifier", "values": ["orders"] },
    { "tag": "module.name", "values": ["Orders"] },
    { "tag": "sales.channel", "values": ["web", "mobile", "pos"] }
  ]
}
```

This is **mock JSON**, not captured live output. In a live environment, exact names and values must be read from runtime; metrics may not appear before an event has been emitted.

### 9.3. Reading Value Sets with `jq`

```bash
curl -s http://localhost:8080/actuator/metrics/module.events.published.orders.OrderPlaced \
  | jq -r '.availableTags[] | "\(.tag): \(.values | join(", "))"'
```

If `sales.channel` suddenly includes `"new-partner-478"` or a UUID, halt deployment until the tag source is identified.

You can filter by tag:

```bash
curl -s "http://localhost:8080/actuator/metrics/module.events.published.orders.OrderPlaced?tag=sales.channel:web"
```

**Note:** `availableTags` in a **filtered** response may omit the tag used as the filter itself. To inspect **all values of a tag**, query the **unfiltered** response.

### 9.4. Limitations of the Metrics Endpoint

`/actuator/metrics` is useful for inspecting metric names, current values, and available tag values **on the queried instance**, yet it cannot answer:

- How many distinct series were exported over the past 24 hours?
- How many instances are emitting the same metric family?
- Which labels do scrape targets attach?
- Which histogram buckets appear?
- How much did backend ingestion/storage cost grow?

Those questions require inspecting exporter output and the monitoring backend.

## 10. Verifying in Prometheus or the Monitoring Backend

### 10.1. Verify Actual Names and Labels

When using the Prometheus registry:

```groovy
dependencies {
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

Ensure the `prometheus` endpoint is exposed and secured:

```bash
curl -s http://localhost:8080/actuator/prometheus
```

Prometheus applies naming conventions; for instance, `module.events.published` may export as `module_events_published_total` and dot-separated tag keys are typically normalized to underscores.

**Do not treat names below as immutable defaults.** Check the **actual exported names** at the endpoint and adjust PromQL to match running data.

### 10.2. Count Active Series by Metric Name

Assuming the exporter actually publishes `module_events_published_total`:

```promql
count(module_events_published_total)
```

This query returns the **series count at evaluation time** for that metric name across targets scraped by Prometheus.

To see how many series each service/instance contributes, when `job` and `instance` labels exist:

```promql
count by (job, instance) (module_events_published_total)
```

To count all metric names starting with the event-publication prefix, in an environment permitting `__name__` queries:

```promql
count by (__name__) ({__name__=~"module_events_published.*"})
```

The third expression **can be expensive** if many metric families exist. Run it on staging or scoped to a specific job first, rather than overloading a production backend with a broad scan.

### 10.3. Count Series by Tag Value

Suppose the per-event counter exports as `module_events_published_orders_OrderPlaced_total` with label `sales_channel`; you can ask: how many active series exist per channel?

```promql
count by (sales_channel) (
  module_events_published_orders_OrderPlaced_total
)
```

A result of “web: 6, mobile: 6, pos: 6” likely means **each channel appears across 6 instances**. It does **not** mean 6 orders were published per channel; this counts **series**, not **events**.

To measure event rate, use `rate(...)` or `increase(...)` on the **counter**:

```promql
sum by (sales_channel) (
  rate(module_events_published_orders_OrderPlaced_total[5m])
)
```

Always distinguish:

- `count(metric)` → count of existing **series**.
- `sum(metric)` → sum of **current counter values**, easily distorted by instance restarts.
- `sum(rate(metric[5m]))` → **events/sec** rate, accounting for counter resets.

### 10.4. Inspecting Churn Over a Time Window

In PromQL, an **approximation of distinct series that had samples over 24 hours** is:

```promql
count(
  count_over_time(module_events_published_total[24h])
)
```

`count_over_time` returns one result per label set with samples in the window, and `count(...)` counts those label sets. Comparing it against current `count(module_events_published_total)` helps detect short-lived series churn.

**Limitations:** This query can be resource-intensive and does not directly measure series creation/termination rates. Retention, scrape gaps, stale series, remote write, and backend settings can affect results. When dedicated admin metrics such as TSDB head series, series creation/removal, or ingestion metrics exist, cross-check those too.

### 10.5. Reconciling with Infrastructure-Added Labels

In a cluster, Prometheus may attach `namespace`, `pod`, `instance`, or `cluster`. Therefore:

1. Record series count on one instance via the registry.
2. Record series count of the **same metric** at the exporter.
3. Count series across the backend, filtered to the right job/cluster.
4. Compare against instance counts and relabeling configuration.
5. Check whether a service is being scraped **twice**.
6. Check whether a label changing on restarts is causing high churn.

If a local JVM test shows 3 series and 100 instances show 300 series, that is an **expected scaling factor**. If it shows 30,000 series, hunt for unexpected labels or combinations.

## 11. Staging Load Testing to Conclude Cardinality

### 11.1. One HTTP Call Does Not Represent Production

Before deploying, staging should run scenarios exercising all **tag-value-producing branches**:

- Important modules and event types.
- All valid `sales.channel` and `outcome` values.
- Normal requests, validation errors, retries, and batches.
- Synchronous/asynchronous listeners if present.
- Cases with and without optional payloads.
- Multi-instance load and pod restart/rollout lifecycles.
- Safely simulated peak traffic conditions.

The goal of a cardinality test is not merely high RPS; it is **covering every code path that generates label values** in production.

### 11.2. Recommended Test Scenario

Suppose there are 6 instances, three sales channels, and 10,000 **distinct** order IDs in test data:

| Phase | Simulated Load | What to Observe |
| --- | --- | --- |
| Baseline | Build before adding custom tag, same instance count | Active series and churn |
| Warm-up | Trigger each event type once | Which meter names/tags appear |
| Classification | Place orders across all three channels | Series grow per enum, not per UUID |
| Unique IDs | Generate many distinct order IDs | Series count **does not scale with UUID count** |
| Burst | Increase event publish rate | Counters grow while unique series stay flat |
| Error/retry | Exercise valid and error paths | No dynamic error tags emitted |
| Rollout | Controlled instance restarts/replacements | Churn from infrastructure labels |
| Comparison | Compare old vs. new build | Results vs. series budget |

After each phase, snapshot the **JVM registry**, **Actuator**, **Prometheus**, and backend if available. Compare across identical time windows and instance sets to avoid false readings.

### 11.3. When Multiple Channels Exist Without Every Combination

Suppose an event only comes from `orders` and carries `sales.channel` with three values. Do not multiply the entire app's module count onto that metric to claim “risk” without analyzing actual relationships.

Conversely, adding a `partner` tag with 5,000 values solely on `OrderPlaced` can still explode the cardinality of **that dedicated counter** even though other modules never use it. Assess **each metric family individually** before rolling up to the service budget.

### 11.4. Tabulate Results

| Metric | Pre-Deploy | New Build Staging | Budget | Verdict |
| --- | ---: | ---: | ---: | --- |
| Active `OrderPlaced` series cluster-wide | 18 | 18 | ≤ 24 | PASS |
| Distinct `sales.channel` values | 3 | 3 | = 3 | PASS |
| New series when scaling from 100 to 10,000 UUIDs | 0 | 0 | = 0 from UUIDs | PASS |
| Total service active series | 5,000 | 5,120 | ≤ 5,150 | PASS |
| Distinct series in 24h | 6,000 | 8,500 | ≤ 7,500 | FAIL |
| Ingestion samples/sec | 12,000 | 14,000 | ≤ 15,000 | PASS |

Numbers in this table are purely **hypothetical**. Even though active series looks acceptable, **24h distinct series exceeding budget** triggers a **NO-GO** to investigate churn; never look only at whichever metric passes.

## 12. Setting Guardrails with Micrometer `MeterFilter`

### 12.1. Capabilities and Scope

Micrometer provides `MeterFilter.maximumAllowableTags(...)` to cap the number of **distinct values of a tag** across meters matching a name prefix. Once exceeded, another `MeterFilter` action can deny further meters.

Application example:

```java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class MetricCardinalityGuard {

    @Bean
    MeterFilter limitSalesChannel() {
        return MeterFilter.maximumAllowableTags(
            "module.events.published.orders.OrderPlaced",
            "sales.channel",
            3,
            MeterFilter.deny()
        );
    }
}
```

When defining a filter bean in Spring Boot, confirm it attaches to the **Spring-managed MeterRegistry** actually used for export. Standalone registries created manually in code are not automatically protected by this bean.

### 12.2. Why Are Filters Only a Last Resort?

Suppose code emits `sales.channel=partner-504`; once past the cap, the filter denies that meter, causing **data loss in metrics**. This protects resources without fixing the broken tag source.

Such a filter should be accompanied by:

1. Normalizing `sales.channel` to a valid enum as soon as the event is received.
2. Alerts when values are denied or meters are dropped, if observable.
3. Tests covering both allowed values and out-of-contract values.
4. Documentation of what happens when a new channel is introduced.
5. Never setting a hard cap lower than the valid business value set.
6. Reviewing `maximumAllowableMetrics(...)` if capping total meter registrations; since this also drops data, evaluate carefully.

Filters transform or deny meters **at registration time**, which does not delete series already ingested by the backend beforehand.

### 12.3. Automatically Stripping a Harmful Tag Also Carries Semantic Cost

`MeterFilter.ignoreTags(...)` or a `Meter.Id` transform can remove a tag. While that sometimes lowers cardinality, it can also merge previously distinct series into one identity or break dashboard differentiation.

To stay safe, fix the **tag emission source**, revisit operational questions, and update queries before applying broad mutating filters. Never silently merge counters with distinct meanings.

## 13. Checking Cardinality Sources Beyond Event Metrics

### 13.1. HTTP Server Metrics

HTTP instrumentations typically classify by **route template** instead of raw URIs containing IDs. Example:

```text
Good: uri=/orders/{id}
Bad:  uri=/orders/6caef2a1-...
```

If the application puts raw URLs, query parameters, or unnormalized paths into metric tags, series counts can scale per request. Whenever changing interceptors or observation conventions, verify these dynamic tags on staging.

### 13.2. Module-Entry Observations

Spring Modulith can create module-entry observations at instrumented module APIs. Attributes such as `module.identifier`, `module.name`, `module.invocation-type`, and `module.method` explain cross-module call paths.

- Module identifiers are normally a finite set.
- Method names come from code and form a finite set.
- Never construct observation names from `orderId` or `userId`.
- If a custom `ModulithObservationConvention` alters technical names dynamically, it can increase **metric names**, not just tag values.
- Tracing still requires sampling/exporter setup and context propagation; never confuse missing spans with missing metrics.

### 13.3. Databases, Messaging, and External Clients

Other instrumentations can also emit dangerous labels such as SQL statements with literal parameters, dynamic queue names, user-supplied host/path URLs, response bodies, or exception messages. Before deploying, review **every metric family enabled by new dependencies**, not just Spring Modulith.

A newly added tracing/metrics dependency can introduce meter names/tags that the project team never declared directly.

### 13.4. Debug with Traces Instead of Putting IDs on Metrics

When you need to inspect **one** order:

- Find the trace by trace ID/correlation ID.
- Use structured logs governed by security policies.
- Inspect business state or the Event Publication Registry.
- Keep counters for **rate and trends**, and tags for bounded grouping.

High-cardinality data in traces/logs still requires sensitive-data controls and retention policies; it does not mean anything can be logged indiscriminately.

## 14. Pre-Production Checklist

### 14.1. Design Checks

| Question | PASS When |
| --- | --- |
| Does every metric family have a clear purpose? | Has an owner, unit, and operational question |
| Is there a tag contract? | Keys, sources, values, and budget are documented |
| Any ID/PII in metric tags? | None present |
| Are Modulith custom tags scoped to the right counter family? | Customizer only affects intended counters |
| Aware of metrics/timers from new starters? | Actual names and labels have been inventoried |
| Evaluated histograms/SLOs? | Extra emitted series have been budgeted |
| Distinguished publication from processing? | Dashboards do not equate publish with listener success |

### 14.2. Technical Checks

| Question | PASS When |
| --- | --- |
| Do unit/integration tests run against a real registry? | Integration tests run with Spring-managed registry |
| Tested all valid tag values? | Every enum/category produces data |
| Tested many distinct IDs? | Series count does not grow per unique ID |
| Verified `Meter.Id` and tags? | Whitelist and blacklist assertions pass |
| Does Actuator return expected meter names/`availableTags`? | Verified after triggering test activity |
| Inspected actual exporter names? | Not guessing Prometheus metric names |
| Measured active series and churn? | Staging metrics compared against baseline |
| Covered realistic instance/label counts? | Measurement scope matches production |
| Tested filter impact? | Valid values are never rejected |
| Confirmed rollback procedure and monitoring owner? | Verified prior to deployment |

### 14.3. Illustrative Acceptance Criteria

A `sales.channel` change should be approved only when:

- `web`, `mobile`, and `pos` channels appear accurately.
- No UUIDs or dynamic IDs appear in `Meter.Id` or exporter labels.
- Publishing many orders with distinct IDs creates zero per-ID series.
- Per-channel event counts increment accurately and dashboards do not double-count both counter families.
- Service-wide series, per-family series, and churn under staging load remain within budget.
- Filters do not drop valid data.
- Alerts tracking series growth and telemetry health work post-deploy.

If an important item has not been measured yet, mark it **Unverified** and consider blocking rollout; never turn missing evidence into PASS.

## 15. Controlled Rollout and Rollback Plan

### 15.1. Before Deployment

- Save baseline metrics over the same time window and instance count.
- Record code version, list of customizers, meter filters, and tag schema.
- Confirm new queries/alerts match actual exporter names.
- Test rollback or feature toggles for newly added metrics if supported.
- Agree on who monitors series/cardinality charts right after rollout.

### 15.2. During Rollout

Gradually shift traffic or instances onto the new build while watching:

- Series count by service and metric family.
- Series churn / new series rate.
- Ingestion rate, query latency, and scrape/remote-write errors.
- CPU/heap tied to `MeterRegistry` and the exporter.
- Whether publication counters align sensibly with business traffic.
- Whether any code path emits out-of-contract tag values.

If series count or churn exceeds budget, halt rollout; inspect which new series labels appeared, and roll back/revert the offending instrumentation or customizer. **Do not simply scale up backend resources** if the root cause is unique IDs in tags.

### 15.3. After Rollback

Remember that series already ingested by the backend may persist in historical data until retention expires. Rollback stops new emissions from the source, yet **does not erase stored history**. Monitor the decline of active series, new series creation rate, and ingestion cost.

After fixing the tag source, rerun staging tests, compare against baseline, and update the metric contract before the next rollout.

## 16. Practice Exercise: Making a GO / NO-GO Decision

### 16.1. Hypothetical Scenario

The `orders` team adds a customizer for `OrderPlaced`. The application runs 8 instances and publishes 200,000 `OrderPlaced` events per day. Initially, the customizer used:

```java
builder.tag("sales.channel", event.channel().name());
builder.tag("order.id", event.orderId().toString());
```

When testing 100 events, the system created nearly 100 distinct series for the `OrderPlaced` counter across differing `order.id` values. After removing the second line, remaining tags consist solely of module metadata and three `sales.channel` values.

### 16.2. Analysis Questions

1. Why could the initial 100 events create nearly 100 series even with only 3 sales channels?
2. After removing `order.id`, will series count grow with the 200,000 events/day total?
3. Across 8 instances and 3 channels, roughly how many series can exist for the dedicated counter if every channel appears on every instance and no other tags exist?
4. Why must **24-hour churn** be measured instead of only active series at one instant?
5. If `module.events.published` also exists, why must you not sum both counter families for total events?
6. If Prometheus transforms metric names, where should you check actual names?
7. If a filter caps three channels while the business adds `PARTNER`, should dashboards silently drop the new series?
8. What evidence must be gathered to approve rollout after fixing the customizer?

### 16.3. Analysis Answers

- Each distinct UUID creates a new label set; `order.id` is high cardinality.
- Once the ID is removed and only three fixed channels remain, many events simply increment the **count on existing series**.
- Roughly **8 × 3 = 24 series** is the estimate for that specific counter if each instance exports all three channels and no extra labels/customizations exist; real measurement is still needed to confirm.
- Churn catches short-lived series from pod restarts or dynamic tags.
- Aggregate and dedicated counters can record **the same publication**.
- Check `/actuator/prometheus` and scrape output for actual names/labels.
- When adding a new enum value, update the contract, budget, filter, and tests; denying meters drops data.
- Both registry tests and multi-instance staging measurements across Actuator, exporter, and backend with a clear baseline are needed.

### 16.4. Sample Acceptance Report

| Item | Evidence | Example Status |
| --- | --- | --- |
| Tag contract | Customizer diff and key list | PASS |
| No `order.id` left | Inspected all relevant `Meter.Id`s | PASS |
| `channel` tag has 3 values | Registry + Actuator `availableTags` | PASS |
| Count increments per publish | Integration test delta count | PASS |
| Zero series per UUID | Tested 10,000 event IDs | PASS |
| Active series within budget | Cluster-wide staging query | PASS |
| 24h churn within budget | Backend series lifecycle query | **Unverified** |
| Rollback readiness | Runbook and feature flag if available | PASS |

With this illustrative report, **it is not yet a full GO** because the churn measurement is missing. The point of this exercise is building evidence-based conclusions and explicitly flagging gaps rather than merely reporting “tests green.”

## 17. Common Mistakes

1. **Counting tag keys instead of tag values.** A single `order.id` tag can generate endless series despite adding only one key.
2. **Multiplying all cardinalities and treating the result as actual series count.** Account for module–event pairs and correlated dimensions.
3. **Running only one local request.** Does not represent production load, value sets, or instance counts.
4. **Checking only `MeterRegistry.getMeters()` on one JVM.** Backends involve multiple targets, labels, and histogram buckets.
5. **Counting events using `count(metric)` in PromQL.** `count` counts **series**, not events.
6. **Summing both event counter families.** The same publish can be counted twice and distort dashboards.
7. **Using `orderId` or `traceId` to find single requests.** Use proper traces/logs instead of putting IDs into metric tags.
8. **Keeping any tag with a short name.** Cardinality depends on value sets, not key/value string length.
9. **Relying on `MeterFilter` to “fix” cardinality.** Denying meters drops data and masks broken tag sources.
10. **Ignoring churn.** Thousands of short-lived series per day can be costly even when point-in-time active series stay low.
11. **Forgetting infrastructure labels and histograms.** Backends can emit far more series than a single JVM suggests.
12. **Assuming metrics exist immediately at startup.** Some meters appear only after events or operations run.
13. **Embedding dynamic span IDs into metric names.** Observation/meter names must stay stable, especially with custom observation conventions.
14. **Confusing event publication with listener success.** An incrementing publish counter does not prove listeners or transactions completed.
15. **Skipping canary/rollback.** Even if staging passes, real traffic and infrastructure labels can surface unsimulated cases.

## 18. Self-Assessment Questions

1. What is tag cardinality? How does it differ from active series count and 24-hour distinct series?
2. Why can one `order.id` tag be far more dangerous than adding three channel labels?
3. Does JVM meter count equal Prometheus series count? Which factors make them differ?
4. When calculating `4 × 4 × 12` for module, display name, and event type, why might that be an overly loose upper bound?
5. Which keys are in the default low-cardinality tag set of `module.events.published`?
6. Does the dedicated `OrderPlaced` counter include `module.event.type` by default?
7. Does `ModulithEventMetricsCustomizer` affect the aggregate counter under normal usage?
8. Why must `Counter.Builder.tag("order.id", ...)` be blocked in code review?
9. Name two minimal pieces of evidence confirming `sales.channel` has only three values at runtime.
10. How do `count(module_events_published_total)` and `sum(rate(module_events_published_total[5m]))` answer different questions?
11. Why must you inspect `/actuator/prometheus` before writing PromQL?
12. Give three reasons a metric might have 3 series on the JVM yet more on the backend.
13. What does `MeterFilter.maximumAllowableTags(...)` protect, and what data loss can it cause?
14. How do you detect a change causing **churn** even when active series stay fairly stable?
15. During staging tests, when would you call NO-GO even though integration tests pass?
16. Once a rollout has created many UUID-tagged series, does rolling back immediately erase all historical series?
17. When tracing a single event, why use trace/log correlation instead of adding IDs to metric labels?

## 19. Official References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module observability, the two event publication counter families, low-cardinality tag sets, and `ModulithEventMetricsCustomizer`.
- [Spring Modulith — ModulithEventMetricsCustomizer API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetricsCustomizer.html): customizer extension point.
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): MeterRegistry, metrics endpoint, common tags, Actuator.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): exposure, access, and security.
- [Micrometer — High Cardinality Tags Detector](https://docs.micrometer.io/micrometer/reference/concepts/high-cardinality-tags-detector.html): detecting high-cardinality tags and cardinality reduction practices.
- [Micrometer — Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html): `maximumAllowableTags`, `maximumAllowableMetrics`, filtering/transforming meters.
- [Micrometer — Registry](https://docs.micrometer.io/micrometer/reference/concepts/registry.html): registration, meter identity, and registry lifecycle.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): low/high-cardinality key-values.
- [Prometheus — Aggregation Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `count`, `sum`, and grouping.
- [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, and `count_over_time`.

> **Takeaway:** Pre-production cardinality checks must flow from **tag contract → budget estimation → MeterRegistry testing → Actuator/exporter inspection → staging active series and churn measurement → GO/NO-GO decision**. With Spring Modulith, keep module and event type tags bounded, use customizers only for finite business enums, and strictly avoid turning per-event IDs into metric labels. `MeterFilter` is only the final guardrail; true safety comes from designing tag sources properly and measuring system-wide impact.
