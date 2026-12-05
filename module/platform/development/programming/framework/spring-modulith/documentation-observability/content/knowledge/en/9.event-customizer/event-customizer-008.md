# Multiple Customizers and Application Order in Spring Modulith Event Metrics

## 1. Scenario: Two Teams Both Want to Tag an Event Counter

A Spring Boot application organized with **Spring Modulith** has an `ordering` module that publishes the `OrderPlaced` domain event. When observing the application, the operations team wants to track **event publication counts by channel** (`web`, `mobile`). The product team also wants to distinguish **order creation origin** (`self-service`, `staff`).

Spring Modulith supports **`ModulithEventMetricsCustomizer`** to adjust Micrometer counters per event type. Because different parts of an application can declare their own customizers, three questions arise:

1. Can you declare **multiple `ModulithEventMetricsCustomizer` beans**?
2. When **multiple customizers register rules for `OrderPlaced`**, in what order are they applied?
3. If rules modify the same property on `Counter.Builder`, is the outcome always "last customizer wins"?

This lesson clearly distinguishes **Spring bean ordering**, **rule registration order for an event**, and **`Counter.Builder` creation/enrichment order**. The safe approach is never to rely on implicit ordering when designing metric contracts.

> **Goal:** learn how to combine multiple customizers, avoid overrides/conflicts, understand what `@Order` does, and verify actual meter names and tags via Actuator or an integration test.

## 2. What Does a Customizer Actually Customize?

Spring Modulith provides two counter forms related to domain event publication:

| Micrometer Meter | Meaning |
| --- | --- |
| `module.events.published` | Aggregate counter of event publications, using tags for categorization |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Individual counter by module and Java event type name; supports adding tags from event values |

For example, publishing `OrderPlaced` in the `ordering` module can increment the logical meter:

```text
module.events.published.ordering.OrderPlaced
```

`ModulithEventMetricsCustomizer` is used to customize **how the individual counter for an event is built**; it is not a hook that automatically modifies every meter in `MeterRegistry`, nor does it control the invocation order of event listeners.

In the Spring Modulith API:

```java
@FunctionalInterface
public interface ModulithEventMetricsCustomizer {
    void customize(ModulithEventMetrics metrics);
}
```

`ModulithEventMetrics` offers two ways to register customizations:

```java
// Form 1: enrich an already-created Counter.Builder
<T> ModulithEventMetrics customize(
        Class<T> type,
        BiConsumer<T, Counter.Builder> consumer);

// Form 2: supply the logic to create Counter.Builder
<T> ModulithEventMetrics customize(
        Class<T> type,
        Function<T, Counter.Builder> factory);
```

These are **API signatures for explanation**, not methods you rewrite outside the interface. In an application, you typically pass a lambda receiving `metrics` and invoke the needed overload.

Notable details from the Javadoc:

- `BiConsumer` receives the **event instance** and **`Counter.Builder`**, making it suitable for adding tags from event data.
- The `Function` overload customizes **builder creation**. A builder created this way **still receives** customizations registered via `BiConsumer`.
- The API does not guarantee that two rules mutating the same tag key will follow a uniform merge/overwrite strategy across all backend versions.

Therefore, separate the two stages: **create builder → enrich builder → register counter in registry**. Do not confuse these stages with **the order Spring invokes customizer beans during configuration initialization**.

```mermaid
flowchart TD
    A["Spring context<br/>ModulithEventMetricsCustomizer beans"] --> B["Register rules<br/>by event type"]
    B --> C["An event is published"]
    C --> D["Create Counter.Builder<br/>default or factory"]
    D --> E["Apply enrichment rules<br/>BiConsumer for event"]
    E --> F["Register/find Counter<br/>in MeterRegistry"]
    F --> G["COUNT increments"]
    G --> H["/actuator/metrics<br/>or monitoring backend"]
```

This diagram is a **conceptual model**. How rules are stored, selected, merged, and executed can change across Spring Modulith branches; to assert exact precedence in a given app, inspect the source/tests of that exact version.

## 3. Multiple Customizers for **Different Events**

This is the easiest case to manage: each customizer owns a separate event type or event group without touching the same builder.

Suppose:

```java
package com.example.shop.ordering;

public record OrderPlaced(String orderId, String channel) {}
```

```java
package com.example.shop.payment;

public record PaymentAuthorized(String paymentId, String provider) {}
```

We declare two Spring beans in `com.example.shop.config`:

```java
package com.example.shop.config;

import com.example.shop.ordering.OrderPlaced;
import com.example.shop.payment.PaymentAuthorized;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;

@Configuration(proxyBeanMethods = false)
class DomainEventMetricsConfiguration {

    @Bean
    ModulithEventMetricsCustomizer orderEventTags() {
        return metrics -> metrics.customize(
                OrderPlaced.class,
                (event, builder) ->
                        builder.tag("channel", channel(event.channel())));
    }

    @Bean
    ModulithEventMetricsCustomizer paymentEventTags() {
        return metrics -> metrics.customize(
                PaymentAuthorized.class,
                (event, builder) ->
                        builder.tag("provider", provider(event.provider())));
    }

    private static String channel(String input) {
        return "web".equals(input) || "mobile".equals(input) ? input : "other";
    }

    private static String provider(String input) {
        return "bank".equals(input) || "wallet".equals(input) ? input : "other";
    }
}
```

With this organization:

- `orderEventTags` only attaches the `channel` tag to `OrderPlaced`.
- `paymentEventTags` only attaches the `provider` tag to `PaymentAuthorized`.
- Since the two rules do not compete on **the same event type and tag**, bean invocation order generally **does not affect the expected outcome**.

Note: creating the bean does not mean the metric appears immediately at startup. Individual counters are usually registered or populated only after a matching event is recorded. If a metric is missing, check actual event publication, runtime observability, and meter names in your running version.

## 4. Multiple Customizers for **the Same Event Type**

A trickier scenario: the `ordering` module wants to add `channel`, while an internal library wants to add `origin` for the same `OrderPlaced` event.

Example with two independent beans:

```java
@Bean
ModulithEventMetricsCustomizer orderChannelTags() {
    return metrics -> metrics.customize(
            OrderPlaced.class,
            (event, builder) -> builder.tag(
                    "channel", normalizeChannel(event.channel())));
}

@Bean
ModulithEventMetricsCustomizer orderOriginTags() {
    return metrics -> metrics.customize(
            OrderPlaced.class,
            (event, builder) -> builder.tag(
                    "origin", "checkout"));
}
```

This snippet shows two `@Bean` methods in an existing `@Configuration` class with a `normalizeChannel(...)` helper. The rules **do not collide on tag keys**; in setups supporting accumulating multiple rules per event, both `channel` and `origin` are expected.

However, to **avoid depending** on how the framework stores/iterates multiple rules for the same type and avoid debating which bean runs first, you can consolidate related rules into one customizer with an explicit sequence:

```java
package com.example.shop.config;

import com.example.shop.ordering.OrderPlaced;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;

@Configuration(proxyBeanMethods = false)
class OrderEventMetricRules {

    @Bean
    ModulithEventMetricsCustomizer orderPlacedMetricCustomizer() {
        return metrics -> metrics.customize(
                OrderPlaced.class,
                (event, builder) -> {
                    builder.tag("channel", normalizeChannel(event.channel()));
                    builder.tag("origin", "checkout");
                });
    }

    private static String normalizeChannel(String input) {
        if ("web".equals(input) || "mobile".equals(input)) {
            return input;
        }
        return "other";
    }
}
```

In this code, the **statement order inside the lambda** is well-defined by Java: attach `channel`, then attach `origin`. Even better, use **two distinct tag names** so the outcome never relies on whether Micrometer handles duplicate keys as "first wins" or "last wins."

### 4.1. When to Split vs. Consolidate?

| Situation | Preferred Organization |
| --- | --- |
| Two rules belong to **two independent event types** | Split customizer beans to separate ownership |
| One event needs several independent tags with small rule logic | One `BiConsumer` with clear `builder.tag(...)` calls |
| Multiple modules want to enrich tags on the same event | Have one coordinator for the metric contract; accept independent rules and compose them explicitly |
| Multiple rules write **the same tag key** or change meter name | Do not rely on implicit precedence; resolve conflicts in a single rule |
| Need to alter how `Counter.Builder` is initialized | Consider the `Function` overload, checking naming and standard tags carefully |

There is no requirement to collapse every customizer across the application into one class. What must be protected is **a consistent contract for each metric**: name, tag-key set, tag-value semantics, and cardinality policy.

## 5. Properly Understanding **Three Kinds of Ordering**

One source of hard-to-diagnose bugs is using the single word "order" for three distinct things:

| Order | Where Does It Apply? | What Can Be Guaranteed |
| --- | --- | --- |
| **A. Spring bean iteration order** | Spring supplies `ModulithEventMetricsCustomizer` beans to auto-configuration | `@Order`/`Ordered` only takes effect when the consumer **uses ordered traversal** |
| **B. Rule registration order** | `metrics.customize(Event.class, ...)` is called to register each rule | Depends on how the SPI/implementation stores rules; cannot be inferred from bean names |
| **C. Builder processing order** | On an event: create builder then run enrichment callbacks | Javadoc guarantees a builder from the `Function` overload still receives `BiConsumer` rules; it does **not** guarantee precedence across conflicting callbacks |

Consequently, "bean A has `@Order(1)`" is **not equivalent** to "tag A definitely wins when two callbacks mutate the same key."

### 5.1. What Does Spring's `@Order` Actually Do?

In Spring, the `@Order` annotation and `Ordered` interface express a bean's **priority** inside sorted collections/lists. By Spring convention, **smaller numbers have higher priority**.

For example:

```java
import org.springframework.core.annotation.Order;

@Bean
@Order(10)
ModulithEventMetricsCustomizer firstCustomizer() {
    return metrics -> metrics.customize(
            OrderPlaced.class,
            (event, builder) -> builder.tag("channel", "web"));
}

@Bean
@Order(20)
ModulithEventMetricsCustomizer secondCustomizer() {
    return metrics -> metrics.customize(
            OrderPlaced.class,
            (event, builder) -> builder.tag("origin", "checkout"));
}
```

These two `@Bean` methods are illustrative snippets inside a `@Configuration`. If a consumer calls `ObjectProvider<ModulithEventMetricsCustomizer>.orderedStream()`, Spring returns beans by order policy—priority 10 before 20. However:

- Having `@Order` alone **does not prove** your running Spring Modulith version consumes customizers via `orderedStream()`.
- Even when **`customize(metrics)` invocation order** is known, the order in which **callbacks run per event** still depends on the implementation.
- If two callbacks collide on a tag key or replace the builder factory, `@Order` does not establish a documented merge contract.

In other words, **`@Order` is an ordering hint to Spring**, not a universal override policy across customization APIs.

### 5.2. If Fixed Ordering Is Mandatory, Make It Explicit in One Place

Instead of letting two beans fight over a tag, create **one** customizer bean and run steps in an explicit sequence:

```java
@Bean
ModulithEventMetricsCustomizer orderedOrderPlacedRules() {
    return metrics -> metrics.customize(
            OrderPlaced.class,
            (event, builder) -> {
                String channel = normalizeChannel(event.channel());

                // 1. Normalize business data.
                builder.tag("channel", channel);

                // 2. Add a single well-defined origin.
                builder.tag("origin", "checkout");

                // 3. Do not add a second "channel" tag.
            });
}
```

This snippet assumes `normalizeChannel` is already defined. Java execution order inside the callback is explicit, yet **the outcome does not depend on conflicts** because each tag key is added once. That is far more reliable than guessing "the last rule overwrites the earlier rule."

### 5.3. `Function` and `BiConsumer` Overloads: A Separate Phased Contract

The `ModulithEventMetrics` Javadoc states:

- `customize(Class<T>, Function<T, Counter.Builder>)` supplies **how to create the builder** for that event type.
- `customize(Class<T>, BiConsumer<T, Counter.Builder>)` supplies **how to enrich the builder**.
- A builder created by a custom factory **is still processed** by registered enrichment callbacks.

This yields a **phased** ordering:

```text
Choose builder (default or custom factory)
    → apply enrichment rules (BiConsumer)
    → register meter and record publication
```

However, this is not enough to conclude that **two factories registered for the same event type** compose additively, or which of factory A/B wins on conflict. If you must change metric names or builder construction, designate **one owner for the factory per event type**.

**Warning:** a custom `Counter.Builder` can drop standard naming conventions or default tags if built carelessly. Dashboards querying `module.events.published.$moduleIdentifier.$simpleEventTypeName` may stop working. Prefer the `BiConsumer` overload when you only need to add tags.

## 6. Conflicts to Avoid

### 6.1. Two Rules Using the Same Tag Key

For example, customizer A writes `channel=web` and B writes `channel=mobile` for the same event. Do not assume one silently overrides the other without side effects:

- Micrometer operates on **meter identity** defined by name and tag set. Adding duplicate tag keys can yield unexpected results or series differing from dashboard queries.
- Some registries/backends also enforce **tag-key consistency** across meters sharing the same name.
- Even if one value appears to win in the current release, that is not a business contract to rely on across upgrades.

**Solution:** normalize the `channel` value in a single place, then add it **once**. To record a different piece of information, use another clearly named key such as `origin`.

### 6.2. Two Rules Both Replacing Builder Creation

If two places both register the `Function` overload for `OrderPlaced.class`, conflicts can arise over meter name, base unit, description, or tags. Do not slap `@Order` on them as a "fix" without knowing how the implementation handles multiple factories.

**Solution:** agree on **one factory per event type** if replacing the factory is truly required; other components should only register controlled tag enrichments with distinct keys.

### 6.3. Tags Changing Structure Based on Data

For example:

```java
// Avoid: the same meter sometimes has the "discount" tag and sometimes does not.
if (event.hasDiscount()) {
    builder.tag("discount", "yes");
}
```

When the same metric name has an inconsistent set of tag keys across events, exporters may struggle to aggregate or reject series. Use a consistent tag key:

```java
builder.tag("discount", event.hasDiscount() ? "yes" : "no");
```

This is **illustrative code** assuming the event has a `hasDiscount()` method; it is not a method on the `OrderPlaced` record from the opening example.

### 6.4. Cardinality and Data Leaks

Never add `orderId`, `paymentId`, emails, tokens, timestamps, or URLs containing IDs to metric tags. These attributes can spawn unbounded time series, inflating memory load and backend costs. For `channel` or `provider`, restrict to small value sets, normalize invalid inputs to `other`, and never put secrets into labels.

## 7. A Recommended Extensible Configuration

A configuration for a multi-module application can follow these rules:

1. **Each event type has one metric-contract owner:** meter/tag names and normalization rules.
2. **Each tag key has only one place determining its value.**
3. Split customizer beans only when events/rules are **independent**, or when implementation behavior explicitly supports the intended composition.
4. For rules that must execute in sequence, place them **in an explicit chain** inside one customizer rather than relying on Spring bean scan order.
5. When replacing the factory, separate factory ownership from enrichment rules and verify the result in `MeterRegistry`.

Example:

```mermaid
flowchart LR
    A["order module<br/>OrderPlaced"] --> C["Metric contract<br/>ordering.OrderPlaced"]
    B["payment module<br/>PaymentAuthorized"] --> D["Metric contract<br/>payment.PaymentAuthorized"]
    C --> E["Tags channel + origin<br/>one unified callback"]
    D --> F["Tag provider<br/>independent callback"]
    E --> G["MeterRegistry"]
    F --> G
    G --> H["Actuator / metrics"]
```

This pattern fits Spring Modulith's philosophy: each application module has clear boundaries, while runtime observability maintains a stable contract, making interactions verifiable without hidden cross-module coupling in metrics.

## 8. Verifying Metrics and Ordering After Running the Application

### 8.1. Dependencies

If your Spring Boot project already manages versions with a compatible Spring Modulith BOM/dependency management, add:

```kotlin
dependencies {
    // Compile-time API required when application code references the customizer.
    implementation("org.springframework.modulith:spring-modulith-observability-api")

    // Insight provides module observability and Spring Boot Actuator.
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight")
}
```

This **Gradle Kotlin DSL** example omits versions assuming a BOM is configured. If you only need module observability, you can use the observability core artifact instead of the Insight starter, though accessing `/actuator/metrics` still requires Spring Boot Actuator and endpoint exposure.

### 8.2. Enabling and Inspecting Meters in Actuator

Example `application.yml` for a learning environment:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health, metrics, modulith
```

After starting the app and publishing a sample event:

```bash
# List registered meters
curl -sS http://localhost:8080/actuator/metrics

# Look up the logical individual counter for OrderPlaced
curl -sS \
  http://localhost:8080/actuator/metrics/module.events.published.ordering.OrderPlaced
```

The Actuator response can include `name`, `measurements`, and `availableTags`; if customizers work, you expect keys like `channel` and `origin` in the individual counter's tag list. Verify exact values in your own application.

**Do not conclude "the second customizer didn't run" just because the endpoint shows a single `COUNT` value.** Counters may be aggregated across tags, or matching events may not have been published yet. Query each tag combination or inspect `MeterRegistry` directly in an integration test.

Example of filtering by tags on the metrics endpoint:

```bash
curl -G \
  --data-urlencode "tag=channel:web" \
  --data-urlencode "tag=origin:checkout" \
  http://localhost:8080/actuator/metrics/module.events.published.ordering.OrderPlaced
```

`/actuator/modulith` helps verify module names at runtime; this endpoint does **not** report customizer ordering. Tracing spans can correlate events with requests, yet also do not replace checking metric tags.

### 8.3. What Should an Integration Test Assert?

Do not only assert that the application has two beans. Verify the **final output**:

| Test Case | Outcome to Verify |
| --- | --- |
| Publish `OrderPlaced("o1", "web")` | Individual meter `ordering.OrderPlaced` has `channel=web` and `origin=checkout` |
| Publish `OrderPlaced("o2", "mobile")` | Series with `channel=mobile` exists without losing the `web` series |
| Publish `OrderPlaced("o3", "unexpected")` | Normalized to `channel=other`, no unbounded dynamic tag |
| Publish `PaymentAuthorized` | Payment counter has `provider`; does not inherit ordering's `channel` tag |
| Two rules accidentally use the same tag key | Test/review flags the conflict; do not treat "second bean wins" as a spec |
| Upgrade Spring Modulith/Micrometer version | Integration test suite still verifies naming, tags, values, and ordering if needed |

In a Spring Boot test, inject `ApplicationEventPublisher` and `MeterRegistry` and assert on `Counter` instances by name + tag keys/values after publishing events. Do not guess ordering from constructor logs or `@Bean` method names. Assert module names using the **actual identifier**, rather than guessing from package names alone if custom module detection is configured.

If you specifically want to inspect **Spring bean order**, fetch `ObjectProvider<ModulithEventMetricsCustomizer>.orderedStream()` from the application context. Still, **the order returned by Spring** does not by itself prove callback execution order inside `ModuleEventCounterFactory`. Observing the created counter remains the definitive test.

### 8.4. Safely Testing "Two Rules on the Same Event Type"

To study ordering in your active version without relying on assumptions:

1. Register two customizers adding two distinct keys, such as `channel` and `origin`.
2. Publish one event and verify **both tags appear** on the meter.
3. Add `@Order(10)` and `@Order(20)`; swap the values and restart.
4. Observe whether the tag set changes; with two independent keys, the outcome **should be equivalent**.
5. If you must prove callback invocation order, write a **test instrumenting call order** specifically for that implementation/version; never turn a tag-conflict test into a production contract.

You do not need to modify production configuration to test this; use a local profile or a test context.

## 9. Distinguishing Customizers from Event Listeners and Tracing

An architecture can have multiple listeners for `OrderPlaced`, yet **listener count is unrelated to customizer count**:

- `@ApplicationModuleListener` or `@EventListener` handles **business logic after the event occurs**.
- `ModulithEventMetricsCustomizer` configures **how counters for event publication are recorded**.
- `ModulithObservationConvention` adjusts **conventions for module observations/spans**, which is distinct from customizing event counters.
- `ApplicationModules` and `/actuator/modulith` describe **module boundaries and detected dependencies**, containing no information about metrics customizer precedence.

Even when `module.events.published.ordering.OrderPlaced` increments, that does not prove all listeners completed. To check publication/listener completion, use the Event Publication Registry or corresponding telemetry. To see which modules an event passed through during a request, use traces/spans and proper context propagation, especially across `@Async` or message brokers.

## 10. Common Errors and How to Handle Them

| Symptom | Possible Cause | Action |
| --- | --- | --- |
| Two customizer beans exist, but only one tag appears | Version does not accumulate same-type rules as expected, registration conditions differ, or tags are filtered | Inspect meters in registry; consolidate into one explicit coordinating customizer if needed |
| Changing `@Order` does not change metric output | Rules are independent, or consumer does not use bean order to determine builder callbacks | Do not assume a bug; check source/API and actual ordering requirement |
| Confusing results for duplicate tag keys | Multiple rules write the same key | Keep a single owner for each tag key's value |
| Meter missing right after startup | Individual counter not created/recorded until a matching event occurs | Publish an event in a test; list `/actuator/metrics` |
| Counter has a different name than predicted | Module identifier, simple event type name, or custom builder factory changed | Check `/actuator/modulith` and actual meter names |
| A series disappears after refactoring | Event class/module renamed, or tag contract changed | Review dashboards and migrate metric names/tags |
| Different events have different tag-key sets | Callback adds tags conditionally | Keep tag keys consistent; use `other`/`none` as values |
| Time-series count skyrockets | Event ID, user ID, or free-form strings attached to tags | Use low-cardinality tags and normalize inputs |
| Counter increments while listener fails | Counter measures publish, not listener completion | Inspect publication status, logs, and tracing |
| Tracing does not connect spans across modules | Context lost across async/executor/broker | Fix context propagation; do not blame the metrics customizer |

## 11. Self-Check Exercises

**Exercise 1.** Two customizer beans add `channel` and `origin` respectively to `OrderPlaced`. Can we assert that the bean with `@Order(20)` runs **after** `@Order(10)` in every Spring Modulith implementation and definitely overrides a colliding tag key?

**Hint:** No. `@Order` applies within Spring's ordered collection/stream mechanisms. How the SPI is implemented and in what order callbacks execute must be verified in the specific version. Never design colliding tag keys.

**Exercise 2.** One customizer uses the `Function` overload to create the builder, while another uses `BiConsumer` to attach tags. What does the Javadoc allow us to conclude?

**Hint:** A builder from the factory still receives `BiConsumer` rules. However, you cannot assume ordering/precedence across **multiple factories** for the same type or across multiple rules mutating the same attribute.

**Exercise 3.** One event has `channel=null`, and the next has `channel="mobile"`. Why should we normalize?

**Hint:** Tags require valid values and a controlled value set; convert null/out-of-list cases to `other` to avoid errors and unpredictable cardinality.

**Exercise 4.** In a multi-module configuration, how can you prove all `OrderPlaced` rules produced the right tag set after a single publication?

**Hint:** Write an integration test using the event publisher and `MeterRegistry`, or query `/actuator/metrics` with `tag` filters. Verify the resulting metric directly rather than merely counting registered beans.

## 12. Summary

When working with **multiple `ModulithEventMetricsCustomizer` beans**, the pragmatic rules are:

1. Distinguish **Spring bean order**, **rule registration order**, and **`Counter.Builder` processing order**.
2. **`@Order`** only matters when the consumer uses an ordered collection/stream; it never guarantees a "last wins" policy for conflicting tag mutations.
3. The two `customize(...)` overloads have distinct responsibilities: `Function` creates the builder; `BiConsumer` enriches the builder after creation.
4. Prefer **independent customizers for different events**, and **one coordinator** when multiple rules affect the same event—especially if tag keys could collide or a factory is replaced.
5. Always verify **actual meter names, tags, and measurements**; cardinality limits, event publication vs. listener completion, and context propagation still require separate attention.

Applying these practices keeps dashboards stable as a Spring Modulith app grows in modules, multiple teams extend metrics, and operations correlates the **module graph, Actuator, event metrics, and tracing**.

### References

- [Spring Modulith — Production-ready Features: Observability Metrics](https://docs.spring.io/spring-modulith/reference/production-ready.html): counter names and `ModulithEventMetricsCustomizer` examples.
- [Spring Modulith — `ModulithEventMetricsCustomizer` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetricsCustomizer.html): `customize(ModulithEventMetrics)` callback.
- [Spring Modulith — `ModulithEventMetrics` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetrics.html): `Function` and `BiConsumer` overloads and the relationship between customization phases.
- [Spring Modulith — Module Observability Auto-configuration API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/autoconfigure/ModuleObservabilityAutoConfiguration.html): consuming `ObjectProvider<ModulithEventMetricsCustomizer>` when creating the counter factory.
- [Spring Framework — `ObjectProvider.orderedStream()`](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/beans/factory/ObjectProvider.html): bean order based on Spring ordering conventions.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): `MeterRegistry`, `/actuator/metrics`, and how to inspect tags.
