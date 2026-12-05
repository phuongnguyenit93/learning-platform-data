# Customizing Low-Cardinality Key Values

## 1. The Problem: Observing Module Boundaries with Stable Labels

In a Spring Boot application organized with **Spring Modulith**, application modules such as `orders`, `inventory`, and `notifications` run together in a single application. Whenever a call enters an instrumented module API, Spring Modulith can create a **Micrometer Observation**. That observation can become a metric and a span when the application has configured the corresponding observation handlers, registries, and tracing bridges.

Fields attached to an observation answer: which module is processing, whether the interaction arrived via a Spring bean call or a listener, and which operations are slow or failing. However, not every field should be a **low-cardinality key value**, because metrics systems typically create a separate time series for each label combination.

In the **Observation convention** chapter of `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY`, this lesson focuses on the question:

> How do you customize low-cardinality key values for Spring Modulith observations while preserving module identity, bounding the number of metric series, and avoiding corrupting tracing data?

This is part of the broader goal: generating application module boundary documentation, viewing the module graph/Actuator, and combining event metrics, tracing, and context propagation to verify modular architecture while the system is running.

After this lesson, you will know how to use `ModulithObservationConvention`, choose bounded labels, add labels based on the observed module, verify live telemetry, and distinguish this convention from the customizer dedicated to event publication metrics.

## 2. What Does Low-Cardinality Key Value Mean?

A **key value** is a key–value pair attached to an observation, such as `module.identifier=orders`. **Cardinality** is the number of distinct values of a key or the number of label combinations that can appear in a metric group.

Micrometer distinguishes:

| Data kind | Characteristics | Example | Primary use |
| --- | --- | --- | --- |
| **Low cardinality** | Bounded, small, controlled set of values | `module.identifier=orders`, `architecture.domain=commerce` | Used for metric tags and span attributes |
| **High cardinality** | Diverse values, can grow per transaction or request | `order.id`, URL containing ID, overly detailed method signature | Mainly for traces/logs when permitted; avoid as metric tags |

In Micrometer, default observation handlers that create meters use **low-cardinality key values** as metric tags; high-cardinality key values are excluded from meter tags because they can cause the number of time series to explode. Depending on the tracing system and handler, both kinds may become attributes on spans.

Suppose a Timer `module.invocations` is recorded with the labels:

```text
module.identifier = orders
module.name = Orders
module.invocation-type = bean
architecture.domain = commerce
```

These values allow operations teams to filter and aggregate by module boundaries. In contrast, adding `order.id=<new UUID per order>` to the same Timer risks creating a new metric series for nearly every invocation.

### 2.1. How Are Observations, Metrics, and Spans Related?

```mermaid
flowchart LR
    Entry[Application module entry point] --> Context[ModulithContext]
    Context --> Convention[ModulithObservationConvention]
    Convention --> Observation[Micrometer Observation]
    Observation --> Meter[Metrics handler / Timer]
    Observation --> Trace[Tracing handler / Span]
    Meter --> Registry[Prometheus or metric backend]
    Trace --> Exporter[Exporter and trace backend]
```

The diagram shows the conceptual flow. An observation **does not automatically guarantee** appearance in every backend: metric handlers, tracing bridges, sampling, exporters, and Actuator settings must all align. `ModulithObservationConvention` determines the name and key values for an observation under the API contract, rather than replacing those transport/export components.

## 3. Default Keys on Module Entry Observations

Spring Modulith detects modules via the `ApplicationModules` model; observability supports instrumenting Spring components belonging to an application module's API. The **Module Entry Span** documentation describes these attributes:

| Key | Meaning | Classification in `ModulithObservations` API |
| --- | --- | --- |
| `module.identifier` | Technical identifier of the module | Low cardinality |
| `module.name` | Display name of the module | Low cardinality |
| `module.invocation-type` | How the module is entered, such as `bean` or `event listener` | Low cardinality |
| `module.method` | Method executing at the module entry | High cardinality |

The classification above is based on `ModulithObservations.LowKeys` and `ModulithObservations.HighKeys` in the Spring Modulith 2.2.x API. For example, a business span might have:

```text
Trace ID: abc...
Service: shop-app
Span: module invocation
Attributes:
  module.identifier = orders
  module.name = Orders
  module.invocation-type = bean
  module.method = placeOrder(...)
```

This is illustrative data, not a guarantee of the exact **span name** or rendering of every backend. `service.name` identifies the deployed workload, whereas `module.identifier` identifies the functional unit **inside** the modular monolith; one trace can contain multiple module entry spans while sharing the same `service.name`.

**Customizing low-cardinality keys should preserve the default module keys**. Dropping `module.identifier` makes dashboards and traces very hard to link back to the module graph or `GET /actuator/modulith` metadata. Promoting `module.method` to low cardinality without evaluation can multiply series counts by method count, overloads, and source refactoring.

## 4. What Kind of Extension Point Is `ModulithObservationConvention`?

Spring Modulith provides the `org.springframework.modulith.observability.ModulithObservationConvention` interface, extending Micrometer's `ObservationConvention<ModulithContext>`. `ModulithContext` holds the observation context tied to the intercepted module and call.

Relevant methods include:

| Method | Function | What to do when customizing? |
| --- | --- | --- |
| `getLowCardinalityKeyValues(ModulithContext)` | Returns low-value-count tags | Keep default tags, append new bounded-value labels |
| `getHighCardinalityKeyValues(ModulithContext)` | Returns more detailed key values | Usually keep defaults; do not auto-promote to low cardinality |
| `getName()` | Observation name used for instrumentation | Keep default name unless there is a reason and metric migration plan |
| `getContextualName(ModulithContext)` | Readable contextual name of the operation | Keep or adjust under a unified tracing convention |
| `supportsContext(Observation.Context)` | Determines contexts handled by the convention | Leave default handling for `ModulithContext` unless customization is needed |

In Spring Modulith 2.2, the interface provides **default methods** that typically delegate name and key-value retrieval to `ModulithContext`. The default convention is implemented by `DefaultModulithObservationConvention.INSTANCE`. Thus, a simple extension approach is to implement the interface and **override only the low-cardinality method**, delegating to the default implementation for built-in keys.

Do not create a convention that returns only the new label:

```java
// Anti-pattern: loses the default module labels.
@Override
public KeyValues getLowCardinalityKeyValues(ModulithContext context) {
    return KeyValues.of("architecture.domain", "commerce");
}
```

The illustration above misuses the extension point by dropping `module.identifier`, `module.name`, and `module.invocation-type`; this should not be adopted.

## 5. Configuring Dependencies to Write a Convention

With Spring Modulith versions using the 2.2.x artifact layout, an application can use the **Insight starter** at runtime and **Observability API** so custom code compiles:

```xml
<dependencies>
    <!-- Needed on the compile classpath to import convention and context. -->
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-observability-api</artifactId>
    </dependency>

    <!-- Enables Actuator support and observability at runtime. -->
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-insight</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

Use a compatible Spring Modulith BOM and Spring Boot dependency management to align versions and avoid mixing API/runtime releases. If the project does not use the starter, you can declare the corresponding runtime observability artifact, such as `spring-modulith-observability-core` in 2.2.x. Artifact names have changed between version lines; check the API docs for the exact release you deploy.

To inspect HTTP management endpoints or export traces externally, you must also configure Spring Boot Actuator, a Micrometer registry, a tracing bridge, and a compatible exporter. Having a `@Bean ModulithObservationConvention` **does not automatically turn on tracing or generate dashboards**.

## 6. Example: Adding `architecture.domain` from Module ID

Suppose the team defines three stable business domains:

| Module ID | Observed domain | Reason |
| --- | --- | --- |
| `orders` | `commerce` | Order flow |
| `payments` | `commerce` | Payment processing |
| `inventory` | `fulfillment` | Inventory management |
| `notifications` | `engagement` | Notifications |
| Unclassified new module | `other` | Bounded fallback value |

The goal is to add the `architecture.domain` tag with **at most four values** (`commerce`, `fulfillment`, `engagement`, `other`) to module entry observations, enabling dashboard filtering by domain while retaining individual module identity.

Define the class `DomainModulithObservationConvention.java`:

```java
package com.example.shop.observability;

import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;
import org.springframework.modulith.observability.ModulithContext;
import org.springframework.modulith.observability.ModulithObservationConvention;

final class DomainModulithObservationConvention
        implements ModulithObservationConvention {

    @Override
    public KeyValues getLowCardinalityKeyValues(ModulithContext context) {
        String moduleId = context.getModule().getIdentifier().toString();

        String domain = switch (moduleId) {
            case "orders", "payments" -> "commerce";
            case "inventory" -> "fulfillment";
            case "notifications" -> "engagement";
            default -> "other";
        };

        // Preserve all default Spring Modulith keys.
        return ModulithObservationConvention.super
            .getLowCardinalityKeyValues(context)
            .and(KeyValue.of("architecture.domain", domain));
    }
}
```

This example targets **Java 17+** using a switch expression. `context.getModule().getIdentifier()` retrieves the identifier of the module observed by the framework. This avoids guessing the module ID from class names, HTTP URLs, or `traceId`. If your project uses nested modules or custom ID rules, maintain the mapping table accordingly.

Register the convention as a Spring bean via configuration class `ModulithObservationConfiguration.java`:

```java
package com.example.shop.observability;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithObservationConvention;

@Configuration(proxyBeanMethods = false)
class ModulithObservationConfiguration {

    @Bean
    ModulithObservationConvention modulithObservationConvention() {
        return new DomainModulithObservationConvention();
    }
}
```

At runtime, Spring Modulith's integration will apply the matching convention bean at instrumented module entry observations. If an application has multiple beans of the convention type, verify the bean-selection/auto-configuration behavior for your version; avoid registering competing conventions without clear rules.

### 6.1. Why Is Chaining onto Default Values Important?

The snippet:

```java
ModulithObservationConvention.super
    .getLowCardinalityKeyValues(context)
    .and(KeyValue.of("architecture.domain", domain));
```

does two things: retrieves the default keys and appends the business key. Conceptually, an observation can carry:

```text
module.identifier = inventory
module.name = Inventory
module.invocation-type = bean
architecture.domain = fulfillment
```

There is no need to rewrite every default key manually. This delegation approach lowers the risk of missing tags after upgrading framework versions. Observation name, contextual name, and high-cardinality values remain governed by the default methods because the example does not override them.

### 6.2. Should Environment Be Put into `architecture.domain`?

No. Domain here classifies **architectural responsibility**; environments `dev`, `staging`, `production` are a **deployment** dimension. If you need to filter by environment, check resource attributes or infrastructure labels already present in your registry/collector rather than creating multiple keys representing `environment`.

## 7. Requirements for a Good Low-Cardinality Tag

| Criterion | How to evaluate | Good / bad example |
| --- | --- | --- |
| Bounded value set | Values can be enumerated or constrained by an enum | `commerce` good; `customerId` bad |
| Stable across requests | Does not take random or per-call generated data | Module ID good; request UUID bad |
| Clear meaning | Answers a dashboard or alerting question | `architecture.domain` groups modules |
| Shared convention | All modules use the same normalized spelling | `fulfillment`, avoiding mixed `Fulfillment`/`fulfilment` |
| No sensitive data exposure | Does not attach emails, tokens, or personal identifiers | Business bucket good; email bad |
| No duplicated metadata | Check existing tags in Modulith/OTel | Don't add `app.module` if `module.identifier` is already used |
| Change policy | Renaming a module/domain requires updating dashboards and alerts | Document mapping by version |

A call to `orders` may carry many business fields in method arguments, but `ModulithContext` primarily reflects **the module and method invocation**. Do not treat the convention as a hook to read arbitrary business arguments for tags, especially IDs or payload contents; that easily inflates cardinality and creates data-exposure risks.

When you need metrics for **event-specific** attributes, the better tool is `ModulithEventMetricsCustomizer` (see later section), with cardinality-controlled values.

## 8. Distinguishing Three Observability Extension Mechanisms

| Mechanism | Primary target | When to use? | Important caveat |
| --- | --- | --- | --- |
| **`ModulithObservationConvention`** | Observations for application module entry points (`ModulithContext`) | Add/modify names or low/high key values based on module/entry context | Preserve default keys so architectural correlation is not lost |
| **`ModulithEventMetricsCustomizer`** | Counters for a published domain event type | Add bounded business tags like `sales.channel` to the dedicated `OrderPlaced` counter | Does not automatically apply to module spans or aggregate counters |
| **Micrometer `ObservationFilter`** | Observation contexts passing through the registry where the filter is registered | Broader rules, such as adding a label across many observation types | Can affect HTTP/DB and non-Modulith observations; scope carefully |

Problem examples:

- Want to group **module call durations** by `architecture.domain`: use `ModulithObservationConvention` as in section 6.
- Want to group **`OrderPlaced` publications** by `sales.channel`: use `ModulithEventMetricsCustomizer` instead of trying to read the entire event payload from `ModulithContext`.
- Want to attach `deployment.environment` across many observation kinds: consider **resource attributes/registry/collector** before writing a global filter.

Two concepts also need to stay separate: the **module graph** describes static dependencies, whereas **Observations** describe instrumented execution. A module appearing in the graph without a span in a specific request does not mean the module disappeared from the system.

## 9. Cardinality and Cost After Adding a Key

Time-series count depends on the **actual label combinations that occur**. A simple upper-bound estimate for independent dimensions is:

\[
S_{\max} \leq \prod_{i=1}^{n} C_i
\]

where `C_i` is the number of values for the `i`-th label. However, dimensions are often **not independent**. In the section 6 example, `architecture.domain` is deterministically derived from `module.identifier`:

```text
module.identifier=orders        -> architecture.domain=commerce
module.identifier=payments      -> architecture.domain=commerce
module.identifier=inventory     -> architecture.domain=fulfillment
module.identifier=notifications -> architecture.domain=engagement
```

This has an important consequence: **the number of series does not automatically quadruple** just because `architecture.domain` has four values. For each module ID, the domain is fixed; if other dimensions remain unchanged, the number of label combinations can **stay the same** before and after adding the tag. Even so, the new label increases per-series length, index size, and mapping maintenance overhead.

Sizing example:

| Case | Assumptions | Illustrative max series |
| --- | --- | ---: |
| Before adding domain | 4 modules × 2 invocation types × 3 instances | 24 |
| Adding domain **derived from module ID** | Each module maps to exactly 1 domain | Still max 24 if other labels are unchanged |
| Adding an independent 5-value label | Each module/type/instance can encounter all 5 values | Max 120 |
| Adding `orderId` varying per request | Virtually unbounded values | Can grow with transaction volume |

Actual series counts may be lower than the upper bound because not every module has both listeners and bean entries on every instance. Beyond cardinality cost, you must consider sample rates, scrape payloads, storage costs, backend indexing, and query latency. For a single series scraped every 30 seconds, running continuously throughout a day produces roughly `86,400 / 30 = 2,880` samples/day; that is only one part of capacity estimation.

### 9.1. Independent Labels Require Clear Justification

A value like `business.priority=HIGH/NORMAL/LOW` **can** be useful if each module entry can genuinely be classified into a bounded bucket. However, pulling `priority` from a request into a convention requires ensuring a clean data source and boundary handling; if the goal is measuring per individual order, metrics are usually not the right tool.

**Do not conclude a label is low cardinality based on a small sample observed over a few requests.** Values can grow after deployment, from user-supplied free text, or by multiplying with other tags.

## 10. Verifying Observations After Applying the Convention

Test in a **development environment** with at least two business flows: a call into the `orders` module, a call into `inventory`, and if supported by the app, a `notifications` listener.

1. **Confirm code is instrumented**: calls pass through Spring components in the module API; not every internal method gets its own module entry observation.
2. **Confirm the convention bean is created**: the configuration class is scanned by Spring Boot, compatible API/runtime dependencies are present, and no other configuration replaces it.
3. **Generate real traffic**: call an order API or emit a valid event to produce observations.
4. **Inspect meters**: use Spring Boot Actuator `/actuator/metrics` if a Micrometer meter handler/registry is configured.
5. **Inspect spans**: if a tracing bridge and exporter are configured, open a trace and verify attributes `module.identifier`, `module.name`, and `architecture.domain`.
6. **Cross-check metadata**: compare against the module graph and `GET /actuator/modulith` of **the same build**; module names must match the model source.

Example minimal Actuator config for dev:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,modulith,prometheus
```

`prometheus` requires its corresponding registry; otherwise, that endpoint may not be present. Management endpoints must be secured in production, and actual paths may vary with management port and base path.

### 10.1. Reading Tags via `/actuator/metrics`

The default observation name in Modulith 2.2.x is `module.invocations` per `ModulithContext.DEFAULT_CONVENTION_NAME`. After generating traffic, try:

```bash
curl -sS http://localhost:8080/actuator/metrics/module.invocations | jq .
```

An **illustrative**, abridged response:

```json
{
  "name": "module.invocations",
  "measurements": [
    { "statistic": "COUNT", "value": 42.0 }
  ],
  "availableTags": [
    { "tag": "module.identifier", "values": ["orders", "inventory"] },
    { "tag": "module.invocation-type", "values": ["bean"] },
    { "tag": "architecture.domain", "values": ["commerce", "fulfillment"] }
  ]
}
```

This is simulated JSON. Actual meters may have additional tags, and names/results depend on Spring Boot/Micrometer handlers, versions, and instrumented calls. Before concluding the convention failed, verify whether `GET /actuator/metrics` lists that meter.

Filter for a specific module and domain using `tag` query parameters:

```bash
curl -sS \
  'http://localhost:8080/actuator/metrics/module.invocations?tag=module.identifier:orders&tag=architecture.domain:commerce' \
  | jq .
```

If this meter name is absent, check the live meter list, observation handlers, traffic generation, and custom convention before guessing a different name.

### 10.2. Reading Spans in a Tracing Backend

Hypothetical span hierarchy after instrumentation:

```text
trace: checkout
  HTTP POST /orders             (service.name=shop-app)
    module entry: orders        (module.identifier=orders,
                                 architecture.domain=commerce)
      module entry: inventory   (module.identifier=inventory,
                                 architecture.domain=fulfillment)
```

Span ordering and nesting depend on instrumentation, sampling, and context propagation; this is the expected flow to verify, not a guarantee that every step emits a span. The module name is determined by **the currently executing module**, rather than copying the caller module's labels onto all child spans.

## 11. Verifying Results in Prometheus/Grafana

With the Micrometer Prometheus registry and an exported Timer meter, metric names and labels are normalized according to the backend's naming conventions. **Do not assume** every version names them identically; inspect `/actuator/prometheus` first to see actual names.

Assuming the metric is exported as `module_invocations_seconds_count` with labels `module_identifier` and `architecture_domain`, an illustrative PromQL query is:

```promql
sum by (architecture_domain) (
  rate(module_invocations_seconds_count[5m])
)
```

The result is the **measured invocation rate by domain** (calls/second), not HTTP request rate and not event publication rate. If a single HTTP request crosses multiple modules, multiple module entry invocations can be recorded.

With a histogram/timer configured to export buckets, percentile latencies can be queried with `histogram_quantile`, though you should not write `_bucket` queries if histogram buckets are not enabled and the backend lacks those series.

To inspect the number of existing label combinations:

```promql
count by (module_identifier, architecture_domain) (
  module_invocations_seconds_count
)
```

The count may reflect multiple instances or additional label dimensions; understand your scrape setup before interpreting it as "number of modules." If a module is renamed, old and new series may coexist in historical data for some time. Dashboards should handle label changes across versions.

## 12. Common Confusion: Conventions Differ from Event Counter Customizers

Suppose `orders` publishes `OrderPlaced`, handled by `inventory` and `notifications`:

```mermaid
flowchart LR
    Orders[orders: publish OrderPlaced] --> Event[Application event]
    Event --> Inventory[inventory: listener]
    Event --> Notifications[notifications: listener]
```

Observations of module invocations and **counters of event publications** come from different instrumentation sources. For example:

| Question | Tool to use |
| --- | --- |
| Which module is running inside a module entry span? | `ModulithObservationConvention` + tracing |
| What is the entry rate into `inventory` grouped by domain? | Timer/metric from module entry observations with `architecture.domain` |
| How many times was `OrderPlaced` published via `MOBILE`? | `ModulithEventMetricsCustomizer` customizing the `OrderPlaced` counter |
| Did the `notifications` listener finish or fail? | Event Publication Registry, listener metrics/logs, and traces |

A single `OrderPlaced` publication can trigger multiple listeners; do not treat the count of module entry invocations as the number of published events. Conversely, the `module.events.published` counter does not tell you individual listener latency or processing outcomes.

If listeners run **asynchronously**, trace context may need to be propagated across executors or brokers. Propagating the right `traceId` links the journey, while `module.identifier`/`architecture.domain` on the listener must be evaluated for **the target module**. A span with a split trace due to missing context propagation does not necessarily mean its module tag is wrong.

## 13. Common Mistakes and Fixes

| Symptom / mistake | Cause or risk | Resolution |
| --- | --- | --- |
| `module.identifier` missing after customization | Convention returns only new tags | Chain new tags onto default `getLowCardinalityKeyValues` |
| `architecture.domain` has thousands of values | Deriving domain from request/tenant ID or free-form input | Use a bounded enum/bucket/mapping; put IDs in logs/traces |
| Changing `getName()` leaves legacy dashboards blank | Observation/meter name changed | Keep default name or update queries in a controlled rollout |
| `module.invocations` metric missing | No traffic yet, meter handler/registry disabled, or instrumentation not applied | Check startup, beans, call path, and metrics endpoint |
| Traces exist without the new label | Span is not a module entry span, different convention active, or exporter/processor drops tag | Check exact span, handler, and pipeline |
| Label shows `orders` on caller and listener keeps `orders` | Label attached by producer was copied to consumer | Resolve module at listener entry point from `ModulithContext` |
| Missing span for an `internal` method | Module instrumentation does not cover all methods | Check API surface and interception mechanism; don't force assumptions from traces |
| Low-value-count tag still causes high series count | Combines with many other dimensions, instances, and histograms | Measure active series, query latency, memory, and scrape size |
| `architecture.domain` missing on `OrderPlaced` counter | Custom observation convention does not apply to custom event counters | Use the event metrics customizer for that counter |
| Graph and traces show different module names | Different builds, module detection, or custom mapping | Cross-check module IDs in `ApplicationModules`/Actuator and live app |

Remember that passing `modules.verify()` does not mean metrics are right, and a clean dashboard does not prove module boundaries are valid. **Verification checks static architecture; observability describes instrumented runtime activity.**

## 14. Practice Exercise: Designing and Verifying Low-Cardinality Keys

**Context:** the project has `orders`, `inventory`, and `notifications`. The team wants to report module invocation counts and latencies by business domain without losing default module tags.

| Step | Action | Completion criterion |
| --- | --- | --- |
| 1 | List module IDs via `ApplicationModules` or Actuator on the same build | `orders`, `inventory`, `notifications` match design |
| 2 | Define a bounded domain mapping | `orders -> commerce`, `inventory -> fulfillment`, `notifications -> engagement` |
| 3 | Add `spring-modulith-observability-api` for compile and matching Insight/Observability runtime | Context and convention are on the classpath |
| 4 | Implement `ModulithObservationConvention`, preserving default low keys | `architecture.domain` appears alongside module ID/name/invocation type |
| 5 | Register one convention bean | Application starts and instrumentation applies the right convention |
| 6 | Trigger calls through each module's API | Supported module entry observations are produced |
| 7 | Inspect `/actuator/metrics` and traces | Confirm live tags and values |
| 8 | Check active series/heap/scrape size | Stays within the team's metrics budget |
| 9 | Trigger an async listener | Target module tagged properly; correlation verified separately |
| 10 | Compare with module graph, run `modules.verify()` | Runtime data reflects architectural module identities |

### 14.1. Questions to Answer Yourself

1. **What is a low-cardinality key value?** A key–value pair with a bounded, controlled number of potential values, suitable for metric tags.
2. **Why not return only `KeyValues.of("architecture.domain", "commerce")`?** Because doing so erases the default keys used to identify modules.
3. **Where should module ID be read from?** From the `ModulithContext`/module model detected by Spring Modulith, not from HTTP paths or transaction IDs.
4. **Does a four-value domain quadruple the number of series?** Not necessarily. When domain is deterministically derived from module ID, label combinations may remain unchanged.
5. **Do metrics tell whether the `OrderPlaced` listener succeeded?** Module invocation timers and publish counters do not confirm that on their own; measure outcomes or check the Event Publication Registry.
6. **Why does a missing span in a trace not prove a module is missing?** Because requests may not have entered the module, instrumentation may not cover the method, or sampling/context propagation may be misconfigured.
7. **When should you use `ModulithEventMetricsCustomizer`?** When adding tags to the publication counter of a specific domain event type, rather than module entry observations in general.

## 15. Principles to Remember

`ModulithObservationConvention` helps customize observation attributes at application module boundaries. When you need to **add low-cardinality key values**, extend the default values from `ModulithContext`, use consistent tag names, and pick a bounded, stable value set. Use `module.identifier`, `module.name`, and `module.invocation-type` to tie observational data back to the Spring Modulith structure; avoid putting transaction IDs or personal data into metric labels.

Estimate cardinality from **actual label combinations**, paying special attention when a new label is functionally dependent on an existing label and therefore does not multiply series linearly. Always verify via Actuator/Prometheus and trace backends, distinguish module invocation observations from event publication counters, and use the module graph plus `modules.verify()` to enforce static architectural rules.

### References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module spans, event metrics, and registering `ModulithObservationConvention`.
- [Spring Modulith — `ModulithObservationConvention` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservationConvention.html): default methods and `ObservationConvention<ModulithContext>` contract.
- [Spring Modulith — `ModulithContext` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithContext.html): module, invocation, and low/high cardinality values.
- [Spring Modulith — `ModulithObservations.LowKeys` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservations.LowKeys.html): default low-value keys.
- [Spring Modulith — `ModulithObservations.HighKeys` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservations.HighKeys.html): `module.method`.
- [Micrometer — Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): conventions, handlers, and using low-cardinality tags for metrics.
- [Prometheus — Data Model](https://prometheus.io/docs/concepts/data_model/): labels and time series.
