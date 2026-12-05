# Adding Observability API When Customization Is Needed

## Learning Objectives

In the **Enable Observability** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module, the goal is to help you use Spring Modulith to observe interactions between application modules in a Spring Boot application while keeping a clear boundary between framework-provided instrumentation and application-owned customization.

After this lesson, you will be able to:

1. Explain the roles of `spring-modulith-observability-api`, `spring-modulith-observability-core`, and `spring-modulith-starter-insight`.
2. Know **when the observability API must be placed on the compile classpath**, and when runtime instrumentation alone suffices.
3. Customize **metrics for business events** using `ModulithEventMetricsCustomizer` and understand the role of `ModulithEventMetrics`.
4. Customize the name and key-values of **module observations** using `ModulithObservationConvention`.
5. Distinguish metric tags, trace attributes, correlation IDs, and context propagation; choose appropriate cardinality.
6. Verify configuration via the dependency tree, event-generation tests, and actual telemetry data, avoiding claims beyond the collected signals.

> **Version scope:** Examples use artifact names and APIs available in Spring Modulith **2.2.x**, with dependencies managed by a BOM compatible with the project's Spring Boot version. Some older release lines use different artifact names, such as `spring-modulith-observability` instead of splitting `-core` and `-api`. Check the documentation for your exact target version before copying dependencies.

## 1. "Enabling Observability" and "Customizing Observability" Are Different Needs

Suppose a retail application has four application modules:

- **orders:** creates orders and publishes `OrderSubmitted`;
- **inventory:** reserves stock quantities to sell;
- **payments:** records payment outcomes;
- **shipping:** prepares fulfillment when conditions are met.

The development team wants to know which modules an order-processing request traverses, how long each boundary crossing takes, and how many events are published. Spring Modulith can instrument Spring components in an application module's API, create Micrometer observations/spans, and emit metrics for application events.

**Default need:** enable observability to get framework-provided traces and metrics. The application does not need to import any customization interfaces.

**Advanced need:** add a `channel=WEB` or `channel=STORE` tag to `OrderSubmitted` metrics, or adjust the observation convention for calls across module APIs. In this case, application source code must reference Java types from the **observability API**.

These two needs lead to two different classpath configurations. Overview diagram:

~~~mermaid
flowchart LR
    A["Application code\nOrderSubmitted, configuration"] -->|"compile"| B["spring-modulith-observability-api"]
    C["Spring Modulith module APIs"] --> D["spring-modulith-observability-core"]
    B --> D
    D --> E["Micrometer Observation / Metrics"]
    E --> F["Registry, tracing bridge,\nexporter, monitoring backend"]
    G["spring-modulith-starter-insight"] -.->|"bundles runtime dependencies"| D
    G -.->|"adds Actuator"| H["Spring Boot Actuator"]
~~~

This is a **responsibility** diagram, not an exhaustive declaration of transitive dependencies. The API provides types for compiling code; core provides the runtime infrastructure; Micrometer and the collection pipeline determine where data goes.

## 2. Distinguishing the Three Main Artifacts

| Artifact | Primary Role | Typical Scope | When Is It Needed? |
| --- | --- | --- | --- |
| `spring-modulith-starter-insight` | Convenience bundle for module Actuator and module observability. | Maven `runtime` / Gradle `runtimeOnly` | You want to enable the default Insight feature set for the running application. |
| `spring-modulith-observability-core` | Runtime infrastructure for module and event publication observability. | `runtime` / `runtimeOnly` | You want observability without necessarily needing the full starter. |
| `spring-modulith-observability-api` | Public interfaces for application code to customize event metrics and observation conventions. | Maven default compile / Gradle `implementation` | **Java code directly imports interfaces or classes from this API.** |

Current documentation also notes that `spring-modulith-starter-insight` includes Spring Boot Actuator and the components required for Insight. However, if **the project declares the starter at runtime**, source code in `src/main/java` does not gain the ability to import the starter's Java types on the **compile classpath** from that dependency alone.

### Easy Rules to Remember

- Want **default observability only**: add the Insight starter **or** the appropriate observability core; no standalone API declaration is needed yet.
- Want to **write Java beans to customize metrics/conventions**: add `spring-modulith-observability-api` to **compile scope**.
- Want to **export traces to Jaeger, Zipkin, Grafana/Tempo, or another backend**: you also need a Micrometer tracing bridge/exporter, sampling configuration, endpoints, and the corresponding backend; the observability API **does not replace** this part.
- Want to **generate a module graph/canvas as documentation during build/test**: use documentation support such as `spring-modulith-docs`; do not add the observability API just to generate diagrams.
- Want to **guarantee replay of event publications**: that is the job of the event publication registry/persistence mechanism, distinct from the metrics customizer.

## 3. Scenarios That Truly Require Adding the Observability API

A requirement should lead to `spring-modulith-observability-api` when the application **defines customization in code**. For example:

| Requirement | Need to import observability API? | Reason |
| --- | --- | --- |
| View default spans created when crossing a module API | No | Runtime instrumentation is handled by core. |
| Have a total count metric of published application events | No, if default metrics suffice | Spring Modulith creates default counters when enabled and properly configured. |
| Add `channel=WEB/STORE` tag to `OrderSubmitted` events | **Yes** | Requires providing a `ModulithEventMetricsCustomizer` bean. |
| Add a stable convention key-value to module observations | **Yes** | Requires implementing `ModulithObservationConvention`. |
| Only want to read `/actuator/modulith` | No | That is a feature of `spring-modulith-actuator`/the Insight starter. |
| Increase trace sampling rate | Usually no | Belongs to Spring Boot tracing/management configuration and the observability pipeline. |
| Propagate trace context across a message broker | Not required | Primarily involves tracing infrastructure and propagation mechanisms; may need separate integration. |
| Add `orderId`, `traceId` to logs | Not required | This is a logging/correlation concern; it does not necessarily require Modulith's customization API. |

**Decision point:** does your code use classes/interfaces from the `org.springframework.modulith.observability` package at compile time?

## 4. Configuring Dependencies with the Right Scope

The examples below assume the project already uses the Spring Modulith BOM to align versions. Do not hardcode arbitrary versions per artifact, as that easily mixes incompatible releases.

### 4.1. Gradle: Starter at Runtime, Customization API at Compile

~~~groovy
dependencies {
    // Insight infrastructure active at application runtime
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'

    // Allow application Java code to import the customization API
    implementation 'org.springframework.modulith:spring-modulith-observability-api'
}
~~~

This option fits when you want to keep both Module Actuator and default observability while adding one or more customization beans. **You do not need** to declare `spring-modulith-observability-core` again if the starter already brings it in.

### 4.2. Gradle: Observability Only, No Module Actuator Required

~~~groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-observability-core'
    implementation 'org.springframework.modulith:spring-modulith-observability-api'

    // General infrastructure example; actual setup depends on your Spring Boot configuration.
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
}
~~~

Add a tracer bridge/exporter if you need to inspect traces in an external system. In an application that already has Micrometer and Actuator from other starters, check the dependency tree before declaring extras.

### 4.3. Maven: Combining Runtime and Compile

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-insight</artifactId>
        <scope>runtime</scope>
    </dependency>

    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-observability-api</artifactId>
        <!-- Default Maven scope is compile -->
    </dependency>
</dependencies>
~~~

If you want to wire Core separately:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-observability-core</artifactId>
        <scope>runtime</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-observability-api</artifactId>
    </dependency>
</dependencies>
~~~

In the separate-core approach, the Micrometer/Spring Boot dependencies for instrumentation and telemetry export must be chosen according to your application's configuration.

### 4.4. Why Is the Compile Classpath Easily Misunderstood?

Suppose you write:

~~~java
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;
~~~

and only declare `runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'`. The build may report that `ModulithEventMetricsCustomizer` cannot be found: Gradle **does not put `runtimeOnly` dependencies on the compile classpath**. This is a scope issue, not evidence that Spring Modulith lacks API support.

Fix it by declaring:

~~~groovy
implementation 'org.springframework.modulith:spring-modulith-observability-api'
~~~

Distinguish between **dependencies pulled in by a starter** and **dependencies available when compiling application code**. After fixing, verify with:

~~~bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
~~~

Or with Maven:

~~~bash
mvn dependency:tree -Dincludes=org.springframework.modulith
~~~

On Windows, use the equivalent build wrapper command (`gradlew.bat`) if the shell does not support `./gradlew`. The command only checks the classpath; to confirm telemetry actually works, you still need to run the application.

## 5. Understanding Default Metrics Before Customizing

According to Spring Modulith 2.2 production-ready documentation, observability creates two counter groups for application events:

1. **`module.events.published`**: aggregates observed publications.
2. **`module.events.published.$moduleIdentifier.$simpleEventTypeName`**: a dedicated counter for an event type within a module, which can be enriched with appropriate business tags.

Low-cardinality tags described by the framework for the aggregate metric group:

| Metric or observation | Typical tags/keys | Meaning |
| --- | --- | --- |
| `module.events.published` | `module.event.type` | The published event type. |
| `module.events.published` | `module.identifier` | Application module identifier. |
| `module.events.published` | `module.name` | Module name. |
| Per-event counter | `module.identifier`, `module.name` | Source module of the specific event. |
| Module entry spans | `module.identifier`, `module.name`, `module.method`, `module.invocation-type` | Describes the interaction at the module boundary. |

**Customization via `ModulithEventMetricsCustomizer` targets the per-event-type counter.** Do not assume that adding a tag to the per-event counter automatically changes the meaning of the aggregate metric.

For example, with module `orders`, the `OrderSubmitted` event can produce a name following the convention:

~~~text
module.events.published.orders.OrderSubmitted
~~~

Any additional tags chosen by the application must have a **clear meaning**. If attaching `channel`, define `channel` as the ordering channel at the time **the event was published**, not necessarily the payment or shipping channel of the order.

### Metrics Are Not a Business Ledger

The counter increments when instrumentation observes a publication. It does not by itself prove:

- The event was processed and committed by a listener;
- The event was not redelivered;
- An external payment transaction succeeded;
- The number of unique orders equals the counter value.

When you need financial figures or business invariant guarantees, rely on authoritative business data and reconciliation. Metrics are suited for observing event volume, trends, anomalies, and tracking module interactions.

## 6. Customizing Event Metrics with `ModulithEventMetricsCustomizer`

This is the primary use case of the observability API.

### 6.1. Defining an Illustrative Event

The application has a business domain event:

~~~java
package com.example.shop.orders;

import java.util.UUID;

// Event type defined by the application itself, not a built-in Spring Modulith class.
public record OrderSubmitted(UUID orderId, String channel) {}
~~~

`channel` comes from a finite set of values such as `WEB`, `STORE`, `PARTNER`. `orderId` is data needed to locate a specific order; **it should not be placed in metric labels**.

### 6.2. Declaring the Customization Bean

~~~java
package com.example.shop.config;

import com.example.shop.orders.OrderSubmitted;
import java.util.Locale;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;

@Configuration(proxyBeanMethods = false)
public class ModuleMetricsConfiguration {

    @Bean
    ModulithEventMetricsCustomizer orderSubmittedMetrics() {
        return metrics -> metrics.customize(
            OrderSubmitted.class,
            (event, builder) -> {
                builder.tag("channel", normalizeChannel(event.channel()));
            }
        );
    }

    private static String normalizeChannel(String input) {
        if (input == null) {
            return "OTHER";
        }

        return switch (input.toUpperCase(Locale.ROOT)) {
            case "WEB" -> "WEB";
            case "STORE" -> "STORE";
            case "PARTNER" -> "PARTNER";
            default -> "OTHER";
        };
    }
}
~~~

**Key line explanations:**

- `ModulithEventMetricsCustomizer` is an observability API interface; Spring Modulith picks up this bean when creating event metrics.
- `metrics.customize(OrderSubmitted.class, ...)` selects a **specific event type**.
- The second argument is a callback receiving the event and a Micrometer `Counter.Builder`; the callback uses `builder.tag(...)` to add tags before the corresponding counter is built.
- `normalizeChannel(...)` bounds the number of tag values to keep cardinality low.
- There is no need to manually create a `Counter` or call `increment()` in the bean above; the framework still manages recording publications through its observability mechanism.

The API structure is defined by the `ModulithEventMetrics` interface: the overload using `BiConsumer<T, Counter.Builder>` customizes the builder for an event; another overload accepts `Function<T, Counter.Builder>` when you need full control over creating the builder. For most needs that simply add a few tags, **the `BiConsumer` overload is simpler and easier to maintain**.

### 6.3. Why Normalize the Channel Before Tagging?

Suppose the source takes `channel` from an HTTP request and places it verbatim into the event. If a user sends `channel=WEB-123456` per request, the number of metric series grows rapidly.

Meters typically partition time series by combinations of tags. If you have:

- 20 application modules;
- 15 event types;
- 3 business channels;

the number of combinations can be sizable yet still controlled by design. If you replace the three channels with hundreds of thousands of `orderId` values, cardinality easily blows past the metrics backend's budget.

Therefore:

- **Good:** `channel=WEB|STORE|PARTNER|OTHER`; `result=SUCCESS|REJECTED`.
- **Consider carefully:** method/module names when counts are dynamic or constantly changing.
- **Avoid as metric tags:** `orderId`, `customerId`, email, URLs with dynamic parameters, trace ID, UUID, event payload.

High-cardinality or sensitive information may be needed in **access-controlled traces/logs**, though even there it must adhere to data-protection rules and retention policies.

### 6.4. Customizing Multiple Event Types

You can register multiple rules in the same bean if they belong to the same telemetry policy:

~~~java
@Bean
ModulithEventMetricsCustomizer shopEventMetrics() {
    return metrics -> {
        metrics.customize(OrderSubmitted.class,
            (event, builder) -> builder.tag(
                "channel", normalizeChannel(event.channel())
            )
        );

        metrics.customize(PaymentSettled.class,
            (event, builder) -> builder.tag(
                "settlement_type", normalizeSettlement(event.type())
            )
        );
    };
}
~~~

The snippet above is an **excerpt from an illustrative configuration class**: `PaymentSettled` and `normalizeSettlement` are domain types/functions you must define yourself. Before adding many events, ask whether the tag genuinely supports queries/alerts or just adds complexity.

If two beans customize the same event type or the same tag name, verify the composition behavior of the release you use; avoid relying on callback execution order if that policy is not explicitly defined.

## 7. Customizing Module Observations with `ModulithObservationConvention`

Another need is changing how **module invocations** are represented in Micrometer observations.

Spring Modulith provides `ModulithObservationConvention`, which is an `ObservationConvention<ModulithContext>`. The default convention uses `ModulithContext` data such as module, invocation, and low/high-cardinality key values. When clearly required, an application can register its own convention bean.

### 7.1. When Should You Adjust the Convention?

- Standardize module span names or tags to match your organization's dashboards.
- Attach a stable attribute such as `business.domain=commerce` to module observations.
- Align key values with a tracing/metrics system that enforces shared naming conventions.
- Keep an internal observability contract stable when switching monitoring tools.

You do not need a custom convention if you only want a common field like `service.name` or environment across all metrics; those fields are better suited to resource attributes/common tags configuration in the Micrometer/tracing infrastructure.

### 7.2. Example Adding a Bounded-Cardinality Key

~~~java
package com.example.shop.config;

import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithContext;
import org.springframework.modulith.observability.ModulithObservationConvention;

@Configuration(proxyBeanMethods = false)
public class ModuleObservationConfiguration {

    @Bean
    ModulithObservationConvention shopModuleConvention() {
        return new ModulithObservationConvention() {

            @Override
            public KeyValues getLowCardinalityKeyValues(ModulithContext context) {
                return context.getLowCardinalityValues()
                        .and(KeyValue.of("business.domain", "commerce"));
            }
        };
    }
}
~~~

**Meaning:** the example preserves existing key values from `ModulithContext` and appends a stable, application-controlled tag. Other methods rely on the interface's default methods, so it avoids unnecessarily altering `getName()` or `getContextualName()`.

Things to verify in a real system:

1. If a tag already exists via common tags, avoid creating duplicate names and check how Micrometer handles duplicate tags.
2. Changing a convention can impact existing queries, dashboards, and alerts. Review it like a **telemetry contract change**.
3. Do not arbitrarily remove framework-provided keys (`module.identifier`, `module.invocation-type`, ...), as they help analyze module boundaries.
4. When adjusting high-cardinality keys, understand the difference between a **trace attribute** and a **metric tag** in your backend; do not assume sensitive data is handled safely just because it is placed in the high-cardinality group.
5. Specific API names/types can vary by release line. Before upgrading Spring Modulith, compare the Javadoc of `ModulithObservationConvention` and `ModulithContext` in the target version.

### 7.3. Differences Between the Two Customization Mechanisms

| Criterion | `ModulithEventMetricsCustomizer` | `ModulithObservationConvention` |
| --- | --- | --- |
| Direct target | Per-application-event-type counters. | Observations of module interactions, including names and key values per convention. |
| Extension point | `ModulithEventMetrics.customize(EventClass, callback)`. | Bean implementing `ModulithObservationConvention`. |
| Data objects | Specific event and `Counter.Builder`. | `ModulithContext` of the observed invocation. |
| Example usage | Add `channel` to `OrderSubmitted`. | Add `business.domain` to module observations. |
| Main risk | Series explosion when tags have high cardinality. | Changing span names/tags, breaking queries and dashboards. |
| Dependency requirements | Observability API at compile and core/starter at runtime. | Same. |

In scope, **an event metrics customizer does not modify module spans**, and **a module observation convention does not by default customize every per-event-name counter**. Pick the right extension point instead of forcing one hook to serve every need.

## 8. Separating Boundaries Between Application, Micrometer, and Tracing Backend

A common misconception is that adding `spring-modulith-observability-api` makes spans automatically show up in Grafana or Zipkin. The actual flow has additional steps:

~~~mermaid
sequenceDiagram
    participant Biz as orders / payments
    participant Mod as Modulith observability core
    participant Mic as Micrometer Observation
    participant Bridge as Tracing bridge / exporter
    participant Back as Observability backend

    Biz->>Mod: Publish OrderSubmitted or call module API
    Mod->>Mic: Create observation / counter
    Note over Mod,Mic: Customizer/convention modifies metadata
    Mic-->>Bridge: Signal if tracing is configured
    Bridge-->>Back: Export spans according to sampling and transport
    Note over Back: Dashboard only shows received data
~~~

### 8.1. API and Core Do Not Replace the Exporter

If customizer code compiles successfully but traces are missing:

- Confirm the application has enabled runtime instrumentation via core/starter.
- Confirm Micrometer Observation/Tracing and a bridge/exporter compatible with your Spring Boot version are present.
- Confirm the backend endpoint, authentication, and network connectivity.
- Check sampling in the test environment; low sampling can hide spans.
- Ensure the request actually passed through a point instrumented by Spring Modulith, such as a call to a component in an application module's API.

**Successful API compilation proves the classpath, not that data has been collected and exported.**

### 8.2. Context Propagation Is a Related but Separate Topic

Asynchronous interactions can pass through `@Async`, executors, schedulers, transactional event listeners, or message brokers. For related spans to appear in the same trace or be properly linked, corresponding propagation and instrumentation are required across those boundaries.

Adding an event metric tag `channel` does not make trace context travel with a message. Conversely, two spans sharing a `traceId` does not guarantee an event was not duplicated or that a business outcome was committed.

**Different identifiers, different functions:**

- `traceId`: helps correlate a chain of observed operations.
- `orderId`: identifies a business entity across multiple requests and retries.
- `eventId` or `idempotencyKey`: used to detect/prevent duplicate processing of an operation or message.

Metrics and traces are built for investigation; business correctness still requires data constraints, idempotency, and dedicated tests.

## 9. Safe Metric Tagging Strategy

Before adding a tag, answer four questions: **what does the data mean, how many values can it take, who uses it, and does it need to remain stable long-term?**

| Attribute | Suitable as a metric tag? | Reason |
| --- | --- | --- |
| `channel=WEB/STORE/PARTNER` | Usually suitable | Finite value set and useful for comparing traffic. |
| `event.result=ACCEPTED/REJECTED` | Can be suitable | Separates outcomes, provided the meaning is clearly standardized. |
| `module.identifier` | Suitable per framework metrics | Enables aggregation by module; relatively bounded count. |
| `orderId` | No | Value count grows with every order, creating massive numbers of time series. |
| `customerEmail` | No | Both high cardinality and contains personal information. |
| `traceId` | No | Nearly every trace has a unique value. |
| `exception.message` | Usually no | Can contain dynamic or sensitive data. |
| `tenantId` with hundreds of thousands of values | Usually no | Easily breaks cardinality budgets; consider bounded bucketing instead. |

### 9.1. Naming Invariants

Define the meaning before implementing:

- `channel` reflects the **normalized ordering channel**, not a raw HTTP header.
- `module.identifier` uses the framework's exact module definition; do not emit another custom tag with the same name.
- `result` should describe the state at **measurement time**: event published differs from handler completed or transaction committed.
- Do not reuse an old metric name for a completely new meaning without a migration plan.

### 9.2. Event Values Should Be Controlled at the Source

User-supplied input should be normalized **before** creating metric tags. From `OrderSubmitted(channel="web")`, `OrderSubmitted(channel="WEB")`, and `OrderSubmitted(channel="web-mobile-v42")`, we can map them into one of a few agreed groups.

Do not use expressions that build tags from unbounded strings, for example:

~~~java
// AVOID: every orderId creates a distinct tag value.
builder.tag("order.id", event.orderId().toString());
~~~

If you need to look up events for a single order, emit `orderId` via structured logs or a trace attribute evaluated against your security policy; do not use metric labels to index individual entities.

## 10. Verifying Configuration from Classpath to Live Data

Adding a customization bean changes observability behavior. Verify layer by layer to avoid confusing root causes:

| Layer | Verification Question | Example Check |
| --- | --- | --- |
| **Compile** | Does code importing the API compile? | `compileJava`, inspect `compileClasspath`. |
| **Runtime** | Is core/starter on the runtime classpath? | `runtimeClasspath`, start the application. |
| **Bean registration** | Does Spring pick up the customizer/convention bean? | Context test checking bean types and configuration. |
| **Publication** | Does the app actually publish the registered event type? | Trigger the `OrderSubmitted` scenario; inspect the publisher path. |
| **Metric** | Is the meter created with the expected name and tags? | Inspect `MeterRegistry` or enabled metrics endpoint. |
| **Tracing** | Is there a module span at the instrumented invocation point? | Inspect traces of a cross-module flow. |
| **Export** | Does the backend receive the signals? | Check collector, exporter, sampling, and dashboard. |
| **Security & cost** | Are there sensitive tags or abnormal cardinality? | Review tags and series budget. |

### 10.1. Verification Workflow Using a Business Scenario

Suppose the team added an `OrderSubmitted` customizer:

1. Start the application with `spring-modulith-observability-core` or the Insight starter; confirm the customization bean does not cause startup errors.
2. Publish at least two events with `channel="WEB"` and `channel="STORE"` through valid business paths.
3. Inspect the per-event meter and the `channel` tag. Expect tags `WEB` and `STORE`, and no `orderId`.
4. Publish an event with an unlisted value, e.g., `channel="MOBILE-UNKNOWN"`. Expect the `OTHER` tag thanks to the normalize function.
5. Inspect the aggregate `module.events.published` metric separately; confirm its meaning is not misinterpreted as unique order count.
6. If accompanying spans are expected, run an instrumented module interaction and verify the tracing bridge/exporter.
7. Review dashboards/alerts after tag changes; maintain compatibility or update queries in a controlled way.

Example test environment configuration using Actuator metrics:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics
~~~

This example only enables **accessing metrics over Actuator HTTP** per standard Spring Boot configuration. If you want a Prometheus endpoint, you need the corresponding registry and endpoint exposure. In production, enable management endpoints according to your system's permissions and topology.

You can use `GET /actuator/metrics` to list meter names when the endpoint is exposed:

~~~bash
curl --fail-with-body http://localhost:8080/actuator/metrics
~~~

Next, inspect the meter by the event's specific name. Displayed HTTP names and backend normalization can differ between Micrometer and Prometheus; verify directly in the application's registry/endpoint before writing dashboard queries.

### 10.2. Meaningful Regression Test Ideas

Tests should target the **telemetry contract**:

- An `OrderSubmitted("WEB")` event creates a meter with tag `channel=WEB` in the expected metric set.
- Unknown values do not create unbounded new tags and map to `OTHER`.
- `ModulithObservationConvention` preserves the default key values required by dashboards.
- Two different event types are not accidentally assigned the same metric meaning if design requires distinguishing them.
- No `orderId` or `customerEmail` tags are present.

Testing only that "the bean exists" does not prove the callback executed for real events. If the project has integration test contexts, trigger the real event-publishing flow and check the resulting telemetry; also avoid writing tests that merely mirror lines of the normalize function itself while skipping the integration path.

### 10.3. Interpreting Success Appropriately

A scenario with an incremented counter, exported span, and healthy Actuator **does not prove** that an order was billed accurately or that events were never duplicated. It is evidence that instrumentation collected signals as defined. Business correctness still depends on invariants, transactions, deduplication, testing, and reconciliation.

## 11. Common Issues and Root-Cause Analysis

### Issue 1 — Cannot Compile `ModulithEventMetricsCustomizer`

**Symptom:** IDE reports package `org.springframework.modulith.observability` or the customizer type cannot be found.

**Common cause:** only the starter/core is in `runtimeOnly`, without declaring `spring-modulith-observability-api` on the compile classpath.

**Fix:** add the API artifact under `implementation` or Maven compile scope; verify versions via BOM and dependency tree.

### Issue 2 — Code Compiles, but Metrics Lack the New Tag

Possible causes to investigate:

- Runtime observability core/starter is not enabled.
- The actual runtime event class differs from the type registered in `metrics.customize(...)`.
- No event-publishing path exists or that scenario was not executed.
- The configuration bean is outside component scan scope or was skipped due to a profile/condition.
- You are looking at the aggregate metric instead of the **per-event** counter.
- The dashboard is displaying an older series or tags were dropped during conversion/export.
- The new tag has not yet been ingested by the backend within the viewed time window.

**Fix:** check bean registration, event type, and runtime registry first, then check the exporter and dashboard.

### Issue 3 — Module Spans Exist, but Nothing Shows in the Tracing System

Core module observation may have run, yet **no tracing bridge/exporter is present** or spans were dropped by sampling. Verify the appropriate Spring Boot configuration and receiving backend. There is no basis for trying to fix a missing exporter by adding API customization.

### Issue 4 — Dashboard Series Count Spikes After Adding a Tag

This situation usually stems from deriving tags from IDs or unbounded input values. The fix is to replace the tag with a **finite value set**, reduce unnecessary dimensions, and evaluate the impact on the metrics backend. Depending on storage, you may need to delete or wait out retention for old series.

### Issue 5 — Default Tags Disappear After Writing a Convention

If a custom convention returns a new set of key values without keeping framework-provided ones, dashboards relying on `module.identifier` or `module.method` may lose data. The example in section 7 uses `context.getLowCardinalityValues().and(...)` to retain low-cardinality values from the context. When changing a convention, check both low/high-cardinality key values and the observation/span names expected by downstream tools.

### Issue 6 — Confusing Published Events with Completed Business Processing

`module.events.published` measures publication instrumentation, not a ledger entry or proof that all event consumers committed. If you need to track listener retries, the publication registry, and processing latency, design dedicated metrics with **clear definitions**, combining event registry data and tracing; do not rename tags to make default metrics appear to mean something else.

## 12. Pre-Production Checklist for Customizations

- [ ] Identified the exact need: customizing an event counter or a module observation?
- [ ] Selected a Spring Modulith version compatible with Spring Boot and aligned via BOM?
- [ ] Placed `spring-modulith-observability-api` in **compile scope** when code imports the API?
- [ ] Included the corresponding core/starter on the **runtime classpath**?
- [ ] Verified the customizer/convention bean is registered by Spring?
- [ ] Confirmed new tags have a small, stable value set with documented semantics?
- [ ] Kept sensitive data, `orderId`, `traceId`, and email out of metric labels?
- [ ] Checked per-event metrics separately rather than conflating them with aggregate metrics?
- [ ] Verified propagation, tracing bridge, and exporter if traces are needed?
- [ ] Updated dashboards, alerts, and recording rules, or maintained backward compatibility?
- [ ] Added tests for unknown tag values, misconfiguration, and unexported data?
- [ ] Exposed only necessary Actuator endpoints to authorized actors?

## 13. Self-Practice Exercises

1. A project already uses `runtimeOnly('spring-modulith-starter-insight')` and wants to write a `ModulithEventMetricsCustomizer` bean. What is the minimal Gradle change? Explain why this dependency is needed even though the starter brings in transitive dependencies.
2. A team wants to add `orderId` as a tag to investigate individual orders. What are the cardinality and security risks? Propose an alternative approach.
3. `OrderSubmitted` has a `channel` field populated from external requests. Design a finite value set and normalization handling for unexpected values before tagging.
4. A dashboard relies on `module.identifier`. When customizing `ModulithObservationConvention`, what must you preserve and test?
5. Customizer code compiles and the bean exists in the context, yet `channel` does not appear on the dashboard. Outline the investigation order from event publication and the runtime meter registry to the exporter.
6. Why can `traceId` not replace `eventId`/`idempotencyKey` when an event is redelivered?
7. When you only need the module graph via `/actuator/modulith`, why is it unnecessary to add the observability API on the compile scope?

## 14. Conclusion

When only default observability features are required, Spring Modulith supports a streamlined setup using `spring-modulith-starter-insight` or `spring-modulith-observability-core` at runtime. **Only add `spring-modulith-observability-api` to the compile scope when application code genuinely needs its extension points for customization**, primarily:

- `ModulithEventMetricsCustomizer`: enriches per-application-event-type counters with business tags of controlled cardinality.
- `ModulithObservationConvention`: adjusts naming/key-value conventions for module interaction observations.

Customizing observability helps operations teams answer business-operational questions more accurately, such as order volume by channel or module API call latency. It **does not implement a tracing backend on its own**, does not automatically propagate context across every asynchronous boundary, and does not prove that every business transaction succeeded. Always verify scope, event types, tags, instrumented paths, and actual collected data after making changes.

### References

- [Spring Modulith — Production-ready Features: Observing Application Modules, Event Metrics, Conventions](https://docs.spring.io/spring-modulith/reference/production-ready.html).
- [Spring Modulith — Appendix: Artifacts and typical scopes](https://docs.spring.io/spring-modulith/reference/appendix.html).
- [Javadoc: ModulithEventMetricsCustomizer](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetricsCustomizer.html).
- [Javadoc: ModulithEventMetrics](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetrics.html).
- [Javadoc: ModulithObservationConvention](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservationConvention.html).
- [Javadoc: ModulithContext](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithContext.html).
