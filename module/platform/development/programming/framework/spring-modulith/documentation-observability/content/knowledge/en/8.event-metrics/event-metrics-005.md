# Counting events by simple event type name in Spring Modulith

## 1. Why count individual domain event types?

In a **Spring Boot** application organized with **Spring Modulith**, application modules commonly communicate via domain events. For instance, the `ordering` module publishes `OrderPlaced` when an order is confirmed; the `notification` module receives this event to send an alert; the `inventory` module may react to update stock reservation state.

While the system is running, the development team wants to know:

- How many `OrderPlaced` publications occurred over a time window?
- After deploying a new version, did `OrderCancelled` counts spike abnormally?
- Which part of the application is generating events, and which event types dominate traffic?
- Can dashboards be built per event type without manually writing counters inside every service?

**Spring Modulith observability** provides **Micrometer Counters** for this purpose. Alongside the aggregated counter, the framework also identifies dedicated counters by **module identifier** and **simple event type name**.

The dedicated meter name follows the pattern:

```text
module.events.published.$moduleIdentifier.$simpleEventTypeName
```

For example, if the module is identified as `ordering` and the event is `OrderPlaced`, the expected meter name is:

```text
module.events.published.ordering.OrderPlaced
```

This is the **logical meter name in Micrometer**, not necessarily the time-series name displayed by Prometheus or another backend. To count accurately, you need to understand where the two parts of the name come from, when the counter increments, and the limits of what this measurement can prove.

> **Lesson scope:** counting **domain event publications recorded by Spring Modulith observability by event type**, without equating publish counts to successful listener executions, business records, or stored traces.

## 2. Distinguishing the aggregated counter from per-event counters

Per Spring Modulith documentation, there are two metric forms:

| Micrometer meter name | Meaning | Documented default labels |
| --- | --- | --- |
| `module.events.published` | Aggregated counter of domain event publications; can be sliced by labels | `module.event.type`, `module.identifier`, `module.name` |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Counter for **a specific event type within a module**; can be enriched with business labels | `module.identifier`, `module.name` |

Both meters reflect publishing activity, yet offer **two ways to identify the measurement**: one uses a stable name plus an event-type label; the other embeds the event type directly into the **meter name**.

Suppose the application produces the following emissions:

| Module | Event type | Observed publications |
| --- | --- | ---: |
| `ordering` | `OrderPlaced` | 3 |
| `ordering` | `OrderCancelled` | 2 |
| `payment` | `PaymentAuthorized` | 4 |

Without extra filters or special circumstances, the expected interpretation is:

```text
module.events.published.ordering.OrderPlaced       count = 3
module.events.published.ordering.OrderCancelled    count = 2
module.events.published.payment.PaymentAuthorized  count = 4
```

At the same time, the total observed publications across these groups is `3 + 2 + 4 = 9`. Do not treat the sum of **both the aggregated counter and the dedicated counters** as 18: they are two metric forms for the same activity, so summing both causes **double counting**.

The numbers in this table only illustrate **a single data slice and a consistent measurement scope**. In multi-instance systems, counters exist per instance/registry; aggregate data properly in your backend before speaking of system-wide totals.

## 3. What is the simple event type name?

### 3.1. Simple name differs from fully qualified class name

In Java, each class or record can be referenced by its **fully qualified class name** (full name including package) and its **simple name** (type name without package).

Example:

```java
package com.example.shop.ordering;

public record OrderPlaced(String orderId, String channel) {
}
```

Java reflection conceptually yields:

```java
System.out.println(OrderPlaced.class.getName());
// com.example.shop.ordering.OrderPlaced

System.out.println(OrderPlaced.class.getSimpleName());
// OrderPlaced
```

Expressed using Spring Modulith's metric naming template:

```text
moduleIdentifier    = ordering
simpleEventTypeName = OrderPlaced

meter name = module.events.published.ordering.OrderPlaced
```

Thus, the `OrderPlaced` segment is **not** `com.example.shop.ordering.OrderPlaced`. If you guess the meter name by appending the package into the suffix, your query may miss.

### 3.2. Module identifier is not the full package name

`moduleIdentifier` is the application module identifier that **Spring Modulith's model recognizes in the event's context**. For a default module structure under package `com.example.shop.ordering`, the identifier is typically `ordering`. However, the module name can differ from manual inference when a project customizes module detection or uses nested modules.

Do not mechanically derive meter names from the last package segment. Verify the **actual module identifier** from `ApplicationModules` or `/actuator/modulith` and the list of registered meters.

### 3.3. Cases requiring careful inspection

| Situation | Impact on counting |
| --- | --- |
| Renaming class `OrderPlaced` to `PurchaseCreated` | The simple event type name suffix changes; dashboards using the old name must be updated |
| Moving an event to another module or changing its identifier | The `$moduleIdentifier` segment may change, producing a different logical meter name |
| Two events in the same module share a simple name in different packages | Expected meter names risk colliding; check how the registry/tags distinguish them to avoid merging |
| Two different modules have events with the same simple name | The module identifier segment keeps logical names distinct when identifiers differ |
| Event is a nested class or generated by a proxy | Simple name may not match how developers refer to it; inspect the actual type and registered meter |
| Event does not belong to an application module recognized by the framework | Do not assume which counter pattern will appear; verify at runtime on the exact version |

Specifically, **a simple name is not JVM-wide unique**. When designing module events, use clear event names, avoid confusing duplicates within the same module, and assess impact before renaming classes.

## 4. Application example: publishing `OrderPlaced` and `OrderCancelled`

Suppose the application contains:

```text
com.example.shop
├── ShopApplication.java
└── ordering
    ├── OrderPlaced.java
    ├── OrderCancelled.java
    └── OrderApplicationService.java
```

For simplicity, each event is a Java record (Java 17 or newer):

```java
// OrderPlaced.java
package com.example.shop.ordering;

public record OrderPlaced(String orderId, String channel) {
}
```

```java
// OrderCancelled.java
package com.example.shop.ordering;

public record OrderCancelled(String orderId, String reason) {
}
```

Service publishing events via Spring's `ApplicationEventPublisher`:

```java
package com.example.shop.ordering;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderApplicationService {

    private final ApplicationEventPublisher events;

    public OrderApplicationService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void place(String orderId, String channel) {
        // In a real system, publish only after business conditions are satisfied.
        events.publishEvent(new OrderPlaced(orderId, channel));
    }

    public void cancel(String orderId, String reason) {
        events.publishEvent(new OrderCancelled(orderId, reason));
    }
}
```

Suppose the application configures Spring Modulith observability and these events are recognized by the framework for publication measurement. Calling `place(...)` three times and `cancel(...)` twice should yield expected increments on:

```text
module.events.published.ordering.OrderPlaced       +3
module.events.published.ordering.OrderCancelled    +2
```

This is the count of **recorded publications**, not “three orders persisted successfully”. If the same `orderId` is published multiple times by business code or retries, the counter still represents **publication counts** and does not deduplicate by `orderId`.

Spring Modulith uses event publication infrastructure in some configurations to track listener processing state. Regardless of how the application publishes events, **event metrics and the Event Publication Registry provide two different kinds of information**; do not infer listener status from publish counters.

## 5. How to enable and read metrics?

### 5.1. Dependencies

For a Spring Boot project already managing compatible Spring Modulith versions, you can add the **Insight starter** to enable observability and Actuator:

```kotlin
// build.gradle.kts, illustrating the dependency section
dependencies {
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight")
}
```

If you only need module observability, you can use `spring-modulith-observability-core` instead of the umbrella starter; Spring Boot Actuator is still needed if you want to read `/actuator/metrics`. These examples omit explicit versions, assuming the project already uses a BOM/dependency management compatible with the running Spring Boot version.

**Adding the starter does not automatically give you dashboards**. In a learning environment, you can inspect metrics via Actuator once endpoints are exposed; collecting them in Prometheus/Grafana also requires a registry, scrape config, and visualization stack.

### 5.2. Exposing the `metrics` endpoint

Example `application.yml`:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health, metrics, modulith
```

Default paths:

```bash
curl -sS http://localhost:8080/actuator/metrics
curl -sS http://localhost:8080/actuator/modulith
```

`/actuator/modulith` helps verify module identifiers, whereas `/actuator/metrics` shows which meters are actually registered. Applications may customize management port, base path, or authentication, so adjust example URLs to your environment.

### 5.3. Querying the counter by simple event type name

After publishing events from a test scenario, you can call:

```bash
# List currently available meter names
curl -sS http://localhost:8080/actuator/metrics

# Query the aggregated meter
curl -sS http://localhost:8080/actuator/metrics/module.events.published

# Query the dedicated meter for OrderPlaced in ordering
curl -sS \
  http://localhost:8080/actuator/metrics/module.events.published.ordering.OrderPlaced
```

An **illustrative** result might look like:

```json
{
  "name": "module.events.published.ordering.OrderPlaced",
  "description": null,
  "baseUnit": null,
  "measurements": [
    {
      "statistic": "COUNT",
      "value": 3.0
    }
  ],
  "availableTags": [
    {
      "tag": "module.identifier",
      "values": ["ordering"]
    },
    {
      "tag": "module.name",
      "values": ["Ordering"]
    }
  ]
}
```

This is a reference response shape from the **Spring Boot Actuator metrics endpoint**, not live output captured from a specific app. Actual values depend on whether the meter has been created, publish timing, registry, tags, and instance accumulation.

If a meter name does not yet appear in `/actuator/metrics`, **do not assume the count is 0**: either no instrumented event has occurred yet, the observability dependency is missing, or the module/event name differs from your guess. Check the returned names before querying with a guessed string.

### 5.4. Querying by labels

If a meter has multiple tag values, Actuator supports filtering by value via the `tag` parameter. Example:

```bash
curl -G \
  --data-urlencode "tag=module.identifier:ordering" \
  http://localhost:8080/actuator/metrics/module.events.published
```

The aggregated counter carries the `module.event.type` tag, though the exact representation of the **tag value** should be checked in `availableTags` from the running registry. Do not assume this value always matches the Java simple name or fully qualified name in every version.

When using the Prometheus registry, series names are transformed according to Micrometer/Prometheus naming conventions (such as replacing dots and adding an appropriate counter suffix). **`module.events.published.ordering.OrderPlaced` is the Micrometer name**, so always verify the actual series name in `/actuator/prometheus` before writing PromQL.

## 6. Computing publications over a time window

### 6.1. Counters store cumulative values

A Micrometer `Counter` is a monotonically increasing measurement. Reading `COUNT=125` in Actuator generally means “the counter currently holds 125 within this meter/instance scope”, not “125 events in the last minute”.

Example of a continuously running instance:

| Timestamp | `OrderPlaced` meter value | Interpretation |
| --- | ---: | --- |
| 10:00 | 120 | Cumulative value up to 10:00 |
| 10:05 | 135 | Cumulative value up to 10:05 |
| Delta | 15 | 15 additional publications recorded during those 5 minutes |

This illustrative case uses the formula:

\[
\Delta C = C_{\text{end}}-C_{\text{start}}
\]

However, a simple subtraction formula is **unsafe when processes restart**, when the exporter drops samples, or when multiple replicas exist. In those cases, counter values can reset or each replica maintains independent state. Time-series backends like Prometheus provide functions that handle counter resets and aggregate across instances.

### 6.2. Prometheus: using `rate` or `increase`

Once you verify the actual Prometheus metric name, you can use queries shaped like:

```promql
# Conceptual form; replace METRIC_NAME with an actual counter series:
sum(rate(METRIC_NAME[5m]))

# Estimated increase over 1 hour:
sum(increase(METRIC_NAME[1h]))
```

For example, `rate` gives **events per second** over a 5-minute window; multiply by 60 if a dashboard displays per-minute rates. `increase` estimates the increase over the window, handling counter resets and Prometheus extrapolation.

When choosing metrics for a dashboard:

- Use the **aggregated meter** to see overall event publications; apply event-type/module labels if supported by the backend.
- Use the **dedicated meter by simple event type name** when targeting specific events like `OrderPlaced` or `OrderCancelled`.
- Avoid **summing the aggregated meter with dedicated meters** for the same event stream.
- With multiple replicas, aggregate series using appropriate instance/pod labels; never interpret a reading from one Actuator endpoint as a cluster-wide total.

### 6.3. Class names and metric names are not business contracts

Suppose `OrderPlaced` is refactored to `PurchaseCreated` while semantics stay identical. If a dashboard queries `module.events.published.ordering.OrderPlaced`, the new graph may drop to 0 because the metric name changed, even though the business flow keeps working.

Therefore, whenever changing class/module identifiers or how events are published:

1. Review impact on meter names and alerts.
2. Document old-to-new mappings in dashboard migrations.
3. Monitor both side by side during transition if the backend holds data from multiple versions.
4. Compare metrics within the **same application version** before concluding event volume dropped.

During a rolling deployment, some replicas may emit the old meter name while others emit the new one. Summing a single name alone will miss part of the traffic during that transition window.

## 7. Adding tags to per-event-type counters

Sometimes knowing how many times `OrderPlaced` was published is not enough. You also want to split by a **channel with a small value set**, such as `channel=web` or `channel=mobile`.

Spring Modulith provides `ModulithEventMetricsCustomizer` to customize **counters for specific events**. The API takes the event class and a function using the event instance to enrich `Counter.Builder`.

Because the configuration below **references Spring Modulith classes in source code**, the project needs `spring-modulith-observability-api` on the **compile classpath** alongside the runtime starter. Gradle example:

```kotlin
dependencies {
    implementation("org.springframework.modulith:spring-modulith-observability-api")
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight")
}
```

Java example for the `OrderPlaced` event declared in section 4:

```java
package com.example.shop.ordering;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;

@Configuration
public class EventMetricsConfiguration {

    @Bean
    ModulithEventMetricsCustomizer modulithEventMetricsCustomizer() {
        return metrics -> metrics.customize(
                OrderPlaced.class,
                (event, counter) -> counter.tag("channel", event.channel())
        );
    }
}
```

For `OrderPlaced(orderId, "web")`, the counter can carry an additional `channel=web` tag. Viewing `COUNT` for `channel=mobile` lets you isolate publications originating from mobile within that same event type.

**Cardinality warning:** only use tags with a **small, controlled set of values**. Never put `orderId`, `userId`, email, dynamic URLs, or timestamps into tags. Each tag combination potentially creates a new meter/time series, quickly inflating memory, storage size, and operational cost.

If `event.channel()` can be null or arbitrary client input, **normalize/validate the input before using it as a tag**. For instance, fold unrecognized values into `other` to prevent high cardinality.

## 8. Distinguishing publish counts, listener execution, and tracing

One `OrderPlaced` may be **published once** yet received by multiple listeners, or a listener may be retried after failure. This yields three distinct questions:

| Question | Appropriate data | What cannot be directly concluded |
| --- | --- | --- |
| “How many `OrderPlaced` publications occurred?” | Counter `module.events.published.ordering.OrderPlaced` | Unique orders or successful listeners |
| “Did the listener finish its work?” | Event Publication Registry and publication/handler state, logs, business tests | Cannot be derived accurately from the publish counter |
| “Where did this request publish the event and which steps did listeners run?” | Traces/spans if instrumented with proper context propagation | Missing spans do not prove the listener never ran |
| “Are event-handling errors increasing over time?” | System-specific error metrics, logs, and publication status | Rising publish counter does not prove listener errors |

Illustrative diagram:

```mermaid
flowchart TD
    A["ordering places order"] --> B["publish OrderPlaced"]
    B --> C["Module event publication counter<br/>OrderPlaced +1"]
    B --> D["Listener notification"]
    B --> E["Listener accounting"]
    D --> F{"Processing done?"}
    E --> G{"Processing done?"}
    F -->|"Yes"| H["Listener completed"]
    F -->|"Error"| I["Check publication/retry state"]
    G -->|"Yes"| J["Listener completed"]
    G -->|"Error"| K["Check errors/resubmission capability"]
```

The `OrderPlaced` counter reflects publication and is not multiplied by the number of listeners. Two listeners receiving one event **do not automatically create two event publications at the initial publish API level**. If a listener itself publishes a new event, that new publication is counted under its own event type.

### 8.1. Relationship with the module graph

`GET /actuator/modulith` can indicate that `notification` depends on `ordering` via `EVENT_LISTENER`. That is a **structural** relationship: which module defines the event and which module listens.

The `module.events.published.ordering.OrderPlaced` meter shows recorded **publish activity by type**. The two signals complement each other without substituting for one another: having a listener dependency does not prove publications happened; having a publication counter does not prove all listeners succeeded.

### 8.2. Relationship with spans/traces and context propagation

With Micrometer Tracing and an exporter/backend, a request may produce spans like:

```text
HTTP POST /orders
  ordering.placeOrder
    publish OrderPlaced              (if instrumented)
  notification.onOrderPlaced         (if listener is traced)
```

If listeners run asynchronously, ensure tracing context propagates across `@Async`, executors, or brokers if you want connected spans. A counter increment alone tells you nothing about `traceId`, parent span, or execution duration.

Traces help analyze **one specific execution**; event counters show **trends across many executions**; the Event Publication Registry tracks **completion status** in configurations supporting persistence.

## 9. Common mistakes when counting events by simple type name

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| Missing `module.events.published.ordering.OrderPlaced` | Instrumented event not yet published, wrong identifier/simple name, missing observability, or registry did not register meter | Open `/actuator/metrics`, publish a test event, verify module ID and event class |
| Querying metrics endpoint returns 404 | Endpoint not exposed or different URL/management port | Check `management.endpoints.web.exposure.include` and security |
| Count does not increase after business call | Code did not reach `publishEvent`, event not observed, or wrong meter name | Use logs/debugger to verify publish call and actual meter list |
| Count exceeds order count | One order may publish multiple times; counter does not deduplicate by `orderId` | Check business logs and idempotency/deduplication logic |
| Count is 0 after restart | Counter in the new instance reset | Use a time-series backend with `increase`/`rate` and aggregate across replicas |
| Dashboard metrics drop after refactoring | Class or module identifier changed, changing the meter name | Check old/new names and dashboard migrations |
| Summing aggregated and dedicated counters gives double | Both metrics measure the same publish activity differently | Pick only one source per calculation |
| Counter increases while listener fails | Counter measures publish, not completion | Inspect publication state, logs, and separate listener metrics |
| Too many series appear | Custom tag contains IDs or unbounded values | Enforce low-cardinality keys and normalize tag values |
| Same event type appears under multiple modules | Check how the framework detects modules, defines events, or configures detection | Compare actual meter names, module model, and event source |
| Exact meter name missing in Prometheus | Naming convention transforms dots, units, or counter suffixes | Inspect `/actuator/prometheus` and actual exported series names |

### 9.1. Short diagnostic workflow

For “`OrderPlaced` was published, yet no metric appears”, follow this sequence:

1. Check runtime dependencies `spring-modulith-observability-core` or `spring-modulith-starter-insight` and Spring Boot Actuator if endpoints are needed.
2. Ensure `/actuator/metrics` is reachable and the registry is active.
3. Run **a scenario that genuinely invokes `publishEvent(...)`** in a test environment.
4. List all meters and search for names starting with `module.events.published`.
5. Read the module identifier from `/actuator/modulith` and compare with the Java event's simple name.
6. If running multiple instances, inspect individual instances before checking backend aggregation.
7. If using a tag customizer, check whether labels produced unexpected values or additional meters.

Never use a missing metric as sole proof that a domain event was never emitted. Observability infrastructure may simply not be enabled or exporting properly.

## 10. Self-check exercise

Suppose a system has two modules, `ordering` and `billing`. Event classes:

```text
com.example.shop.ordering.OrderPlaced
com.example.shop.ordering.OrderCancelled
com.example.shop.billing.InvoiceIssued
```

During a run, the application publishes:

- `OrderPlaced`: 18 times.
- `OrderCancelled`: 4 times.
- `InvoiceIssued`: 11 times.

**Question 1.** Write the logical names of the three dedicated meters following `module.events.published.$moduleIdentifier.$simpleEventTypeName`.

**Question 2.** If the aggregated counter and the three dedicated counters all represent the publications above, can you sum all four counters to compute total events?

**Question 3.** A listener receiving `OrderPlaced` failed three times before succeeding. From `OrderPlaced=18`, can you deduce the number of retries and completed orders?

**Question 4.** If the team adds `orderId` as a tag on the dedicated counter, what operational risk arises?

**Answer hints:**

1. `module.events.published.ordering.OrderPlaced`, `module.events.published.ordering.OrderCancelled`, `module.events.published.billing.InvoiceIssued`.
2. No. Total observed publications in the example is `18 + 4 + 11 = 33`. The aggregated counter and dedicated counters are two views of the same activity; summing both causes double counting.
3. No. The publish counter does not confirm listener completion, retry count, or unique order count; track publication/handler status and business state separately.
4. `orderId` has high cardinality, potentially creating a time series per order and increasing memory/storage costs.

## 11. Summary

To **count events by simple event type name** in Spring Modulith, remember:

1. Dedicated meter names follow **`module.events.published.$moduleIdentifier.$simpleEventTypeName`**; for example, `module.events.published.ordering.OrderPlaced`.
2. **Simple event type name** is the Java type name without its package; **module identifier** is recognized by the Spring Modulith model.
3. Counters record **publishes**, not unique business events or successful listener runs.
4. Check `/actuator/metrics` first to learn actual meter names, then observe `COUNT` or use a time-series backend to compute `rate`/`increase` across intervals and multiple instances.
5. When extra labels are needed, use `ModulithEventMetricsCustomizer` with low-cardinality values; always account for event/module renames and tracing/context propagation boundaries.

Combining this metric with the **module graph, Actuator, traces, and event publication status** allows development teams to monitor domain event traffic while respecting the limits of each data source.

### References

- [Spring Modulith — Production-ready Features, Observability Metrics](https://docs.spring.io/spring-modulith/reference/production-ready.html): the two default counters, low-cardinality keys, and `ModulithEventMetricsCustomizer`.
- [Spring Modulith — ModulithEventMetrics API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetrics.html): customizing `Counter.Builder` per event class.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): event publications, listeners, status, and retries.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer, Actuator metrics, and backends.
- [Micrometer — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): counter characteristics, rate calculations, and usage principles.
