# Metric module.events.published

In a Spring Boot application organized with **Spring Modulith**, multiple modules collaborate using application events. For instance, the `order` module publishes an `OrderPlaced` event after placing an order, and the `notification` module uses that event to send notifications. While the system is running, the development team needs to answer a basic question: **how many events has the application published?**

Spring Modulith provides the **`module.events.published`** metric to track how many times domain events recognized by the framework's instrumentation are published. This is a **Micrometer Counter**, enabling you to inspect event counts and publication rates over time. The metric helps combine **module graph, Actuator, metrics, tracing, and context propagation** to verify modular architecture against runtime behavior.

This lesson belongs to the **Event metrics** chapter of the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` module. It focuses on the meaning of `module.events.published`, its associated tags, how to read it via Actuator/Prometheus, how to use it in diagnostics, and important limitations when reasoning about event processing.

After this lesson, you will be able to:

- Recognize `module.events.published` as a counter measuring **event publication** rather than the number of completed listeners.
- Distinguish the aggregated metric from per-module, per-event-type detailed counters.
- Read measurements via Spring Boot Actuator and Prometheus, and calculate publication rates/counts over a time window.
- Use module identifier, display name, and event type to analyze traffic by module.
- Combine event metrics with the Event Publication Registry, logs, and traces when failures or retries occur.
- Add controlled business tags and avoid high metric cardinality.

> **Version scope:** Spring Modulith added counters for application events starting in the **1.4 line**. Examples focus on Spring Modulith 1.4.x and Spring Boot 3.5.x, which are release-line compatible. Some APIs, artifact names, exported tags, or management capabilities change in the 2.x lines; always cross-check documentation and runtime data for your active version.

## 1. Placing the metric in the inter-module event exchange model

Suppose an e-commerce application has these application modules:

```text
com.example.shop
├── order          # Order creation
├── inventory      # Inventory management
├── payment        # Payment
└── notification   # Send notifications
```

A hypothetical business flow:

1. `order` finishes the checkout step and calls `ApplicationEventPublisher.publishEvent(new OrderPlaced(...))`.
2. Spring dispatches the event via the application event mechanism.
3. Spring Modulith instrumentation records matching events and increments the counter.
4. Listeners in `inventory` or `notification` may handle the event synchronously, in a transaction phase, or asynchronously, depending on listener definitions.
5. Some listeners may complete, fail, or be retried.

```mermaid
flowchart LR
    ORDER["Module order"] -->|"publish OrderPlaced"| PUB["Spring application events"]
    PUB --> METRIC["module.events.published +1"]
    PUB --> INV["Module inventory: listener"]
    PUB --> NOTIFY["Module notification: listener"]
    INV --> STATE["Processing state"]
    NOTIFY --> STATE
```

**Key point:** the counter-increment branch represents **an event being published**, whereas listener branches have independent outcomes. One `OrderPlaced` with two listeners **does not automatically make the counter increment by two**. In flows using the Event Publication Registry, the system may write multiple publication records per listener; that record count is likewise not identical to the counter increment count.

The metric only receives data when events **are recognized by Modulith's observability mechanism**. Do not assume every internal Spring event, framework startup event, or external broker message is counted by the same mechanism.

### Why is this metric needed?

Traces answer: “During that recent order, which steps ran and how long did they take?” Meanwhile, the counter answers: “During the observation window, how many such events did the application publish?” Both signals complement each other:

| Need | Suitable signal |
| --- | --- |
| Count domain event publications | `module.events.published` |
| Track event publication rate | Rate of counter change over a time window |
| Identify the publishing module | Module tag on the counter |
| Spot which event is surging | Event type tag or per-type detailed counter |
| Identify which listener failed | Listener metrics/logs/traces and publication state |
| Know which module relationships are allowed | Module graph and architecture verification |

## 2. `module.events.published` is a Counter, not a Gauge or Timer

In Micrometer, a `Counter` represents how many times an action occurred. A counter only increments when an event is recorded. You observe its **cumulative value** or, more usefully, its **rate of increase** over a time window.

Suppose a process has recorded a total of 120 domain event publications since the meter was created. One minute later there are 30 more publications:

```text
Time          Counter value
09:00         120
09:01         150
                 ↑ increased by 30 in 1 minute
```

If this is the same counter series, the average rate is about **0.5 events/second** during that minute. These figures are illustrative examples.

Counters have characteristics you need to understand:

- The cumulative value is **not the all-time system-wide total**; it reflects only what was instrumented, collected, and retained within the corresponding run/series.
- When a process restarts, the counter value in that instance typically resets to its initial value. The time-series backend must handle resets when computing `rate`/`increase`.
- If a module publishes multiple event types, the metric can exist across **multiple tag combinations**. Each series value is the publication count for that label combination.
- Missing data can result from no events occurring yet, the meter not being created yet, disabled instrumentation, missing classpath dependencies, unexposed endpoints, or an inactive collector/scraper; “no series” does not mean “0 events”.
- The counter measures published events; it **does not measure listener processing latency**, does not confirm transaction commit, and does not guarantee successful receipt by target modules.

On dashboards, prefer charts showing rates or counts over a time interval rather than staring at a monotonically increasing cumulative number.

## 3. Two event metric groups provided by Spring Modulith

Spring Modulith describes two metric forms for domain event publications:

| Metric | Type | Meaning |
| --- | --- | --- |
| `module.events.published` | Counter | General metric recording event publications, distinguishable by tags |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Counter | Dedicated counter for a specific event type published by the corresponding module |

In the second form, `$moduleIdentifier` and `$simpleEventTypeName` are **placeholders representing name components**, not literal syntax to type verbatim. For instance, with module `order` and event class `OrderPlaced`, the expected name matching the pattern would be `module.events.published.order.OrderPlaced`.

Do not derive Prometheus naming rules solely from this example. Spring Boot/Micrometer may normalize names and tags when exporting to monitoring systems; check the raw meter in Actuator first, then inspect the actual series name in the Prometheus endpoint.

### Aggregated metric: default keys

According to Spring Modulith documentation, the aggregated counter uses **low-cardinality keys**:

| Micrometer Key | Purpose | Illustrative value |
| --- | --- | --- |
| `module.event.type` | Type of domain event published | `OrderPlaced` or the type name supplied by instrumentation |
| `module.identifier` | Technical module identifier | `order` |
| `module.name` | Human-friendly module display name | `Order Management` |

Values in the table are illustrative only. Actual tag values for event type or module name depend on module structure, naming conventions, and framework version. In Prometheus, dots in keys may be converted to underscores, such as `module_identifier`.

Notably, an “aggregated” counter can still be **split across tags**. To get publications across *all modules*, sum the relevant series with proper filtering. Querying only one label combination yields only that combination's count.

### Per-event-type counter

A dedicated counter per event can fit dashboards focused on critical events like `OrderPlaced` or `PaymentCaptured`. Per the docs, it carries the basic module tags:

- `module.identifier` — technical identifier.
- `module.name` — module name.

The dedicated counter can also be extended with bounded business attributes via `ModulithEventMetricsCustomizer`. However, if you only need total event counts, use the aggregated counter and its built-in tags to avoid maintaining dashboards whose meter names tightly depend on class names.

## 4. Enabling meters via Spring Modulith Insight and Spring Boot Actuator

In a Maven project with compatible Spring Boot and Spring Modulith BOMs, you can add:

```xml
<dependencies>
    <!-- Includes Modulith Actuator and observability support. -->
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-insight</artifactId>
        <scope>runtime</scope>
    </dependency>

    <!-- Enables exporting metrics via /actuator/prometheus if needed. -->
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

In Spring Modulith lines where the Insight starter is structured accordingly, it brings in Actuator and observability support. Spring Boot Micrometer automatically configures an appropriate meter registry when the dependency is present. If an application uses only module observability without the umbrella starter, declare the narrower artifacts and Actuator according to your version's documentation.

With Gradle Groovy DSL, the idea is the same:

```groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

These dependency snippets assume **repositories, plugins, and BOM/version management are already configured**. You do not need Micrometer Tracing or an OTLP exporter just to read event counters; tracing is a separate telemetry pipeline that can be enabled later.

In **local** or internal staging environments, minimal configuration to explore meters:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,prometheus,modulith"
```

These endpoints must be secured appropriately for each environment. **Do not publicly expose `metrics`, `modulith`, and `prometheus` in production** merely for convenience. Restrict network access or permissions and expose only endpoints required by operations.

### Sample business event

Suppose inside the `order` module package we have:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {
}
```

A business component publishing the event:

```java
package com.example.shop.order;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
class OrderApplicationService {

    private final ApplicationEventPublisher events;

    OrderApplicationService(ApplicationEventPublisher events) {
        this.events = events;
    }

    void publishOrderPlaced(java.util.UUID orderId) {
        events.publishEvent(new OrderPlaced(orderId));
    }
}
```

This code **illustrates the publish operation**. In a real application, you typically publish only after business state is valid and transaction boundaries are considered. Having code that calls `publishEvent()` **does not guarantee** Modulith's counter increments: proper runtime instrumentation and recognized module/event setup are required.

Try sending a business request that triggers `publishOrderPlaced(...)`, then query the meter. If no data appears, check dependencies and instrumentation before creating a custom replacement counter, to avoid double counting.

## 5. Reading metrics via Spring Boot Actuator

Actuator provides an API to inspect meter names and measurements within a running process. Once the app is running on `localhost:8080` and test events have been published:

```bash
curl -s http://localhost:8080/actuator/metrics
curl -s http://localhost:8080/actuator/metrics/module.events.published
```

An **illustrative** response for the meter might look like:

```json
{
  "name": "module.events.published",
  "measurements": [
    { "statistic": "COUNT", "value": 12.0 }
  ],
  "availableTags": [
    { "tag": "module.identifier", "values": ["order"] },
    { "tag": "module.event.type", "values": ["order.OrderPlaced"] }
  ]
}
```

Do not treat the numbers and tag strings in this JSON as exact default output across all versions. Actuator may also return `description`, `baseUnit`, and additional tags. What matters is checking the **meter name**, the `COUNT` measurement, and the tag list actually present in the process.

### Filtering by module

Once you verify the meter has the `module.identifier` tag, you can filter using the `tag` query parameter:

```bash
curl -s 'http://localhost:8080/actuator/metrics/module.events.published?tag=module.identifier:order'
```

`order` is the illustrative identifier, not the display name “Order Management”. When adding an event type filter, use the **exact value** from `availableTags`; do not guess the event type solely from the Java class name.

Note: Actuator here reads the **current registry value in that single process**. With multiple Spring Boot instances, a request to `instance-A` tells you nothing about `instance-B`'s counter. To aggregate system-wide across instances, you need a metrics backend scraping all instances with appropriate grouping/aggregation rules.

## 6. Viewing counters in Prometheus and Grafana

When `micrometer-registry-prometheus` is present and the endpoint is exposed, call:

```bash
curl -s http://localhost:8080/actuator/prometheus
```

A Prometheus name commonly corresponding to `module.events.published` follows a naming convention like:

```text
module_events_published_total
```

This is an **illustrative name** for a formatted Prometheus counter; the exact name may depend on Micrometer/registry versions and normalization rules. Search for the actual series in `/actuator/prometheus` output before writing queries or alerts.

Assuming the actual series is named `module_events_published_total`, you can use PromQL:

```promql
# Average publication rate, in events/second, over a 5-minute window.
sum(rate(module_events_published_total[5m]))
```

```promql
# Estimated number of publications in the last 30 minutes.
sum(increase(module_events_published_total[30m]))
```

If you need to split by module and the label exported by Prometheus is `module_identifier`:

```promql
sum by (module_identifier) (
  rate(module_events_published_total[5m])
)
```

These formulas assume the backend collects all instances and uses the right labels. Metric/tag names must be confirmed against actual runtime output; PromQL does not automatically translate dotted Micrometer names. `rate` and `increase` are used for counters to handle increments and resets, which is safer than subtracting two raw counter values when processes can restart.

### Example of reading real-world numbers

Suppose a dashboard for the `order` module shows:

| Time window | `OrderPlaced` events | HTTP order requests | Note |
| --- | ---: | ---: | --- |
| 10:00–10:05 | 210 | 250 | Some requests may not create orders or may publish other event types |
| 10:05–10:10 | 205 | 245 | Traffic is relatively steady |
| 10:10–10:15 | 35 | 240 | Publication rate dropped sharply; investigate cause |

**All numbers are simulated.** Seeing 240 HTTP requests but only 35 events is not enough to conclude the system is broken: multiple endpoints might be counted together, business logic might not publish events for certain requests, one instance's metrics might be missing, filters might differ, or behavior may have changed. Cross-check APIs, code, logs, and traces.

A more meaningful alert than “counter must always increase” is: **order traffic remains steady, while the `OrderPlaced` publication rate drops abnormally compared to matching requests over a sufficiently long window**. Thresholds should be calibrated against real load, operating hours, and legitimate quiet periods at night.

## 7. Do not confuse publication with delivery or successful processing

This is the most important limitation of `module.events.published`.

A domain event can be published once while attracting interest from multiple listeners:

```mermaid
sequenceDiagram
    participant Order as order
    participant Metric as Published counter
    participant Registry as Event Publication Registry
    participant Inventory as inventory listener
    participant Notify as notification listener

    Order->>Metric: publish OrderPlaced: +1
    Order->>Registry: persist publication if registry and matching listeners exist
    Registry-->>Inventory: handle event
    Registry-->>Notify: handle event
    Inventory-->>Registry: completed
    Notify--xRegistry: may fail and require retry
```

This diagram illustrates **semantic differences**; persistence/dispatch ordering and registry interactions depend on transaction configuration and version. In actual runtime, `ApplicationEventPublisher` dispatches the event, instrumentation updates the counter, and the Event Publication Registry (if enabled) manages records for eligible listeners.

| What you want to know | Does `module.events.published` answer directly? | What else to inspect |
| --- | --- | --- |
| How many domain events were recorded on publish? | Yes, within instrumentation/series scope | Actuator/Prometheus |
| How many listeners are registered for the event? | No | Application module structure, listener list |
| Did the listener execute successfully? | No | Event Publication Registry, logs, handler metrics |
| Was the event reprocessed due to a retry? | Cannot be determined from this counter | Retry metrics and publication state |
| Did the business transaction commit? | No | Transaction outcome, persistence, business data |
| How long did event processing take? | No | Timers or listener traces/spans |
| Which module published the event? | Possibly via module tags | `module.identifier` / `module.name` |

For `@ApplicationModuleListener` listeners, Spring Modulith supports a transaction-aware model that often executes asynchronously. The Event Publication Registry can persist a publication per transactional listener and later record completion. The publication counter at emit time is **not** a durability metric or a registry backlog queue depth.

Therefore, if the counter keeps increasing while notification emails are not sent, the root cause may lie in the listener, transaction, SMTP integration, retry handling, or Event Publication Registry. Looking at the publish counter alone is insufficient for diagnosis.

### A republished event can be counted again

If code explicitly calls `publishEvent()` again for the same business entity, instrumentation may count another publication. That does not mean a new business entity was created. The counter does not guarantee exactly-once semantics or idempotency.

When checking for duplicates, rely on **event ID, business key, processing state**, and idempotent listener design. However, individual IDs must not become metric tags because cardinality will grow linearly with event count.

## 8. Adding tags to event-type metrics with `ModulithEventMetricsCustomizer`

Spring Modulith allows customizing the counter per domain event type. The `ModulithEventMetricsCustomizer` mechanism has been available since the 1.4 line. For example, if `OrderPlaced` has an order channel with a fixed set of values:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderPlaced(UUID orderId, Channel channel) {
    public enum Channel {
        WEB, MOBILE, POS
    }
}
```

You can attach an `order.channel` tag to the dedicated `OrderPlaced` counter:

```java
package com.example.shop;

import java.util.Locale;

import com.example.shop.order.OrderPlaced;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;

@Configuration(proxyBeanMethods = false)
class EventMetricsConfiguration {

    @Bean
    ModulithEventMetricsCustomizer eventMetricsCustomizer() {
        return metrics -> metrics.customize(
            OrderPlaced.class,
            (event, builder) -> builder.tag(
                "order.channel",
                event.channel().name().toLowerCase(Locale.ROOT)
            )
        );
    }
}
```

In this example, `order.channel` takes only one of three values: `web`, `mobile`, or `pos`. Domain classes must be on the compile classpath; with dependency setups using `runtime` scope for the starter, you may need to add the compatible observability API artifact in compile scope if the config class does not compile. Check the packaging of your specific Spring Modulith version.

**Do not add `orderId`, `customerId`, email, message UUID, or arbitrary URL strings into tags.** Every distinct value increases the number of time series, causing memory/storage overhead and risking data leaks. If you need per-order analysis, use controlled logs or trace metadata rather than counter tags.

Customization should only be applied when additional attributes truly support operational decisions; creating too many separate series can make metrics hard to aggregate.

## 9. Combining with module graph and tracing

The `module.events.published` metric only tells you **which module published events** within the data captured by instrumentation. It does not fully describe **which modules received them** or **which dependencies are permitted**.

For instance, a module graph contains `order`, `inventory`, and `notification`. Metric metadata can show `order` publishing many `OrderPlaced` events. Yet to understand the architectural flow, you need to:

1. Inspect the module graph, application module list, and event listener relationships to see where listeners live.
2. Run boundary verification with Spring Modulith (such as `ApplicationModules.verify()`) to detect invalid dependencies.
3. Cross-check the Event Publication Registry / processing state to see whether publications completed.
4. Follow instrumented traces to locate bottlenecks or errors.
5. Correlate logs by order ID / event ID if listeners run in separate traces.

A trace can include spans for `order` followed by `inventory` if context propagation is preserved. With asynchronous execution, listeners may run on different threads; tracing context may not continue as expected without propagation support. The publication counter can still increment even if listener spans appear in a new trace or are not exported at all. This is why **event counters and traces should be read together**.

## 10. Common issues when counters are missing

| Symptom | Possibility | How to check |
| --- | --- | --- |
| `/actuator/metrics/module.events.published` returns 404 | Meter not yet created, instrumentation disabled, or event not recognized | Check dependencies, trigger a test event, verify profile |
| `/actuator/metrics` has no Modulith meters | Missing Insight/observability, inactive registry, or no events yet | Check classpath and actual event publication flow |
| `/actuator/prometheus` returns 404 | Missing Prometheus registry or unexposed endpoint | Check `micrometer-registry-prometheus` and Actuator exposure |
| Metric exists but never moves | No matching events published or inspecting wrong instance/tag | Send test request, compare `module.identifier` and instance |
| Expected event type missing | Tag value differs from assumption or event bypassed instrumentation | Read `availableTags` instead of guessing from class name |
| PromQL returns no data | Different normalized metric/tag name, Prometheus not scraping, wrong label | Inspect raw `/actuator/prometheus` and Prometheus targets |
| Counter drops after deploy | Instance restarted, counter reset, or series changed | Use `rate`/`increase` and check restarts |
| Counter increases while listener fails | Publication and processing are two separate stages | Inspect publication state, retries, logs, and listener traces |
| Counts differ across instances | Each instance maintains its own registry | Scrape all instances and aggregate properly |
| Dashboard series count spikes | Custom tags have excessively high cardinality | Audit tag keys/values and remove dynamic labels |

### Short diagnostic flow

```mermaid
flowchart TD
    A["Cannot find module.events.published"] --> B{"Has a domain event been published?"}
    B -->|No| C["Trigger a test business flow"]
    B -->|Yes| D{"Is the meter in Actuator?"}
    D -->|No| E["Check starter, observability, modules, and version"]
    D -->|Yes| F{"Is it in /actuator/prometheus?"}
    F -->|No| G["Check Prometheus registry and exposure"]
    F -->|Yes| H{"Does Prometheus/Grafana have series?"}
    H -->|No| I["Check scrape, targets, metric/tag names"]
    H -->|Yes| J["Read rate/increase and correlate with business data"]
```

This sequence separates three classes of failure: **not recorded inside the application**, **not exported**, and **querying the wrong series**. Each requires a different fix.

## 11. Verification lab

Use a Spring Boot application with Spring Modulith and at least two application modules: `order` publishing `OrderPlaced` and `notification` listening. If `inventory` is available, add a second listener to observe the relationship between one event and multiple handlers.

**Step 1 — Start metrics infrastructure.** Add compatible Modulith Insight and Prometheus registry dependencies; enable `metrics` and `prometheus` in Actuator locally. Verify endpoints respond before publishing events.

**Step 2 — Publish events intentionally.** Execute the flow to create three test orders so business logic invokes `publishEvent()` three times. Note timestamps and publishing module. If any request could fail before publishing, confirm the actual publish count.

**Step 3 — Query the counter.** Call `/actuator/metrics/module.events.published`, inspect `COUNT` and `availableTags`. Filter by `module.identifier:order` and record the value. If missing, follow the diagnostic flow in section 10.

**Step 4 — Compare with Prometheus.** Look up the normalized metric name in `/actuator/prometheus`. Plot the rate using `rate(...)`; test `increase(...)` over a window containing at least several scrape samples. Note the difference between raw counter values and rate.

**Step 5 — Test multiple listeners.** Register two listeners for the same `OrderPlaced` and publish one event. Explain why you cannot use the publisher's counter value to conclude both listeners completed.

**Step 6 — Test failure and retry.** Make one listener fail in a controlled way. Inspect logs and Event Publication Registry state if your project configures a registry; compare against the publish counter.

**Step 7 — Customize bounded tags.** Add a `Channel` field with three fixed values and configure a customizer. Inspect the resulting time series; explain why `orderId` is not used as a tag.

**Step 8 — Cross-check architecture.** Generate a module graph or use Actuator `modulith` to inspect module relationships. Compare publishing module metadata in metrics against actual listeners and traces if tracing instrumentation is present.

**Expected outcome:** able to read `module.events.published` and publication rates by module/event type; recognize counter limitations; verify the Actuator/Prometheus pipeline; and combine metrics with the registry, traces, logs, and module graph to investigate cross-module behavior.

## 12. Operational takeaways

`module.events.published` is a useful signal for monitoring **activity levels of event-driven modules**, though its meaning is tied to **publication**. When asynchronous reliability matters, define additional signals for listener success/failure, pending publications, processing duration, and end-to-end latency according to system requirements.

For dashboards and alerts, prioritize:

- Publication rate by event type and technical module.
- Comparing event publication rate against related business traffic.
- Context-aware spike/drop detection, avoiding rules like “counter not increasing is always an error”.
- Tracking handler errors, retries, and backlogs with dedicated signals.
- Keeping tag cardinality low and restricting management endpoint access in production.

## References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Observability Metrics section describing `module.events.published`, per-event counters, and low-cardinality keys.
- [Spring Modulith 1.4 release notes](https://spring.io/blog/2025/05/28/spring-modulith-1-4-1-3-6-and-1-2-13-released/): introduces counters for application events and the `ModulithEventMetricsCustomizer` API.
- [Spring Modulith 1.4 — Application Events](https://docs.spring.io/spring-modulith/reference/1.4/events.html): Event Publication Registry and the difference between event publication and listener completion.
- [Spring Boot 3.5 — Metrics](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html): Micrometer, the `metrics` endpoint, and Prometheus registry.
- [Micrometer Concepts — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): Counters and why rates over time should be inspected.
- [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate()` and `increase()` when working with counters.

**Version note:** names and tags on the Prometheus endpoint may differ from raw Micrometer names; verify directly at runtime. Reference docs for newer lines may also describe features absent in older lines, so always match documentation to your project's BOM.
