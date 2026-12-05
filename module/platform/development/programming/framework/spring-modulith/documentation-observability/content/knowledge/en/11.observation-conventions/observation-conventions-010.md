# Testing Conventions Across Both Metrics and Traces

> **Chapter:** Observation convention  
> **Scope:** Verifying how `ModulithObservationConvention` defines the names and metadata of module observations when turned into Micrometer metrics and distributed tracing in a Spring Boot application.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the roles of `ObservationConvention`, `ModulithObservationConvention`, `ModulithContext`, and `ObservationRegistry`.
2. Distinguish **observation names used for meters**, **contextual names used for spans**, **low-cardinality key-values**, and **high-cardinality key-values**.
3. Register a `ModulithObservationConvention` as a Spring bean, preserve default behavior, and append a stable tag.
4. Verify a convention's effect on **two independent outputs**: Actuator/Micrometer Timers and traces/spans in a tracing system.
5. Recognize differences caused by handler config, sampling, exporters, context propagation, how modules are instrumented, and library versions.
6. Design controlled checks that avoid confusing "has metrics" with "has traces," or mistaking an event publication counter for a module entry Timer.

## 2. One Convention, Multiple Data Output Paths

Spring Modulith can observe calls entering Spring components belonging to **an application module's API**. These operations are represented as Micrometer `Observation`s. `ModulithObservationConvention` governs how the observation and key-values tied to `ModulithContext` are named.

Example where an order-creation request calls the `payments` module:

~~~mermaid
flowchart LR
    Request["HTTP POST /orders"] --> Orders["orders.placeOrder()"]
    Orders --> Payment["payments.authorize()"]
    Payment --> Interceptor["Spring Modulith module-entry interceptor"]
    Interceptor --> Convention["ModulithObservationConvention<br/>name / contextual name / key-values"]
    Convention --> Obs["Micrometer Observation"]
    Obs --> MetricHandler["Metrics handler"]
    Obs --> TraceHandler["Tracing handler"]
    MetricHandler --> Timer["Timer by observation name<br/>low-cardinality tags"]
    TraceHandler --> Span["Span / trace<br/>low + high-cardinality attributes"]
~~~

**The convention does not emit metrics or traces on its own.** It defines the name and metadata for the operation; handlers/registries decide whether data becomes a meter or a span, and exporters decide whether data reaches a backend.

Two checks must be carried out independently:

| Output | Inspection tool | What to look for |
| --- | --- | --- |
| **Metrics** | `MeterRegistry`, `GET /actuator/metrics/{name}`, or Prometheus | Operation Timer, COUNT/duration, and **low-cardinality tags** |
| **Traces** | Tracing backend such as Tempo, Jaeger, or Zipkin | Module entry span, readable name, **low- and high-cardinality attributes**, trace/parent context |

A convention change is considered fully verified only when you have identified **the right instrumented observation** and observed the expected outputs across **both corresponding paths**.

## 3. Concepts to Align

| Concept | Responsibility | Distinct from |
| --- | --- | --- |
| `Observation` | Operation with start, scope, and stop lifecycle; holds context/key-values | Not synonymous with an exported span |
| `Observation.Context` | Stores internal metadata for conventions/handlers to use | Not every value in context becomes a tag |
| `ObservationConvention<T>` | Supplies name, contextual name, and low/high-cardinality values per context type | Not a tracing exporter |
| `ModulithObservationConvention` | Spring Modulith's specialized convention for `ModulithContext` | Not a convention for all HTTP/JDBC observations |
| `ObservationRegistry` | Holds handlers, conventions, filters/predicates; manages lifecycle dispatch | Does not replace `MeterRegistry` |
| `MeterRegistry` | Stores/publishes meters (Timer, Counter, Gauge...) | Does not record individual spans |
| Tracing handler + `Tracer` | Converts observations into spans carrying trace context | Does not create publication counters |
| `Module graph` / Actuator `modulith` | Detected module/dependency model | Does not prove an operation ran |

In Spring Modulith, `ModulithObservationConvention` is an interface extending `ObservationConvention<ModulithContext>`. Four aspects you commonly inspect:

~~~java
// Illustrative signatures from the interface contract,
// not code to copy to define a new interface.
String getName();
String getContextualName(ModulithContext context);
KeyValues getLowCardinalityKeyValues(ModulithContext context);
KeyValues getHighCardinalityKeyValues(ModulithContext context);
~~~

In addition, `supportsContext(Observation.Context context)` determines whether the convention applies to a given context. The specialized Spring Modulith interface already provides default implementations for these methods.

## 4. Observation Name and Span Name Can Differ

Do not confuse the two naming mechanisms:

- `getName()`: stable operation name, typically the **meter name** when a metrics handler creates a Timer. This value must stay stable so dashboards can aggregate across runs.
- `getContextualName(context)`: human-readable name reflecting the specific operation context; tracing handlers can use it as the **span name**. Depending on version and handler, actual span names may undergo further normalization.

Conceptual example:

~~~text
Observation name: "module.invocations"     → Timer /actuator/metrics/module.invocations
Contextual name:  "Payments > authorize"   → meaningful span name in trace UI
~~~

`module.invocations` is the default value defined in `ModulithContext.DEFAULT_CONVENTION_NAME` in current Spring Modulith releases. The contextual name here **merely illustrates** readability, without guaranteeing the exact string in every app.

An observation name like `module.invocations.orders.ORD-123` is dangerous: it creates a different meter name per order. Keep the name stable, use **low-cardinality tags** for required grouping dimensions, and use **high-cardinality values** for detailed trace context when safe.

## 5. Where Do Low Cardinality and High Cardinality Go?

Micrometer separates the two kinds of key-values for different statistical purposes:

| Metadata kind | Example | Metrics handler | Tracing handler |
| --- | --- | --- | --- |
| **Low cardinality** | `module.identifier=payments`, `module.name=Payments`, `deployment.tier=lab` | Can become meter tags to group Timers | Can become span attributes |
| **High cardinality** | `operation.reference=ref-7f3...` | Excluded from meter tags by default mechanism | Can become span attributes |
| Context property not converted to key-value | Bean reference, method invocation object | Not exported automatically | Not exported automatically |

**Cardinality** is the number of label value combinations. A `module.invocations` meter with 6 modules × 2 deployment tiers × 5 invocation types can already yield many time series; adding per-order IDs can multiply series by transaction count.

For module entry spans, Spring Modulith documentation notes these keys:

| Key | Meaning |
| --- | --- |
| `module.identifier` | Application module identifier |
| `module.name` | Display module name |
| `module.method` | Method executed at the module entry point |
| `module.invocation-type` | For example `bean` or `event listener` |

These keys are documented for **module entry spans**. Do not assume all four are **low-cardinality metric tags**. Check `ModulithContext.getLowCardinalityValues()`, `getHighCardinalityValues()`, and live responses from your app version, because conventions and handlers decide which channel receives each key.

**Do not include sensitive data** in either tag group. High cardinality only means unsuitable for metric aggregation; it does not permit freely sending customer info, card numbers, or tokens to a trace backend.

## 6. Default Observation Data from `ModulithContext`

Spring Modulith provides `DefaultModulithObservationConvention.INSTANCE` in package:

~~~java
import org.springframework.modulith.observability.support.DefaultModulithObservationConvention;
~~~

According to the reference guide, the default convention forwards calls to `ModulithContext`. This context is bound to an **ObservedModule**, a **MethodInvocation**, and the runtime environment, and exposes APIs to retrieve:

~~~java
context.getLowCardinalityValues();
context.getHighCardinalityValues();
context.getContextualName();
context.getModule();
context.getInvocation();
~~~

Therefore, a custom convention should **preserve default metadata** unless you intentionally change the measurement contract. Returning a brand-new `KeyValues` set while forgetting to merge prior values can drop `module.identifier` or other keys relied upon by dashboards and traces.

### 6.1. When Do You Truly Need a Custom Convention?

Some reasonable scenarios:

1. Wanting to add a **bounded** label like `deployment.tier=lab/staging/production` specifically for module entry observations to correlate across metrics and traces.
2. Wanting to standardize span display names according to a defined rule, such as grouping certain module invocation types.
3. Wanting to record extra low/high-cardinality values derived from **normalized** module metadata meeting security requirements.

If you only want to attach `environment` to **all metrics**, consider Spring Boot's `management.metrics.tags.*`; that option does not automatically add span attributes. If you only want to enrich **the counter of a domain event type**, use `ModulithEventMetricsCustomizer`. Picking the right extension point narrows the blast radius and makes verification easier.

## 7. Example: Adding One Low-Cardinality Tag to Both Paths

Suppose we need to verify that module entry observations in a learning environment carry `deployment.tier=lab`. This label has a very small value set and contains no personal data.

To avoid losing built-in metadata, we **delegate** to the default convention:

~~~java
// src/main/java/com/example/shop/observability/ShopModulithObservationConvention.java
package com.example.shop.observability;

import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;
import io.micrometer.observation.Observation;
import org.springframework.modulith.observability.ModulithContext;
import org.springframework.modulith.observability.ModulithObservationConvention;
import org.springframework.modulith.observability.support.DefaultModulithObservationConvention;

public final class ShopModulithObservationConvention
        implements ModulithObservationConvention {

    private final ModulithObservationConvention delegate =
            DefaultModulithObservationConvention.INSTANCE;

    @Override
    public String getName() {
        return delegate.getName();
    }

    @Override
    public String getContextualName(ModulithContext context) {
        return delegate.getContextualName(context);
    }

    @Override
    public KeyValues getLowCardinalityKeyValues(ModulithContext context) {
        return delegate.getLowCardinalityKeyValues(context)
                .and(KeyValue.of("deployment.tier", "lab"));
    }

    @Override
    public KeyValues getHighCardinalityKeyValues(ModulithContext context) {
        return delegate.getHighCardinalityKeyValues(context);
    }

    @Override
    public boolean supportsContext(Observation.Context context) {
        return delegate.supportsContext(context);
    }
}
~~~

We keep the default `getName()`, `getContextualName(...)`, high-cardinality keys, and `supportsContext(...)` logic; we only **append** one low-cardinality key to the default values.

**Do not implement `getLowCardinalityKeyValues(...)` as `KeyValues.of("deployment.tier", "lab")` alone** if your goal is adding a label: that can overwrite all module low-cardinality keys. If you later truly want to replace them, update dashboards/tracing queries and corresponding integration tests.

This code matches current Spring Modulith APIs that provide `ModulithObservationConvention` and `DefaultModulithObservationConvention.INSTANCE`; verify exact classes/packages against your project's BOM/version when compiling.

### 7.1. Registering via a Spring Bean

~~~java
// src/main/java/com/example/shop/observability/ObservabilityConfiguration.java
package com.example.shop.observability;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithObservationConvention;

@Configuration(proxyBeanMethods = false)
public class ObservabilityConfiguration {

    @Bean
    ModulithObservationConvention modulithObservationConvention() {
        return new ShopModulithObservationConvention();
    }
}
~~~

Place the configuration inside `@SpringBootApplication`'s component scan scope or import it explicitly. Spring Modulith can locate the bean by type `ModulithObservationConvention`; you do not need to call convention methods manually in business code.

**Operational notes:**

- If multiple `ModulithObservationConvention` beans exist, bean selection may be ambiguous or configuration-dependent; to keep tests clear, register only the intended customizer.
- The bean must reside in the **runtime ApplicationContext**. Configuration living only in `src/test/java` does not apply to deployed builds.
- Ensure **Modulith runtime observability** is enabled; declaring a convention bean alone does not automatically instrument application modules.
- `deployment.tier` in the example is hardcoded strictly for learning. Production should read from controlled config normalized to a bounded set, avoiding request IDs here.

## 8. Dependencies and Test Infrastructure

With current Spring Modulith releases, you can use the Insight starter to provide the module Actuator and observability:

~~~xml
<!-- pom.xml; versions managed by a compatible BOM -->
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-insight</artifactId>
    <scope>runtime</scope>
</dependency>
~~~

Because the example Java source **imports** `ModulithObservationConvention` and `ModulithContext`, the API artifact is required on the **compile classpath**:

~~~xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-observability-api</artifactId>
</dependency>
~~~

If the project only needs observability and wants to assemble Actuator manually, runtime can use `spring-modulith-observability-core` alongside a suitable `spring-boot-starter-actuator`. Do not declare core redundantly alongside what the Insight starter already pulls in without a specific reason.

An illustrative Gradle version:

~~~groovy
dependencies {
    implementation "org.springframework.modulith:spring-modulith-observability-api"
    runtimeOnly "org.springframework.modulith:spring-modulith-starter-insight"
}
~~~

### 8.1. Metrics Part

Allow querying Actuator Metrics in a learning environment:

~~~yaml
# application-lab.yml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,modulith"
~~~

`/actuator/metrics` displays meters managed by Micrometer. `/actuator/modulith` describes module structure and is **not** an endpoint containing traces or Timers. Paths depend on the actual management port and base path; if Spring Security is enabled, grant read permissions accordingly.

### 8.2. Tracing Part

To see spans in a backend, you need a **tracing bridge/handler**, **exporter/transport**, **collector**, and config matching the Spring Boot version you run. Simply adding the Insight starter or `management.tracing.sampling.probability` will not produce a trace UI on its own.

In a test profile, you can use:

~~~yaml
management:
  tracing:
    sampling:
      probability: 1.0
~~~

A 100% rate makes inspecting small operations easy; production must account for traffic, cost, retention, and security. Between Spring Boot 3.x and 4.x, exporter/tracing dependency sets are organized differently; follow the reference guide for your exact major version rather than copying an incompatible config.

## 9. Creating a Business Flow with a Module Entry

Suppose the app has two modules `orders` and `payments`. Public API class of the `payments` module:

~~~java
// com/example/shop/payments/PaymentApi.java
package com.example.shop.payments;

import org.springframework.stereotype.Service;

@Service
public class PaymentApi {

    public void authorize(String orderId) {
        // Simulated operation; does not call a real payment gateway.
    }
}
~~~

The `orders` module uses this Spring bean:

~~~java
// com/example/shop/orders/OrderService.java
package com.example.shop.orders;

import com.example.shop.payments.PaymentApi;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final PaymentApi paymentApi;

    public OrderService(PaymentApi paymentApi) {
        this.paymentApi = paymentApi;
    }

    public void placeOrder(String orderId) {
        paymentApi.authorize(orderId);
    }
}
~~~

When `PaymentApi` is recognized by Spring Modulith as **the `payments` module's API** and the method is called through an instrumented Spring bean/proxy, a module entry observation can be created. Only then does the custom convention get a chance to append `deployment.tier=lab`.

Certain calls **do not create a module entry observation** as you might expect:

- Plain Java helpers instantiated manually via `new`, not managed by Spring.
- Calls like `this.someMethod()` staying within the same object and bypassing proxies.
- Classes inside implementation packages that are not instrumented module API entry points.
- Bean/module detection customized only in tests and absent from runtime artifacts.
- Event listeners running asynchronously or outside the corresponding instrumentation path.

Missing spans in these cases is not sufficient to conclude the convention is broken. Verify instrumentation points and observation lifecycle first.

## 10. First Check: Metrics

### 10.1. Querying the Meter After Running Business Logic

After calling `OrderService.placeOrder("demo-order")` from a real entry point, try:

~~~bash
curl -i http://localhost:8080/actuator/metrics
curl -i http://localhost:8080/actuator/metrics/module.invocations
~~~

`module.invocations` is the default observation name defined by current Spring Modulith releases. If you changed `getName()`, query **your actual name**. If the meter does not exist, verify first whether module entries are instrumented and a metrics handler is enabled.

A **simulated response to illustrate structure**:

~~~json
{
  "name": "module.invocations",
  "measurements": [
    {"statistic": "COUNT", "value": 3.0},
    {"statistic": "TOTAL_TIME", "value": 0.015},
    {"statistic": "MAX", "value": 0.009}
  ],
  "availableTags": [
    {"tag": "module.identifier", "values": ["payments", "orders"]},
    {"tag": "deployment.tier", "values": ["lab"]}
  ]
}
~~~

This response **is not live measurements from a running project**. Other tags, timings, and call counts depend on instrumentation and versions. What to check is the presence of `deployment.tier=lab` on the meter with the right observation name; do not treat `COUNT=3` in the example as a requirement for every test run.

### 10.2. Filtering by the Added Convention Tag

~~~bash
curl -i "http://localhost:8080/actuator/metrics/module.invocations?tag=deployment.tier:lab"
~~~

If the module API exposes `module.identifier` among low-cardinality tags:

~~~bash
curl -i "http://localhost:8080/actuator/metrics/module.invocations?tag=deployment.tier:lab&tag=module.identifier:payments"
~~~

Both `tag=...` parameters combine to narrow results. Filter only by keys and values actually listed in the meter's `availableTags`. If the tag is missing:

1. Check whether this is indeed the Timer created by a **module entry observation**.
2. Check whether the custom convention bean made it into the ApplicationContext.
3. Check whether `getLowCardinalityKeyValues(...)` calls the delegate and appends the tag.
4. Check whether a `MeterRegistry`/metrics handler is active and the observation has stopped.
5. Check whether you are querying the right instance, profile, and deployment version.

### 10.3. Do Not Confuse with Event Counters

Spring Modulith also records event publication counters:

~~~text
module.events.published
module.events.published.$moduleIdentifier.$simpleEventTypeName
~~~

They are designed to track **domain event publications**. Tags from `ModulithObservationConvention` do not automatically appear on per-event counters. If the requirement is adding a business tag to a per-event-type counter, use `ModulithEventMetricsCustomizer`; if the requirement is customizing module entry observations, use a convention as in this lesson.

## 11. Second Check: Traces

With tracer, exporter, and collector running, send a request calling `orders` and then `payments`. Locate the corresponding trace in the backend by time window, service name, and HTTP request.

An ideal trace might look like:

~~~text
Trace: 8c2d...
└── HTTP POST /orders
    └── orders.placeOrder        (module entry, if instrumented)
        └── payments.authorize   (module entry, if instrumented)
            deployment.tier = lab
            module.identifier = payments
~~~

Span names are illustrative only. Actual contextual names come from the convention and may be normalized by the tracing handler/backend; they do not have to match the Timer name.

Inspect the **attributes/tags** of the module entry span:

- Look for `deployment.tier=lab`, added as a low-cardinality key-value and passed to spans by the tracing handler.
- Inspect original metadata `module.identifier`, `module.name`, `module.method`, and `module.invocation-type` per the keys exported by your backend and version logic.
- Check `traceId`, `spanId`, and parent/child relationships; confirm the `payments` call belongs to the right request when context is propagated.
- Compare the span name against `getContextualName(...)`. If renaming is desired, make the change deliberately and check whether tracing queries depend on the old name.

If metrics carry the tag while traces do not, **do not rush to edit the convention**. Inspect the bridge, exporter, collector, sampling, filters, UI permissions, and instrumentation points.

### 11.1. Why Does Timer Sample Count Differ from Span Count?

Timers measure operations recorded by the metrics handler on each instance and are normally not subject to tracing sampling. A trace backend may retain only a subset of spans according to sampling probability, and async contexts can place a span into a separate trace.

For example:

| Result | Reasonable interpretation |
| --- | --- |
| Timer COUNT increases by 100, backend has only 10 spans | 10% sampling or collector dropped a portion; metrics data is not necessarily lost |
| Timer has `deployment.tier=lab`, span does not | Misconfigured tracing handler/filter/collector, or inspecting a different span |
| Span has tag, Actuator has no Timer | Metrics handler not enabled, timer not finished, wrong meter/instance |
| Neither has the tag | Convention bean not used, wrong module entry, wrong instance or artifact |
| Span creates a new trace across an executor | Trace context not propagated or independent operation |

These are diagnostic hypotheses, not single-cause mappings. Cross-check against config and runtime evidence.

## 12. One Unit Test and One Integration Check

### 12.1. Distinguishing Three Testing Levels

| Level | Goal | What it does not prove yet |
| --- | --- | --- |
| Unit test for convention | Verify code returns expected names/key-values given a valid `ModulithContext` | That the framework instrumented a real bean |
| Integration test with `MeterRegistry` | Verify module entry created a Timer with expected tags | That the collector receives spans and accurate parent trace links |
| Integration/end-to-end with tracing backend | Verify spans/module metadata export and correlate with requests | That all production metrics/traces will always be complete, as sampling and network differ |

Unit testing a convention directly requires constructing a `ModulithContext` with appropriate `ObservedModule`, `MethodInvocation`, and `Environment`. This check is helpful yet tightly tied to implementation. In this lesson, an integration test triggering a real request into a module's public API reflects user-facing behavior more directly.

### 12.2. Example Checking Timers with `MeterRegistry`

The snippet below assumes `OrderService` has instrumentation enabled and the test has a metrics registry. Adapt test annotations to your actual Spring Boot version and test dependencies:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.MeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class ModuleObservationConventionIntegrationTests {

    @Autowired MeterRegistry meters;
    @Autowired OrderService orders;

    @Test
    void moduleInvocationHasDeploymentTierOnMetrics() {
        orders.placeOrder("demo-001");

        assertThat(
            meters.find("module.invocations")
                .tag("deployment.tier", "lab")
                .meters()
        ).isNotEmpty();
    }
}
~~~

To check specifically for the `payments` module, filter by `module.identifier=payments` as well **if that key actually belongs to meter tags** in your running version. Assert only after the operation completes. If the test creates no meters because observability is disabled in test mode, enable the observability/metrics test support for your Spring Boot version.

**Version note on testing:** Spring Boot 3.x projects typically use `@AutoConfigureObservability` to activate observability components in tests; newer Boot lines provide `@AutoConfigureMetrics` and `@AutoConfigureTracing` in their respective test modules. Check the guide for the release line you use rather than assuming an annotation exists in every version.

### 12.3. Trace Checks Require Separate Assertions

In an integration test with a tracing backend or test span exporter, verify:

1. Issue a request with a known trace context, such as a W3C `traceparent` header if transport and app support it.
2. Invoke a method belonging to an instrumented module API.
3. Collect spans from the test tracing pipeline or test exporter after completion.
4. Locate the module entry span using `module.identifier` or method metadata.
5. Assert `deployment.tier=lab` and the expected trace/parent linkage.

Inspecting only `/actuator/metrics` and concluding tracing works leaves the second path untested. Conversely, a test checking only in-memory spans does not prove a production collector or dashboard is receiving data.

## 13. Diagnosing When the Convention Does Not Behave as Expected

| Symptom | Possibilities to investigate | How to verify |
| --- | --- | --- |
| `ModulithObservationConvention` bean not picked up | Class outside component scan, missing `@Bean`, profile inactive | Inspect Spring context and bean list in actual runtime |
| Java import of convention fails to compile | Missing `spring-modulith-observability-api` on compile classpath | Check dependency management and artifact per version |
| No `module.invocations` Timer | Module API not instrumented, metrics handler inactive, operation not finished | Check call site/bean proxy, registry, meter list |
| Timer exists without `deployment.tier` | Custom bean not selected, code did not add low-cardinality key | Check runtime bean, convention implementation, and live tags |
| Timer exists but `module.identifier` disappeared | Custom convention returns fresh KeyValues dropping default metadata | Use delegate/`and(...)` to preserve existing keys |
| Spans exist without added attribute | Wrong span, handler/exporter/filter stripped attribute | Inspect actual module entry span, trace config, collector |
| Traces do not appear | Missing tracing bridge/exporter, sampling, or collector error | Check Boot tracing setup, logs, and backend |
| Span lands in another trace after `@Async` | Context not propagated across threads | Configure propagation on executor; inspect scope |
| Dashboard goes blank after renaming | Changing `getName()` renamed meter, or changing span name broke old queries | Confirm new name, update dashboards, track migration |
| Huge number of time series | Added a high-value-count tag such as order ID | Switch to enum/bounded bucket; remove sensitive data |
| Event counter lacks new tag | Custom convention applies to module entry observations, not event-type counters | Use `ModulithEventMetricsCustomizer` for event counters |
| `/actuator/metrics` returns 401/403/404 | Security, HTTP exposure, management port/path | Check access policy, dependencies, and exact URL |

**A common mental trap:** assuming `ModulithObservationConvention` is a filter for "selecting which modules emit traces." It is a convention for **naming and supplying metadata**; instrumentation, predicates, handlers, and exporters are separate stages.

## 14. Controlled Practice Lab

**Problem:** a Spring Boot app has module `orders` calling the `payments` API. Prove that a custom convention adds `deployment.tier=lab` to **both Timer metrics and module entry spans** while retaining default metadata.

Steps:

1. Create packages `com.example.shop.orders` and `com.example.shop.payments` as in section 9. Run module graph verification to confirm `orders → payments` is a static dependency.
2. Add the Spring Modulith observability/Insight starter along with the observability API in compile scope. Configure Actuator metrics and a suitable tracing exporter/collector.
3. Run a baseline with the default convention: call `payments.authorize(...)` from the other module, recording Timer names/existing tags and module span names/attributes.
4. Register `ShopModulithObservationConvention` via `@Bean`. Restart the test application to apply config; keep the exact same business flow.
5. Query `/actuator/metrics/module.invocations` and filter `deployment.tier:lab`. Confirm Timer COUNT increases and required module tags remain present.
6. Open the tracing backend and locate the `payments` module span. Read `deployment.tier=lab` alongside `module.identifier`, remaining keys, and parent/child linkage. Record the trace ID for cross-referencing.
7. Run a control check by inspecting meters while temporarily disabling the tracing exporter in a test profile; explain why spans disappear while the Timer still increments. Then re-enable the exporter.
8. Route a call through an executor on another thread. Inspect parent trace linkage; if context breaks, add compatible propagation and re-compare. This verifies **context propagation**, distinct from what the convention does.
9. Query `module.events.published` if the app emits domain events, demonstrating that the custom convention's tag does not automatically appear on this counter.

Sample recording table:

| Check | Baseline | With convention | Conclusion |
| --- | --- | --- | --- |
| Timer name | `module.invocations` | Unchanged | Delegate preserves naming contract |
| Timer tag `deployment.tier` | Absent | `lab` | Low-cardinality custom tag applied |
| Module metadata on Timer | Version-specific keys present | Those keys remain | Did not drop existing keys |
| Span name | Per default contextual name | Still default | Did not alter span names unnecessarily |
| Span attribute `deployment.tier` | Absent | `lab` if tracing pipeline active | Verified tracing path independently |
| Per-event counter | Per original config | Not necessarily changed | Custom convention differs from event metric customizer |

**Completion criteria:** can read and explain results on both Timers and spans; preserve default key-values; distinguish convention bugs from tracing pipeline bugs; avoid using business IDs as metric tags; avoid inferring exact operation execution counts from raw span counts.

## 15. Self-Check Questions

1. What purposes do `getName()` and `getContextualName(context)` serve?
2. Why should you delegate to `DefaultModulithObservationConvention.INSTANCE` before appending key-values?
3. Where can a tag added via `getLowCardinalityKeyValues(...)` appear? What about a high-cardinality tag?
4. Why does seeing a new tag on a Timer not prove the trace exporter also received a new span?
5. Why might `module.method` appear on a span yet not show up in the Timer's `availableTags` list?
6. How would you investigate if both Actuator and the tracing UI lack the `deployment.tier` tag?
7. Why must `spring-modulith-observability-api` be on the compile scope when code imports the convention interface?
8. Should you use `ModulithObservationConvention` to add an `orderId` tag to an event publication counter?
9. If the `payments` span shows up in a separate trace when running under `@Async`, can editing the convention fix it?

**Hints:** (1) stable meter name vs. contextual span name; (2) avoid losing standard metadata; (3) low generally goes to metrics and traces, high only to traces by default; (4) two independent pipelines and tracing is subject to sampling/exporter behavior; (5) low/high classification is decided by the convention; (6) verify the right module entry, active bean, handlers, versions, and instance; (7) so the compiler resolves the types; (8) no—both the wrong extension point and a cardinality hazard; (9) context propagation is needed, not renaming or retagging.

## 16. Key Takeaways

When testing `ModulithObservationConvention`, treat it as **the naming and metadata contract** of a module observation. Good tests must prove:

~~~text
A module entry observation
          │
          ├── getName() + low-cardinality KeyValues
          │       └── Micrometer Timer / Actuator / Prometheus
          │
          └── contextual name + low/high-cardinality KeyValues
                  └── Trace span / tracing backend
~~~

Across both branches, exported data also depends on instrumentation, handlers, registries, samplers, exporters, and context propagation. With Spring Modulith, keep combining the **module graph** (architectural relationships), **Actuator** (metadata and meters), **event metrics** (domain event publications), and **tracing** (instrumented invocations) to verify modular architecture while the system operates.

### References

- [Spring Modulith — Production-ready Features: Conventions](https://docs.spring.io/spring-modulith/reference/production-ready.html) — registering a convention Spring bean, module entry spans, event publication metrics.
- [Spring Modulith — ModulithObservationConvention API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservationConvention.html) — `getName`, `getContextualName`, low/high key-values, and `supportsContext`.
- [Spring Modulith — ModulithContext API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithContext.html) — context metadata and default convention name.
- [Spring Modulith — DefaultModulithObservationConvention API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/support/DefaultModulithObservationConvention.html) — default implementation for delegation.
- [Micrometer — Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html) — conventions, handlers, keys, timer, and trace semantics.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html) — low/high cardinality pipelines and context propagation.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) and [Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html) — observability configuration and signal export.

> **Version note:** examples describe current Spring Modulith APIs with `ModulithObservationConvention`/`ModulithContext`; artifact names, testing annotations, metric outputs, and tracing exporters may vary across Spring Boot/Spring Modulith/Micrometer versions. Use a compatible BOM and consult the reference guide for your running version. This article completes STEP 4 for content; in-depth Content QA belongs to a separate step.
