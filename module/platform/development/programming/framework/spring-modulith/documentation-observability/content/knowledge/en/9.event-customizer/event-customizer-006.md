# Avoid Putting User IDs or Request IDs in Metrics

## 1. The Problem in the Event Customizer Chapter

Suppose a Spring Boot application organized with **Spring Modulith** has the application modules `orders`, `inventory`, and `notifications`. The `orders` module publishes `OrderPlaced`; the engineering team wants to observe event publication counts by sales channel to see which channel is experiencing higher load. Spring Modulith provides **`ModulithEventMetricsCustomizer`** to add tags to the counter for each domain event type.

A very easy customization mistake is putting `userId` or `requestId` into tags because those identifiers are already present on the event and help search for individual requests. However, **metrics are designed for aggregation**, whereas user IDs and request IDs typically have huge value spaces that change continuously. Placing them in metrics can generate thousands to millions of time series, driving up costs and leaking unnecessary data.

In the **Event customizer** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** learning module, the goal is to customize metrics while safeguarding the observability quality of cross-module interactions. This lesson connects the **module graph**, **Actuator**, **event metrics**, **tracing**, and **context propagation** to determine when to use aggregated metrics versus when to locate a specific request.

After this lesson, you will be able to:

- Explain **metric tag cardinality** and why `userId`/`requestId` are dangerous when used as labels.
- Distinguish Spring Modulith's default event metrics from the **individual event counter** that a customizer can enrich with tags.
- Write a `ModulithEventMetricsCustomizer` using **bounded value sets**, such as an enum `channel=web|mobile|store`.
- Use properly access-controlled logs, `traceId`/`spanId`, and tracing instead of attaching per-request identifiers to metrics.
- Inspect real meters, detect rising cardinality, and remediate metrics that already contain dynamic IDs.

## 2. What Is a Metric Tag and How Is Cardinality Calculated?

In **Micrometer**, a meter has a **name** and **tag key/tag value** pairs. A combination of meter name and tag set typically represents a distinct measurement series in `MeterRegistry` and the metrics storage backend.

For example, the same counter name can be split into:

```text
module.events.published.orders.OrderPlaced{channel="web"}    120
module.events.published.orders.OrderPlaced{channel="mobile"}  85
module.events.published.orders.OrderPlaced{channel="store"}   30
```

These illustrative numbers show only **three channel groups**. As a result, dashboards can sum totals or analyze shifts between channels rather than treating every order as its own bucket.

**Cardinality** is the number of tag-value combinations that can occur. For independent tags, an upper bound on combinations is roughly the product of each tag's value count:

\[
N_{\text{series}} \lesssim N_{\text{module}}\times N_{\text{event}}\times N_{\text{channel}}\times N_{\text{status}}\times N_{\text{user}}
\]

This is a **theoretical upper bound**, not the exact series count of an application; not every combination will appear. For instance, with two channels, three outcomes, and 50,000 user IDs, a single meter could require up to `2 × 3 × 50,000 = 300,000` combinations—even before considering instances, environments, or event types. Replacing user IDs with a fresh request ID per request causes cardinality to grow monotonically with traffic.

| Tag Value | Typical Cardinality | Suitable for Metrics? |
| --- | --- | --- |
| `module.identifier=orders|inventory|notifications` | Small, bounded by module count | Yes |
| `eventType=OrderPlaced|OrderCancelled` | Bounded by event type count | Yes |
| `channel=web|mobile|store` | Small if controlled by enum/allowlist | Yes |
| `outcome=success|failure` | Small, clear grouping | Yes |
| `userId=...` | Can reach hundreds of thousands or millions of values | **Avoid** |
| `requestId=...` / `traceId=...` | Nearly a distinct value per request | **Avoid** |
| `email=...`, exact IP, URL containing IDs | High diversity, potentially sensitive | **Avoid** |

### 2.1. Consequences Go Beyond Charts

- **Application memory:** every new label set can allocate another meter that the registry retains; counters do not disappear once a request finishes.
- **Metrics backend:** time series, sample ingestion, and indexing/storage/query costs grow alongside incoming data.
- **Reliability:** exporters, collectors, or backends can hit quotas, lag on writes, or drop part of the series.
- **Security:** user IDs or emails can surface in Prometheus labels, dashboards, queries, operational logs, and exports.
- **Low analytical value:** a chart of "total events by user ID" where each ID appears only a few times rarely supports alerting on module health.

**Renaming the tag** from `userId` to `subject`, **hashing the ID**, or placing the ID in the **meter name** still preserves just as many distinct values; none of those fix cardinality. Hashing sometimes reduces direct identifiability, yet neither guarantees anonymity nor reduces series counts.

## 3. Exactly Which Metric Does Spring Modulith Allow Customizing?

In Spring Modulith 2.x, observability support records two counter groups when domain events are published:

| Counter | Documented Default Tags | Role |
| --- | --- | --- |
| `module.events.published` | `module.event.type`, `module.identifier`, `module.name` | Aggregates event publications; filterable by module and event type. |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | `module.identifier`, `module.name` | Individual counter for the event type; supports adding business tags via `ModulithEventMetricsCustomizer`. |

**`ModulithEventMetricsCustomizer` customizes the individual counter for a specific event type**, such as `OrderPlaced`, via a callback receiving the event and a `Counter.Builder`. Do not assume that adding a `channel` tag to the individual counter also adds it to the all-events `module.events.published` counter; the two meter types have distinct purposes and tag conventions.

For example, when `OrderPlaced` is published once, Spring Modulith may record it in both the **all-events** and **per-event** counters. When calculating total publications, do not add both meter groups together, as that would **double-count** the same publication.

### 3.1. Declaring the Right Dependencies

With **Spring Modulith 2.x**, if you only need instrumentation, use `spring-modulith-observability-core` at runtime; when **Java code references** the customization API, you must add `spring-modulith-observability-api` to the compile classpath:

```groovy
// build.gradle (example, assuming compatible Spring Boot/Modulith BOM version management)
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'org.springframework.modulith:spring-modulith-observability-api'
    runtimeOnly 'org.springframework.modulith:spring-modulith-observability-core'
}
```

If you already use `spring-modulith-starter-insight`, observability core is pulled in transitively; when source code must compile a customizer, still verify that the API artifact is on the compile classpath. Artifact names and configuration may differ in older Spring Modulith versions, so cross-check your active BOM.

## 4. Anti-Pattern: Attaching User ID or Request ID to a Counter

Suppose each `OrderPlaced` carries user info and each HTTP request has a correlation ID. The **anti-pattern** below shows a tag design mistake:

```java
// ANTI-PATTERN - DO NOT PUT THIS IN YOUR APPLICATION!
// Assumes userId and requestId variables are taken from the event/request.
counterBuilder.tags(
    "userId", userId,
    "requestId", requestId
);
```

Every new request can create a completely new tag set, even though every request produces `OrderPlaced` from the same `orders` module. With 10,000 orders carrying distinct request IDs, up to **10,000 series** can emerge for that single per-event metric (if all publications are recorded without cap rules).

Another flawed design is putting the ID in the **counter name**:

```text
module.events.published.orders.OrderPlaced.user-123
module.events.published.orders.OrderPlaced.user-456
...
```

Here, instead of exploding tag combinations, the application creates many meter names, still overloading the registry and backend. Micrometer notes that its high-cardinality tag detector cannot catch every case where dynamic values are embedded in **metric names**.

### 4.1. Why "High-Cardinality Tags" Do Not Apply to `Counter.Builder`

In **Micrometer Observation**, `lowCardinalityKeyValue(...)` is intended for keys with small value sets usable as metric tags; `highCardinalityKeyValue(...)` holds metadata for tracing/observation that meter handlers **do not use as metric tags**.

However, when you call `Counter.Builder.tags(...)` directly inside `ModulithEventMetricsCustomizer`, **there is no low/high cardinality distinction**: every tag you add becomes a tag on the registered meter. You cannot fix this by naming a key `high.userId`; the proper fix is **never adding dynamic IDs to `Counter.Builder`**.

If an investigation truly requires an identifier for each execution, use trace/correlation IDs with proper access controls instead of turning a counter into a per-request log.

## 5. The Right Way: Tags from a Fixed Value Set

For dashboards to track `OrderPlaced` by **sales channel**, model the channel as an enum:

```java
// com/example/shop/orders/SalesChannel.java
package com.example.shop.orders;

public enum SalesChannel {
    WEB, MOBILE, STORE
}
```

The event still carries its business ID, but **that ID is not used as a metric tag**:

```java
// com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId, SalesChannel channel) {}
```

Customizer bean:

```java
// com/example/shop/observability/EventMetricConfiguration.java
package com.example.shop.observability;

import java.util.Locale;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;
import com.example.shop.orders.OrderPlaced;

@Configuration(proxyBeanMethods = false)
class EventMetricConfiguration {

    @Bean
    ModulithEventMetricsCustomizer orderEventCustomizer() {
        return metrics -> metrics.customize(
            OrderPlaced.class,
            (event, counter) -> {
                // Only three fixed values: web, mobile, store.
                counter.tags("channel",
                    event.channel().name().toLowerCase(Locale.ROOT));
            }
        );
    }
}
```

The official API defines `ModulithEventMetricsCustomizer.customize(ModulithEventMetrics)`. The `ModulithEventMetrics` interface provides the `customize(Class<T>, BiConsumer<T, Counter.Builder>)` overload matching the `(event, counter)` callback in this example. This is how you **customize the counter for one domain event type**.

Premises of this example:

- `channel` is always validated before publishing the event; if sourced from a client string, map it to an enum or allowlist—**never** attach arbitrary raw strings.
- The channel count is strictly the three known values; if missing values can occur, pick a fixed label like `unknown` based on business rules.
- `orderId` remains on the event for order processing, while the customizer **never reads** it to create a tag.
- The customizer bean must be scanned by Spring, and the Modulith version must support this API.

### 5.1. An Easy-to-Govern Tagging Rule

| Analytical Goal | Tags to Add | Do Not Add |
| --- | --- | --- |
| Count events by order source | `channel=web|mobile|store` | `userId`, phone number |
| Count by outcome category if using a dedicated processing metric | `outcome=success|failure` | Exception text or free-form error message |
| Count by error category | `error.category=timeout|validation|dependency` | Stack traces, error codes containing random values |
| Count by module/event type | Default `module.identifier`, `module.event.type` per meter | `orderId`, `requestId`, `traceId` |

If values vary by customer configuration, tenant, or input content, ask: **is the value set bounded over the entire operational lifecycle?** "We only have five tenants right now" is not enough to assume tenant IDs are low cardinality if tenant count can grow without bound.

## 6. Using Logs and Traces to Find a Specific Request

When investigating "what happened to the request for this order?", metrics without detailed IDs still pair cleanly with other signals:

```mermaid
flowchart LR
    A["OrderPlaced is published"] --> M["Counter by module/event/channel"]
    A --> T["Trace with traceId / spanId"]
    A --> L["Business logs with correlation"]
    M --> D["Dashboard: rate, total, trends"]
    T --> E["Which modules/spans were traversed"]
    L --> F["Error messages, step-by-step details"]
```

| Question | Appropriate Source | Data Needed |
| --- | --- | --- |
| "When did event volume spike?" | Metrics/Prometheus | `rate()` or `increase()` by meter/module |
| "Are mobile events unusually high?" | Metrics | Fixed tag `channel=mobile` |
| "Which modules did this request traverse?" | Distributed tracing | `traceId` and module entry spans |
| "Why did the inventory listener time out?" | Traces + logs | Spans, exceptions, timings, and correlation ID |
| "Which orders did User X place?" | Authorized business records | Look up by business identifier in the proper system |

When Spring Boot/Micrometer Tracing is configured, `traceId`/`spanId` can be injected into **MDC** and printed in the log pattern. You can find a trace and open related logs, or jump from an error log to its trace.

Illustrative log format:

```text
INFO [traceId=7fa...2ac spanId=9a8...b11] orders.PlaceOrderService - order.accepted
WARN [traceId=7fa...2ac spanId=2f1...cd0] inventory.StockListener - reservation.delayed
```

**Security note:** logs and traces also require access control, retention limits, redaction, and data minimization. Just because data is "not in metrics" does not mean all user IDs, emails, IPs, tokens, or payloads should be dumped into tracing/logging. If an identifier is needed for debugging, enforce a clear justification, retention policy, and authorization level; prefer non-identifying technical correlation IDs.

### 6.1. Connecting with Context Propagation

In Modulith, `@Async` listeners or tasks submitted to executors can run on another thread. Without proper Micrometer trace/observation context propagation, listener logs can lose their correlation ID or start an unrelated trace. Therefore, verify context propagation on the right executors; across HTTP or brokers, inject/extract trace headers per transport.

Fixing context propagation enables detailed request investigation via tracing and logging. It does **not** make `requestId` a valid counter tag. A single event publication can also trigger multiple listeners, so `module.events.published` cannot confirm that all listeners succeeded.

## 7. Verifying Metrics After Customization

### 7.1. Enabling Actuator and Inspecting Meter Names

In a development environment with Spring Boot Actuator and observability core/Insight present:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus"
```

`/actuator/prometheus` requires adding the Prometheus registry (e.g., `io.micrometer:micrometer-registry-prometheus`) and exposing the endpoint. Never open metrics endpoints publicly in production; enforce network restrictions, authentication, and authorization per operational policy.

After publishing events:

```bash
# View actually created meters.
curl -s http://localhost:8080/actuator/metrics

# Default aggregate counter by event/module:
curl -s http://localhost:8080/actuator/metrics/module.events.published

# Individual counter for OrderPlaced (illustrative name per doc convention):
curl -s http://localhost:8080/actuator/metrics/module.events.published.orders.OrderPlaced
```

Customized counters are named using the module identifier and simple event type; **read the exact name from the live meter list** because names, versions, and backend normalizations can vary. The `/actuator/metrics` endpoint reports Micrometer meter names prior to exporter normalization.

### 7.2. Confirming No User/Request IDs Appear in Tags

In the individual counter response, `availableTags` or listed tags should show a small value set:

```json
{
  "name": "module.events.published.orders.OrderPlaced",
  "measurements": [{ "statistic": "COUNT", "value": 10.0 }],
  "availableTags": [
    { "tag": "module.identifier", "values": ["orders"] },
    { "tag": "channel", "values": ["web", "mobile", "store"] }
  ]
}
```

This is **simulated sample data**; real responses often also include `description`, `baseUnit`, `module.name`, and different tag ordering. For a meter with `module.identifier` and fixed `channel` values, repeated requests only **increment the counter value** without minting new tags per request.

Checks:

1. Publish multiple distinct `OrderPlaced` events with the same `channel=web`: the counter increments a single `web`-tagged series.
2. Publish sequentially from `WEB`, `MOBILE`, and `STORE`: at most three `channel` values appear under this example's convention.
3. Inspect `availableTags` and Prometheus output: confirm **none** of `userId`, `requestId`, `orderId`, email, or trace ID appear.
4. Compare the individual `OrderPlaced` counter against all-events `module.events.published`; `channel` comes from the per-event customizer and does not automatically appear on the all-events meter.
5. After restarts and across multiple instances, remember counters follow the registry/instance lifecycle; use `rate()`/`increase()` properly to analyze trends.

If exporting to Prometheus, meter/tag names are typically transformed into Prometheus format. Inspect `/actuator/prometheus` directly to confirm real series and labels before writing PromQL. Do not treat the JSON example above as your project's measured output.

## 8. Adding Cardinality Guardrails in Micrometer

The best safeguard is **controlling values where tags are added**. In addition, `MeterFilter` can act as a safety net so a buggy deployment cannot spawn excessive series.

### 8.1. Capping the Number of Tag Values

Micrometer provides `MeterFilter.maximumAllowableTags(...)`. Illustrative example if choosing a policy of at most four `channel` values across publication meters:

```java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class MetricCardinalityGuard {

    @Bean
    MeterFilter limitPublicationChannels() {
        return MeterFilter.maximumAllowableTags(
            "module.events.published",
            "channel",
            4,
            MeterFilter.deny()
        );
    }
}
```

This example is a **guardrail**, not a substitute for validating events/channels upfront. If a fifth value arrives, new meters exceeding the limit are denied registration and data for those groups can be **dropped**; therefore, add logging/alerting at the input normalization point and monitor dashboards/cardinality. The number `4` is an illustrative threshold representing three channels plus a possible `unknown` value, not a Micrometer default.

The prefix `module.events.published` covers the publication counter group. Pick a condition/prefix matching your application's actual meter names and test alongside other configured meters.

### 8.2. Detecting Excessive Meter Counts

Micrometer documents **`HighCardinalityTagsDetector`**, which helps detect when meters sharing a name exceed a threshold. It is useful for spotting metrics generating too many tag combinations from dynamic IDs.

However, the detector mainly counts **meters with the same name**. It does not replace code reviews and does not catch every pattern, such as **embedding random values inside metric names**. Its API and configuration depend on your Micrometer version; check the documentation for your exact version.

### 8.3. Remediation When Dynamic IDs Already Reached Metrics

If a customizer emitting `userId`/`requestId` tags has already been deployed:

1. **Stop minting new labels:** update the customizer to remove dynamic IDs and deploy the safe version; audit all similar callers and instrumentation.
2. **Assess impact:** count series/meters, check registry and backend health, and see whether quotas were exceeded or scrape/ingest errors dropped data.
3. **Handle already-exported data:** work with monitoring administrators to check retention, dashboard/export copies, and sensitive-data deletion policies if needed. Removing a tag in code does not immediately delete stored historical series.
4. **Fix queries/dashboards:** switch filters to `module.identifier`, event type, `channel`, or bounded outcome categories.
5. **Prevent recurrence:** review every new tag; verify `availableTags`/Prometheus output and alert on meter counts or cardinality appropriate to your scale.

Never try to work around this by **truncating** or **hashing** IDs and continuing to store each ID as a separate time series; that usually just hides the symptom without reducing the number of distinct combinations.

## 9. Separating Observability Goals to Pick the Right Tool

| Need | Data to Record | What Not to Do |
| --- | --- | --- |
| Track `OrderPlaced` publications by channel | Publication counter + `channel` enum | Attach `userId` or `requestId` to the counter |
| Know which module published an event | Default `module.identifier`/`module.name` tags on meters | Build a custom module tag from arbitrary request strings |
| See which module received an event | Module entry spans, listener logs, processing outcome metrics | Infer all listeners succeeded from a publication counter |
| Compare designed architecture vs. runtime | Module graph, Modulith Actuator, traces | Treat a single trace as the complete dependency graph |
| Debug a failing request | Correlated tracing + logs with proper access control | Turn counters into per-request logs |
| Audit a specific user/order | Authorized business records, audit store if present | Use the metrics backend as an identity audit source |

### Quick Decision Examples

When the team asks **"How many `OrderPlaced` events per minute does `orders` publish from web?"**, the right solution is **counter + `channel=web` tag**, combined with `rate()` over a time interval.

When the team asks **"Which module slowed down this customer's request?"**, the right solution is looking up the authorized business record, retrieving its correlation/trace ID, and inspecting **module spans, logs, and the tracing backend**; if listeners run asynchronously, verify context propagation to follow the execution flow.

When the team asks **"Are we publishing more events while the email listener is slowing down?"**, compare publication rates against consumer metrics, logs, and traces. **An incrementing event publication counter does not confirm any listener completed.**

## 10. Pre-Production Checklist for Customizers

| Question | Passing Criterion |
| --- | --- |
| Does each tag have a clear expected value count? | Uses an enum/allowlist or a small, stable value set; no free-form strings. |
| Are user ID, request ID, trace ID, or order ID attached? | **No** individual user/request/order IDs are included. |
| Are IDs converted into metric names? | No dynamic metric names generated. |
| Is it clear which metric the customizer affects? | Per-event counter and all-events counter are clearly distinguished. |
| Were metrics verified in a running app? | Checked `/actuator/metrics` and registry/exporter to confirm exact labels. |
| Is there a plan for cardinality growth? | Tag review process, meter-count monitoring, and reasonable limits in place. |
| Is there another lookup path for debugging one request? | Tracing/log correlation or authorized business audit exists. |
| Are metrics/traces/logs data protected? | Access control, retention, redaction, and Actuator endpoint restrictions in place. |

## 11. Key Takeaway

**Do not use `userId`, `requestId`, `traceId`, or `orderId` as metric tags** just to make a single execution easy to search. In Micrometer, each new tag combination can allocate a new meter/time series; in Spring Modulith, `ModulithEventMetricsCustomizer` attaches tags directly to the `Counter.Builder` of the **per-event metric**, meaning any dynamic value risks becoming an unbounded dimension.

Prefer controlled **low-cardinality tags** such as `module.identifier`, event type, `channel` enums, or fixed outcome categories. Use **metrics** to monitor trends, the **module graph/Actuator** to view architecture, **tracing** to follow module entry points, and **properly authorized logs/audits** to investigate individual requests. That keeps your observability stack genuinely useful while controlling cost and reducing data-leak risk.

## References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): the two event metric groups, default tags, and `ModulithEventMetricsCustomizer` examples.
- [Spring Modulith — ModulithEventMetricsCustomizer API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetricsCustomizer.html): contract for customizing event metrics.
- [Spring Modulith — ModulithEventMetrics API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetrics.html): `customize(Class<T>, BiConsumer<T, Counter.Builder>)`.
- [Micrometer — High Cardinality Tags Detector](https://docs.micrometer.io/micrometer/reference/concepts/high-cardinality-tags-detector.html): consequences, user/request/trace ID examples, and detecting excessive meters.
- [Micrometer — Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html): `maximumAllowableTags(...)`, capping, and denying meters.
- [Micrometer — Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): distinguishing low vs. high cardinality and keys used as metric tags.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): MeterRegistry, Actuator metrics endpoint, meter filters, and inspecting live tags.

> **Version scope:** Examples use Spring Modulith 2.x and matching Micrometer APIs, with dependencies managed via your project BOM. Numbers, Actuator outputs, and counter names in this lesson are illustrative examples that must be verified against your live environment. This lesson belongs to STEP 4 and will undergo subject-matter review in the subsequent QA step.
