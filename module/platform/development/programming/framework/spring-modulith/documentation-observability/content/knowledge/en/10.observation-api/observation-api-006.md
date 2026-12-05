# ObservationFilter for Modifying Context

## Learning Objectives

In the **Observation API** chapter, this lesson focuses on using **Micrometer Observation's** `ObservationFilter` to adjust an observation's metadata before it completes. This is part of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module: using Spring Modulith to document application module boundaries and observe interactions across parts of a Spring Boot application through the module graph, Actuator, event metrics, tracing, and context propagation.

After this lesson, you will be able to:

1. Describe the roles of `Observation`, `Observation.Context`, `ObservationRegistry`, `ObservationHandler`, and where `ObservationFilter` sits in the observation lifecycle.
2. Write an `ObservationFilter` bean to **add, modify, or remove key-values** in the context when an observation ends.
3. Apply a filter selectively to **module entry observations** via `ModulithContext`, avoiding unintended labels on HTTP/DB/Redis observations.
4. Clearly distinguish `ObservationFilter` from `ObservationConvention`, `ObservationPredicate`, `ObservationHandler`, and **context propagation** across threads or message brokers.
5. Choose appropriate **low-cardinality** and **high-cardinality** key-values while limiting exposure of sensitive data.
6. Verify changes in context, metrics, and traces while recognizing the limitations of a filter running in the `stop` phase.
7. Know when to use a global filter versus choosing `ModulithObservationConvention` or placing metadata at observation creation time.

> **Scope:** Examples use Java 17+, Spring Boot with Micrometer Observation, and a Spring Modulith version supporting `ModulithContext`. Class/API names and dependency details must be checked against your deployed Spring Boot, Spring Modulith, and Micrometer versions. `ObservationFilter` is a **Micrometer** API; Spring Modulith uses it in module observability rather than inventing a separate filter interface of the same name.

---

## 1. What Is Observation Context and Why Modify It?

In Micrometer, an `Observation` represents a tracked operation, such as an HTTP request, a call across an application module API, or an order-processing segment instrumented by the application. It holds an **`Observation.Context`** containing metadata for `ObservationHandler` instances to convert into metrics, spans, or other observability signals.

The context is a **mutable** object that can carry:

- **Observation name:** `name`, typically used to group measurements of the same kind.
- **Contextual name:** `contextualName`, helping represent the operation in traces.
- **Low-cardinality key-values:** labels with a finite value set such as `module.identifier=orders` or `shop.outcome=SUCCESS`.
- **High-cardinality key-values:** attributes with many distinct values, usable in traces when properly configured; unsuitable as metric labels.
- **Event and error information** recorded through the Observation API.
- **Arbitrary data** in the context's map, used to exchange information between instrumented code and observability components.

For example, a call entering the `inventory` module instrumented by Spring Modulith may carry:

~~~text
Observation name: <per Spring Modulith convention>
Context type:     ModulithContext
Low-cardinality:
  module.identifier = inventory
  module.name       = Inventory
  module.invocation-type = bean
High-cardinality:
  module.method     = InventoryFacade.reserve(...)
~~~

This is a **conceptual illustration**. Actual observation names, method representations, and how backends export attributes must be checked from your running application's telemetry. These fields help analyze module activity; they do not prove that a stock reservation committed successfully.

### 1.1. When Metadata Becomes Known After Start Time

Some attributes are known only **after the operation finishes**:

- Final result classified as `SUCCESS`, `REJECTED`, or `FAILED`.
- An error has been identified and mapped to a normalized group.
- Temporary data in the context needs to be cleaned up before final handler processing.
- An operational label must be added conditionally based on context type.

`ObservationFilter` is an extension point for handling this kind of need during the **observation completion phase**.

### 1.2. Business Example

Suppose the `orders` module calls the `payments` module. The operations team wants **module entry observations** to carry an extra `architecture.component=application-module` label so they can query them separately from HTTP or JDBC spans. This label is stable and is not a business ID.

A filter can check `context instanceof ModulithContext` and append that label. Other observations remain untouched.

If you want to add a `shop.outcome` label based on a value recorded during processing, a filter can also read that value from `Observation.Context` when the observation stops and normalize it into a finite set.

## 2. Where Does ObservationFilter Sit in the Lifecycle?

Micrometer distinguishes these components:

| Component | Primary Responsibility |
| --- | --- |
| `ObservationRegistry` | Manages observation configuration, handlers, filters, predicates, and conventions. |
| `Observation` | Represents an observed unit of work; provides `start()`, `openScope()`, `error(...)`, `stop()`. |
| `Observation.Context` | Holds observation metadata/state; mutable. |
| `ObservationConvention` | Defines name and key-values by context type, before or during metadata initialization per instrumentation mechanism. |
| `ObservationPredicate` | Decides whether an observation becomes a **no-op** at creation time. |
| `ObservationFilter` | **Transforms the context when the observation stops**, before handlers execute `onStop`. |
| `ObservationHandler` | Reacts to lifecycle events such as `onStart`, `onError`, `onStop`; can create meters or tracing spans. |

According to Micrometer documentation, when `Observation.stop()` is called, registered `ObservationFilter` instances run **before** `ObservationHandler.onStop(...)` callbacks. Thus a filter can enrich the context with stop-time information for handlers to consume.

~~~mermaid
sequenceDiagram
    participant App as Code / Spring Modulith
    participant Obs as Observation
    participant Filter as ObservationFilter
    participant Handler as ObservationHandler

    App->>Obs: createNotStarted(...)
    App->>Obs: start()
    Obs->>Handler: onStart(context)
    App->>Obs: openScope(), execute logic
    App->>Obs: error(...) if error
    Obs->>Handler: onError(context) if applicable
    App->>Obs: stop()
    Obs->>Filter: map(context)
    Filter-->>Obs: modified context
    Obs->>Handler: onStop(context)
    Note over Handler: Record metadata per handler/backend
~~~

The diagram highlights **where the filter runs in the stop phase**, rather than describing every callback or internal ordering in every implementation. `openScope()` and `close()` have their own lifecycle; with `observation.observe(...)`, Micrometer wraps a code block and stops the observation automatically.

### 2.1. Important Limitations of `stop` Timing

- Filters **do not run before `onStart`**. If a handler decides to create or name a span/timer at start time, editing metadata at stop will not automatically undo all decisions already made.
- Filters **cannot alter elapsed duration**, return a different HTTP response, or undo business side effects.
- If an observation is never created, is a no-op, or is never stopped along the expected path, the filter may not be called as you anticipate.
- A filter removing a sensitive label at stop **does not guarantee** that the data was not already read, logged, or exported in an earlier lifecycle step. The best practice is **never putting sensitive data into telemetry at the source**.
- Different handlers may process metadata differently across `onStart`, `onEvent`, and `onStop`; always verify actual output rather than relying solely on the final context state.

## 3. Core API of ObservationFilter

The interface comes from Micrometer:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationFilter;
~~~

Key method:

~~~java
Observation.Context map(Observation.Context context);
~~~

Contract meaning:

1. Receives the current context.
2. Can inspect the name, attributes, or concrete type of the context.
3. Can add/modify/remove key-values or adjust certain metadata.
4. **Returns the context** so the filter/handler chain continues processing.

A minimal filter:

~~~java
import io.micrometer.common.KeyValue;
import io.micrometer.observation.ObservationFilter;

ObservationFilter environmentFilter =
    context -> context.addLowCardinalityKeyValue(
        KeyValue.of("deployment.zone", "zone-a")
    );
~~~

This example only illustrates the API call. In Spring Boot, register the filter as a bean or configure it in `ObservationRegistry`. For static application-wide values like region or environment, first consider Spring Boot's **common key-values** instead of writing a custom filter.

### 3.1. Common Operations on Context

~~~java
// Add or update a finite-value label:
context.addLowCardinalityKeyValue(KeyValue.of("shop.outcome", "SUCCESS"));

// Add a high-cardinality attribute to the context:
context.addHighCardinalityKeyValue(KeyValue.of("workflow.ref", "opaque-id"));

// Remove a label by name:
context.removeHighCardinalityKeyValue("workflow.ref");

// Rename the observation when requirements clearly call for it:
context.setName("shop.checkout");
~~~

These lines are **independent API operations**, not a recommendation to run all of them simultaneously on every observation.

Adding `workflow.ref` as high-cardinality still requires evaluating access control and data security. Even though high-cardinality keys target tracing rather than metrics, never use that as an excuse to put PII, tokens, or secret payloads into telemetry.

### 3.2. Do Not Modify All Observations Unconditionally

An `ObservationFilter` registered on `ObservationRegistry` can apply to **many kinds of observations**: HTTP server, HTTP client, database, messaging, and module observations. If code does:

~~~java
@Bean
ObservationFilter broadFilter() {
    return context -> {
        context.setName("shop.operation"); // Should not be done for all contexts.
        return context;
    };
}
~~~

it can wipe out observation names supplied by other instrumentation and break dashboards, timers, and trace queries.

Instead, define explicit conditions:

- `instanceof ModulithContext` when targeting module entries.
- A **specific context type** when targeting a particular Spring instrumentation.
- An **application-owned observation name** when handling custom observations.
- A clearly defined internal field when reading execution outcomes.

Prefer checking context types over matching display names that may change across versions when the API provides a dedicated type.

## 4. Configuration in Spring Boot and Spring Modulith

Spring Boot automatically registers `ObservationFilter`, `ObservationPredicate`, `GlobalObservationConvention`, and `ObservationHandler` beans with the auto-configured `ObservationRegistry`. Thus, in a Spring Boot app with Micrometer Observation infrastructure, the simplest approach is declaring a bean.

### 4.1. Minimal Dependencies by Need

To use module instrumentation and code referencing `ModulithContext`:

~~~groovy
dependencies {
    // Gradle example; Spring Modulith BOM is already managed in the build.
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'

    // Needed only when Java code directly imports ModulithContext:
    implementation 'org.springframework.modulith:spring-modulith-observability-api'
}
~~~

In Spring Modulith versions separating API and core artifacts, `-api` lets code compile against `ModulithContext`; the Insight starter or `-core` provides runtime instrumentation. Depending on the app, Micrometer/Actuator and tracing exporter configuration are needed to inspect metrics/traces externally. **You do not need `-api` just to create a generic `ObservationFilter` using Micrometer types** if Spring Boot's observability dependencies are already present.

Maven equivalent:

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
        <!-- Default Maven compile scope -->
    </dependency>
</dependencies>
~~~

These snippets assume a **Spring Modulith BOM compatible with your Spring Boot version**. Never mix `-api` and `-core` versions from different releases. If you only want observability without the Modulith Actuator, you can choose `spring-modulith-observability-core` per the matching dependency setup.

### 4.2. Separating Common Tags from Context Filters

If the goal is adding a static value like region or stack to every observation, Spring Boot configuration is usually shorter:

~~~yaml
management:
  observations:
    key-values:
      region: "asia-southeast"
      stack: "shop"
~~~

This configuration produces common key-values for observations as supported by Spring Boot. When a value must be determined **by context type** or is only known at the end of an operation, `ObservationFilter` is the better choice.

## 5. Example 1: Attaching a Tag Only to Module Entry Spans

This case connects directly to Spring Modulith. We want every instrumented call entering an application module to carry `architecture.component=application-module`. HTTP spans and other ordinary observations will remain unmodified.

~~~java
package com.example.shop.observability;

import io.micrometer.common.KeyValue;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithContext;

@Configuration(proxyBeanMethods = false)
public class ModuleObservationFilterConfiguration {

    @Bean
    ObservationFilter moduleObservationFilter() {
        return context -> {

            if (context instanceof ModulithContext) {
                context.addLowCardinalityKeyValue(
                    KeyValue.of("architecture.component", "application-module")
                );
            }

            return context;
        };
    }
}
~~~

### 5.1. Why Check `instanceof ModulithContext`?

`ModulithContext` is a specialized `Observation.Context` for module invocations instrumented by Spring Modulith. Type checking limits the impact:

| Observation Created From | Possible Context Type | Does Example Filter Modify It? |
| --- | --- | --- |
| Call through an application module API | `ModulithContext` | **Yes** |
| HTTP request observed by Spring Web | Spring's HTTP observation context | **No** |
| JDBC/HTTP client instrumentation | Library-specific context | **No** |
| Custom observation `shop.checkout` with default context | Ordinary `Observation.Context` | **No** |

This condition applies to observations with the matching context type above. Never assume every internal method call inside a module is instrumented as a `ModulithContext`; Spring Modulith's instrumentation focuses on **application module API entry points** and framework-supported mechanisms.

### 5.2. Data Before and After the Filter

A Module Entry context might contain:

~~~text
Before:
  module.identifier = inventory
  module.name       = Inventory
  module.invocation-type = bean

After:
  module.identifier = inventory
  module.name       = Inventory
  module.invocation-type = bean
  architecture.component = application-module
~~~

The two states above **illustrate** the context contents when the filter runs. They do not guarantee every backend exports each attribute identically, because handlers/exporters decide what goes into metrics/traces.

### 5.3. What Not to Do in This Filter

Never overwrite `module.identifier` with a fixed value, because it is a vital dimension for distinguishing application modules. If you need to group modules into a broader domain (`commerce` or `backoffice`), add a new finite-value tag such as `architecture.domain` and **define an explicit module mapping rule**.

Never query a database or call external APIs from `map(...)` to compute labels. Filters run on the observation completion path; performing I/O here can increase latency, trigger nested observation loops, or make telemetry depend on external services.

## 6. Example 2: Reading Processing Outcome from Context at Stop Time

The second example illustrates why a filter running **after** application logic produces a result is useful. We create a custom `shop.checkout` observation and store the outcome in the context.

### 6.1. Filter Reading and Normalizing Data

~~~java
package com.example.shop.observability;

import io.micrometer.common.KeyValue;
import io.micrometer.observation.ObservationFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class CheckoutOutcomeFilterConfiguration {

    private static final String OUTCOME_KEY = "shop.checkout.outcome";

    @Bean
    ObservationFilter checkoutOutcomeFilter() {
        return context -> {

            if (!"shop.checkout".equals(context.getName())) {
                return context;
            }

            Object raw = context.get(OUTCOME_KEY);
            String outcome = (raw instanceof String value)
                ? switch (value) {
                    case "SUCCESS" -> "SUCCESS";
                    case "REJECTED" -> "REJECTED";
                    case "FAILED" -> "FAILED";
                    default -> "OTHER";
                }
                : "UNKNOWN";

            context.addLowCardinalityKeyValue(
                KeyValue.of("shop.outcome", outcome)
            );

            return context;
        };
    }
}
~~~

This function produces at most **5 values** for `shop.outcome`: `SUCCESS`, `REJECTED`, `FAILED`, `OTHER`, `UNKNOWN`. This is a finite set suitable for metric tags; the outcome value contains no order IDs.

**Note:** the filter receives the `Observation.Context` of an application-owned observation; it cannot magically deduce transaction state. Whoever creates the observation must also write data to the context at the right time.

### 6.2. Business Code Placing Outcome onto Context

~~~java
package com.example.shop.orders;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final ObservationRegistry registry;

    public CheckoutService(ObservationRegistry registry) {
        this.registry = registry;
    }

    public void checkout() {
        Observation observation =
            Observation.createNotStarted("shop.checkout", registry);

        observation.observe(() -> {
            try {
                // Illustrative: replace with real checkout logic.
                validateAndSubmitOrder();
                observation.getContext()
                    .put("shop.checkout.outcome", "SUCCESS");
            } catch (IllegalArgumentException rejected) {
                observation.getContext()
                    .put("shop.checkout.outcome", "REJECTED");
                throw rejected;
            } catch (RuntimeException failed) {
                observation.getContext()
                    .put("shop.checkout.outcome", "FAILED");
                throw failed;
            }
        });
    }

    private void validateAndSubmitOrder() {
        // Project business implementation; intentionally omitted in example.
    }
}
~~~

`observe(Runnable)` is used by Micrometer to wrap a block of logic and manage the observation lifecycle. In the example, `ObservationFilter` reads the outcome placed into the context when the observation reaches `stop()`.

The `catch` branches merely illustrate application-layer error classification. In practice, `IllegalArgumentException` does not automatically mean "order rejected" in every domain; replace it with your application's specific exceptions/decisions. An outer transaction may still roll back after the method returns, so `SUCCESS` in the example **only represents the result of the instrumented segment**, not a guarantee that the entire business transaction committed.

### 6.3. Why Not Put an ID into a Low-Cardinality Tag?

A learner might be tempted to write:

~~~java
context.addLowCardinalityKeyValue(
    KeyValue.of("order.id", orderId.toString())
);
~~~

**Do not do this:** every `orderId` can become a separate label combination in the meter backend, sharply increasing cardinality and cost. To trace a specific order, use structured logs or trace attributes in line with data policies. There is no need to put business IDs into every metric.

### 6.4. What If the Outcome Is Known Before Starting?

When a value is known up front and belongs to the definition of an observation type, passing it directly via `Observation.lowCardinalityKeyValue(...)` or using `ObservationConvention` is often simpler. Filters are especially useful for handling **end-of-lifecycle metadata** or applying cross-cutting rules across multiple instrumentation points sharing a context type.

## 7. Adding, Removing, and Modifying Key-Values Without Breaking Original Metadata

`ObservationFilter` can manipulate the context, yet a single change can affect both metrics and traces.

| Operation | Example | What to Consider |
| --- | --- | --- |
| **Add low-cardinality** | `component=application-module` | Will it increase series count? Does it collide with an existing key? |
| **Add high-cardinality** | `internal.reference=...` | Is a trace attribute genuinely needed? Does it contain PII or secrets? |
| **Remove low-cardinality** | Drop a deprecated tag | Will it break old dashboards, alerts, or recording rules? |
| **Remove high-cardinality** | Strip a field that should not be exported | Only takes effect in the filter phase; cannot guarantee it was not read earlier. |
| **Rename** | `context.setName(...)` | Will it change timer/observation series names? Did any handler already use the old name? |
| **Modify custom map data** | `context.put(...)` | Does another component expect the previous value/type? |

### 7.1. Example of Removing a High-Cardinality Key

~~~java
@Bean
ObservationFilter removeForbiddenAttribute() {
    return context -> {
        if (context instanceof ModulithContext) {
            context.removeHighCardinalityKeyValue("customer.email");
        }
        return context;
    };
}
~~~

This is an **extra defensive measure**, not an absolute data-redaction guarantee. Because filters run at stop, a handler may already have read the context in `onStart`, or another pipeline may have recorded data before the filter removed it. It is far better to prevent `customer.email` from entering telemetry at the source.

### 7.2. Avoiding Collisions with Spring Modulith Keys

Spring Modulith supplies keys such as:

- `module.identifier`;
- `module.name`;
- `module.invocation-type`;
- `module.method`.

Never arbitrarily reassign these keys with different meanings, as they form the contract for identifying module entry spans. When adding custom labels, use a separate namespace such as `architecture.component` or `shop.outcome`.

If multiple filters write to the same key, the outcome can depend on **filter ordering** and how the context/handler handles keys. Centralize tagging policy for an observation in one place with clear ownership and test the final output with all components registered, rather than assuming one filter always runs before another.

### 7.3. "Modifying Context" Does Not Mean "Modifying Business Outcomes"

`Observation.Context` is data for observability. Changing `shop.outcome` on it does not alter saved order status, payment records, or stock reservations. If you spot a broken business invariant, fix the transaction or workflow logic—never tweak an observation tag to make a dashboard look successful.

## 8. ObservationFilter vs. Convention, Predicate, and Handler

These are four extension points that are frequently confused:

| Requirement | Suitable Extension Point | Reason |
| --- | --- | --- |
| Change default name/key-values for an **observation type** with a known context | `ObservationConvention` | Expresses naming and metadata rules by context type. |
| With Spring Modulith, customize name and key-values of module entry observations | `ModulithObservationConvention` | Dedicated SPI for `ModulithContext`; easier to preserve the module span contract. |
| Exclude an observation from observability at creation time | `ObservationPredicate` | Decides whether the observation is a no-op; filters do not do this. |
| Add/modify/remove metadata when an observation ends | `ObservationFilter` | Post-processing of mutable context before `onStop`. |
| Emit/integrate metrics, tracing, or logs from lifecycle events | `ObservationHandler` | Handles `onStart`, `onStop`, `onError`, and supported callbacks. |
| Create dedicated counters per Modulith domain event | `ModulithEventMetricsCustomizer` | Event counter extension point, not a module span filter. |
| Propagate trace/baggage across executors, async listeners, or brokers | Corresponding context propagation/instrumentation | Filters only mutate the current context at stop; they do not transport traces across threads. |

### 8.1. Why Not Always Choose ObservationFilter?

If the requirement is "every module entry span must be named `shop.module.entry` instead of the default name," `ModulithObservationConvention` usually expresses that intent more clearly because conventions specialize in naming and metadata for that observation type.

A filter makes sense when:

- you need to **post-process** information only available at the end of an operation;
- you want to add a stable label based on context type;
- you want to apply defensive/normalization policies to contexts of selected observations;
- you own a custom observation and want to convert state stored in its context into a label at stop time.

A filter **does not replace** a full convention when you need to control an observation type's name and keys across its entire lifecycle.

### 8.2. Do Not Confuse with HTTP Servlet Filters

`ObservationFilter` is not `jakarta.servlet.Filter`, `OncePerRequestFilter`, or Spring WebFlux `WebFilter`. It does not receive an `HttpServletRequest` to allow or block requests, and it does not modify HTTP response bodies. It only receives **`Observation.Context`** for observability.

## 9. Relationship with Spring Modulith and Context Propagation

Spring Modulith creates observations at module API entry points instrumented by the framework. When Micrometer Tracing is enabled, these observations can become spans visualizing processing flow across modules.

In Spring Modulith's Javadoc, the helper class `ModuleIdentifierPassingObservationFilter` is described as responsible for **passing the module identifier key from a parent observation to child observations**. This is an example of the framework itself using a filter as part of its metadata pipeline.

**Version note:** Some Spring Modulith lines use the name `ModulePassingObservationFilter`; others use `ModuleIdentifierPassingObservationFilter`. Classes in `support` packages are framework implementation internals; do not manually create beans or depend directly on internal implementations just to get default behavior. Check the exact Javadoc for the release you are using.

### 9.1. "Passing Module Identifier" vs. "Propagating Trace Context"

Two similarly named concepts with different scopes:

| Concept | Related Data | Goal |
| --- | --- | --- |
| **Module identifier passing/filter** | Metadata keys like `module.identifier` across related `Observation.Context` instances. | Retain module information in selected observations via framework mechanisms. |
| **Trace context propagation** | Trace/span context, baggage, and linkage needed across execution boundaries. | Maintain correlation across work spanning threads/executors/messages. |
| **Business correlation** | `orderId`, `eventId`, idempotency key. | Link business state and processing across retries/time. |

A filter running at stop **cannot guarantee** that an `@Async` listener running on another thread receives the right trace context. For executors, Spring Boot/Spring Framework provide suitable context propagation support—for example, using `ContextPropagatingTaskDecorator` on required executors and checking version compatibility. For message brokers or inter-process communication, protocol-specific instrumentation and carrier propagation are needed.

### 9.2. Cases a Filter Cannot Fix on Its Own

- Listener runs in a different trace because context was not passed across the executor.
- Event was published, yet the message was lost in the broker or the listener was never invoked.
- Transaction rolled back after a span reported no error.
- An event was processed twice due to missing idempotency.
- Dashboard lacks spans because sampling or exporter settings are wrong.

These issues must be investigated at the right layer: threading/messaging, event registry, transactions, metrics, exporters, or backends. Adding another tag in `ObservationFilter` will not fix the root cause.

## 10. Verifying Filters in an Application

### 10.1. Level 1: Bean and Registry

In Spring Boot with observability auto-configuration, an `ObservationFilter` bean is registered with `ObservationRegistry`. Start by checking:

1. Does the application have Micrometer Observation infrastructure?
2. Is the filter bean included via component scan or `@Import` configuration?
3. If the filter uses `instanceof ModulithContext`, is `spring-modulith-observability-api` on the compile classpath?
4. Does runtime include core/starter to generate module observations?
5. Is the filter being invoked with the **expected context type**?

With Gradle, common classpath inspection commands:

~~~bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
~~~

In PowerShell on Windows, you can run `gradlew.bat` if the wrapper is generated for Windows. These commands only verify dependencies—they **do not prove** the filter ran against a real module observation.

### 10.2. Level 2: Checking Context Directly at End of Lifecycle

A simple way to test filter logic independently of Spring Modulith is creating an `ObservationRegistry` and an application-owned observation name.

**Testing idea:**

~~~java
// Java pseudocode: focus is behavior, not a complete test suite.
ObservationRegistry registry = ObservationRegistry.create();
registry.observationConfig()
    .observationFilter(context -> {
        if ("shop.example".equals(context.getName())) {
            context.addLowCardinalityKeyValue(
                KeyValue.of("test.marker", "present")
            );
        }
        return context;
    });

Observation observation =
    Observation.createNotStarted("shop.example", registry);

// In a full integration test, register an appropriate ObservationHandler
// to activate/observe the lifecycle and actually trigger stop.
observation.start();
observation.stop();

// After stop: verify whether observation.getContext()
// contains the low-cardinality key "test.marker".
~~~

The snippet above is explicitly **test-guiding pseudocode**: in a real test, configure appropriate handlers/registries, use assertions, and verify callbacks executed. Never infer from an isolated filter snippet that metrics or spans were exported.

### 10.3. Level 3: Testing a Real Module Entry

A useful integration scenario:

1. From `orders`, call a **Spring bean belonging to the API** of `inventory`, e.g., `InventoryFacade.reserve(...)`.
2. Ensure Modulith observability instrumentation is enabled.
3. Locate the module entry observation/span for `inventory`.
4. Verify default metadata (`module.identifier`, `module.invocation-type`) is still present.
5. Check that the new `architecture.component=application-module` label was added by the filter.
6. Call an HTTP route that does not pass through an instrumented module API and confirm that this label was not applied to the HTTP observation just because the filter is global.
7. If verifying a trace backend, check that bridge/exporter and sampling are properly configured.

This verifies **filter scope**, not merely that Spring registered the bean.

### 10.4. Level 4: Checking Metrics/Traces Through Infrastructure

For Spring Boot Actuator, enable the metrics endpoint in an authorized environment:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics
~~~

Then inspect the metric list:

~~~bash
curl --fail-with-body --silent --show-error \
  http://localhost:8080/actuator/metrics
~~~

To view traces, you need a Micrometer tracing bridge and exporter to Zipkin/Tempo/Jaeger or an equivalent backend. **Actuator metrics is not an API returning all Spring Modulith spans.** Meter/span names and whether low-cardinality keys become metric labels must be verified in your active registry/backend.

### 10.5. Useful Verification Criteria

| Criterion | Expectation |
| --- | --- |
| Filter registered by Spring | `ObservationFilter` bean exists and is applied by the registry. |
| Correct context type | `ModulithContext` is modified; unrelated HTTP/DB contexts are untouched. |
| Framework keys preserved | `module.identifier`, `module.name` retain their meaning. |
| Bounded tag cardinality | `architecture.component` has only a few values; `shop.outcome` belongs to an enum-like set. |
| Lifecycle timing correctness | Outcome is read from data present when the observation stops. |
| Useful output | Meters/traces include expected metadata **if supported by handler/exporter**. |
| Business logic unaffected | Filter is never used to decide payment, order, or inventory outcomes. |

## 11. Common Pitfalls

### 11.1. Filter Never Runs

**Symptom:** added the bean, yet `map(...)` callbacks are never invoked.

**Check:** is the bean in the Spring context; was the observation created with the right registry; did `stop()` actually run; is instrumentation using a different registry; was the observation a no-op or excluded by a predicate?

Do not fix this by declaring duplicate filters across multiple configurations. Trace the **registry and lifecycle**.

### 11.2. Filter Runs, Yet Backend Lacks the New Label

The filter may have modified the context at stop, while a handler/backend read other metadata or already decided part of the data at start. Or the export pipeline is unconfigured, sampling dropped data, or tag names changed during format conversion.

**How to investigate:** inspect the context right after stop; next check the Micrometer registry/handler, and finally the exporter and dashboard. **Never assume a key in the context automatically becomes a metric label on every backend.**

### 11.3. All Metrics and Traces Have the Same Name

Usually caused by a filter calling `context.setName(...)` for every context. This is a global change that breaks classification of HTTP/database/module observations. Only rename after identifying the exact context and establishing a telemetry contract requirement.

### 11.4. Sudden Spike in Metric Cardinality

Commonly caused by putting `orderId`, `userId`, raw URLs, or exception messages into **low-cardinality key-values**.

**Fix:** normalize into a finite state set such as `SUCCESS/REJECTED/FAILED/OTHER`. Never treat high-cardinality as an automatically safe place for sensitive data; enforce data policies at the source.

### 11.5. Filter Attempts to Strip Sensitive Info, Yet Old Traces Still Have It

Filters run before `onStop`, so they cannot retract telemetry recorded earlier. Fix where data is created/added to the observation, configure handlers/exporters to protect sensitive info, and follow organizational retention/remediation procedures for stored data.

### 11.6. Tracing Breaks at Asynchronous Listeners

A filter adding metadata does not mean trace context crosses threads. Check the executor, context propagation setup, message instrumentation, and sampling. Never "fix" it by adding `traceId` as a low-cardinality tag—`traceId` is nearly unique and is not how propagation works.

### 11.7. Two Filters Overwrite the Same Tag

If multiple filters or conventions write `shop.outcome` with different meanings, metrics become inconsistent. Establish a **single owner for each label**, divide responsibilities, and write integration tests with all components registered. Avoid relying on undocumented ordering.

## 12. Real-World Scenario: Identifying Module Entries in a Tracing Dashboard

**Goal:** the operations team wants to distinguish spans at module boundaries from HTTP spans to verify runtime architecture.

**Appropriate solution:**

- Spring Modulith instruments module APIs.
- A filter checks `context instanceof ModulithContext` and adds `architecture.component=application-module`.
- The tracing pipeline preserves the attribute if supported by the handler/exporter.
- The dashboard filters module entry spans using the new label and groups by `module.identifier` or `module.invocation-type`.

**Evidence to inspect:**

- The `orders → inventory` flow has a module span with `module.identifier=inventory`.
- The span is classified with `architecture.component=application-module`.
- HTTP/DB spans do not automatically carry that label solely because of the filter.
- When `orders` publishes an event invoking a `payments` listener, the module span carries the corresponding `module.invocation-type`.
- If an async listener is not in the same trace, check propagation; never manually reassign trace IDs.

**Limitation:** traces and module labels help reveal runtime interactions, not prove that every module dependency is valid or that a business operation committed. Verify structure with Spring Modulith module verification/module graph; verify business correctness with state machines, transactions, tests, and reconciliation.

## 13. Pre-Production Checklist for ObservationFilter

- [ ] Clearly identified which observations need modification: module entry, HTTP, custom observation, or all?
- [ ] Chose `ObservationFilter` because stop-phase post-processing is needed, not just routine renaming?
- [ ] Scoped strictly by context type or application-owned observation name?
- [ ] Micrometer Observation/ObservationRegistry infrastructure is present and the filter bean is registered?
- [ ] If referencing `ModulithContext` in code, API artifact is on compile scope and runtime instrumentation is present?
- [ ] Avoided accidentally overwriting critical keys like `module.identifier` or framework metric names?
- [ ] Low-cardinality keys have an allowlist and bounded value count?
- [ ] No user data, unique IDs, or secrets placed into telemetry?
- [ ] Understood that filters run at stop and cannot alter earlier handler decisions?
- [ ] Verified context after stop in tests?
- [ ] Verified handlers/exporters/backends receive metadata as expected?
- [ ] Tested error, no-op, unstopped, and predicate-excluded observation cases?
- [ ] Handled context propagation across async threads/messages separately?
- [ ] Checked dashboards/alerts after changing names or tags?
- [ ] Assigned ownership and documented the meaning of every new key?

## 14. Practice Exercises

1. **Lifecycle:** Does `ObservationFilter.map(...)` run before or after `ObservationHandler.onStart(...)`? Why does this limit renaming a span that has already been created?
2. **Write a filter:** Create a bean that adds `architecture.domain=commerce` only to `ModulithContext`, leaving HTTP contexts untouched.
3. **Cardinality:** An engineer adds `orderId` to low-cardinality keys inside a filter. Explain the impact on time series count and propose an alternative label.
4. **Late outcome:** Design a custom observation `shop.refund`, put `SUCCESS/FAILED` into the context, and use a filter to produce `refund.outcome` at stop.
5. **Security:** Why does removing `customer.email` from high-cardinality keys at stop not guarantee that telemetry never contained the email?
6. **API comparison:** To change the default name and key set of module entry spans, why might `ModulithObservationConvention` fit better than a filter?
7. **Distributed flow:** A listener running via `@Async` splits the trace. Is using `ObservationFilter` enough to solve this? List the tools to inspect.
8. **Testing:** The filter is invoked, yet the dashboard lacks the new label. Trace the pipeline in order: context → handler → registry → exporter → backend.
9. **Reviewer role:** A pull request adds a global filter calling `context.setName("operation")` on every observation. What changes will you request?
10. **Architecture:** A module entry span has all the right tags, yet an order was still charged twice. Where will you look for business evidence?

## 15. Summary

`ObservationFilter` is Micrometer's extension point for **transforming `Observation.Context` during the observation stop phase**, right before `ObservationHandler.onStop(...)`. In a Spring Boot application using Spring Modulith, filters are especially helpful for conditionally enriching **Module Entry Spans** or turning end-of-work state into clear, bounded labels.

Choosing the right extension point keeps observability easy to reason about:

- **`ModulithObservationConvention`:** defines names and key-values for the module observation type.
- **`ObservationFilter`:** post-processes context at stop.
- **`ObservationPredicate`:** decides whether to create an observation or a no-op.
- **`ObservationHandler`:** turns lifecycle events into metrics/traces/logs.
- **Context propagation:** carries trace context across thread/process boundaries, a separate concern.

Control cardinality, avoid altering framework-defined keys, and verify results in both the context and the backend. The module graph, Actuator, event metrics, and tracing work together to verify modular architecture at runtime, while business correctness relies on tests, storage constraints, idempotency, and reconciliation.

### References

1. [Micrometer — Observation Components: Context, Filter, Predicate, and lifecycle](https://docs.micrometer.io/micrometer/reference/observation/components.html).
2. [Micrometer — Observation Introduction: building blocks](https://docs.micrometer.io/micrometer/reference/observation/introduction.html).
3. [Spring Boot — Observability: registering ObservationFilter beans, common key-values, and context propagation](https://docs.spring.io/spring-boot/reference/actuator/observability.html).
4. [Spring Framework — Observability Support: ObservationFilter and specialized contexts](https://docs.spring.io/spring-framework/reference/integration/observability.html).
5. [Spring Modulith — Production-ready Features: observing application modules](https://docs.spring.io/spring-modulith/reference/production-ready.html).
6. [Spring Modulith Javadoc — ModulithContext](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithContext.html).
7. [Spring Modulith Javadoc — ModuleIdentifierPassingObservationFilter and supporting classes](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/support/package-summary.html).
