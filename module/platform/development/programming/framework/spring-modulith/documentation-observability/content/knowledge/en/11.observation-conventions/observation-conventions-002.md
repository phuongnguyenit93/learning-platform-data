# Registering a Convention as a Bean

A Spring Boot application structured with **Spring Modulith** can observe calls crossing **application module** boundaries. For operations teams to read that data consistently, an **observation convention** is needed: a convention for naming and determining the key–value pairs attached to an instrumented operation.

Spring Modulith supports registering a `ModulithObservationConvention` implementation as a **Spring bean**. This is how you supply metadata-tagging rules for module observations to the Spring ApplicationContext so Modulith's observability components can use them. This lesson covers how to register it, how to extend the built-in convention while preserving important metadata, and how to verify its effect via metrics, traces, and logs while the system is running.

This lesson belongs to the **Observation convention** chapter of the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` module. The broader scope of the learning module is documenting the module graph, verifying boundaries with Spring Modulith, and observing interactions via Actuator, event metrics, tracing, and context propagation. Specifically, this lesson focuses on **configuring a convention as a bean**, the risks of customizing observations, and methods to verify that the bean is actually used.

> **Version note:** The main Java example below uses the **Spring Modulith 2.1+/2.2** API (`ModulithObservationConvention` and `ModulithContext` reside in package `org.springframework.modulith.observability`). In the **1.4.x line and some 2.0.x releases**, these types belong to `org.springframework.modulith.observability.support` and the default API differs. Choose a Spring Modulith BOM compatible with your project's Spring Boot version; do not copy imports directly between versions without checking.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain the roles of `Observation`, `ObservationRegistry`, `ObservationConvention`, and `ModulithContext`.
2. Register `ModulithObservationConvention` using `@Bean` in a `@Configuration` class.
3. Customize **low-cardinality key values** while preserving the module metadata provided by Spring Modulith.
4. Understand when to customize `getName()`, `getContextualName(...)`, and **high-cardinality key values**, as well as their impact on dashboards.
5. Distinguish a convention for module observations from a customizer for **event publication counters**.
6. Verify that the bean is created, the module graph is recognized, and telemetry changes after a real call.
7. Diagnose why traces/metrics do not change even though the bean has been declared.

## 2. Where Does the Convention Sit in the Telemetry Pipeline?

When a call enters the public API of an application module, Spring Modulith's observability integration can create a Micrometer observation (when enabled and when the call falls within instrumentation scope). The convention determines **the name and key values** attached to the observation; matching handlers can then turn the observation into metrics or spans.

~~~mermaid
flowchart TB
    Call["Call through application module API"] --> Intercept["Spring Modulith instrumentation"]
    Intercept --> Context["ModulithContext: module + invocation"]
    Convention["Spring bean: ModulithObservationConvention"] --> Define["Observation name + key values"]
    Context --> Define
    Define --> Registry["Micrometer ObservationRegistry"]
    Registry --> Metrics["Meter handler / MeterRegistry"]
    Registry --> Tracing["Tracing handler / Span"]
    Metrics --> Prom["Actuator + Prometheus if configured"]
    Tracing --> TraceBackend["Exporter + tracing backend if configured"]
~~~

**Key point:** the convention **does not generate traffic on its own, does not start a tracing exporter, and does not turn arbitrary Java methods into spans**. It only describes observations being created by the corresponding instrumentation. You need actual calls, proper instrumentation points, observation handlers, and a telemetry collection pipeline.

### Commonly Confused Components

| Component | Responsibility | Does not replace |
| --- | --- | --- |
| `ApplicationModules` / module graph | Recognizes modules and static dependencies | Does not record all runtime calls |
| Modulith instrumentation | Wraps certain cross-module interactions to create observations | Does not alter module design or instrument every Java method |
| `ModulithContext` | Holds information about the observed module/call | Not a Spring bean used for configuration |
| `ModulithObservationConvention` | Convention for name and key values from `ModulithContext` | Does not export metrics/traces on its own |
| `ObservationRegistry` and handlers | Receives observation lifecycle events; may produce meters/spans | Does not include a collection backend by default |
| Actuator / Prometheus / OTLP | Exposes or transports telemetry | Does not infer a dependency graph from telemetry |

In a modular monolith, multiple modules may run in **the same JVM and share the same `service.name`**. Module-related key values help distinguish work happening in `order`, `inventory`, or `payment` without assuming each module is a separate microservice.

## 3. When Do You Need a Custom Convention?

Spring Modulith already comes with a default convention, so **you do not need to implement a convention just to enable observability**. Consider a custom convention when you have a specific requirement:

- Dashboards need to distinguish observations originating from **application module** boundaries from HTTP/JDBC observations using a stable label.
- Operations teams need a consistent contextual naming rule when searching module spans.
- The application needs to add a standardized attribute with a **small value set** for filtering metrics.
- The project has key-naming rules, such as a prefix for internal labels, and wants to apply them centrally.

Do not create a custom convention just to add `orderId`, `customerId`, or `traceId` as a **metric tag**: each distinct value can create a new time series. That data is better suited for controlled traces/logs or business data stores.

A good convention should **preserve useful names/metadata already generated by Modulith**, adding or changing only parts with a clear operational reason.

## 4. Minimal Example: Registering a Bean with `@Configuration`

Suppose the application has a root package `com.example.shop`, under which sit the `order` and `inventory` application modules. We create the configuration class in the root package so Spring component scanning finds it:

~~~text
com/example/shop/
├── ShopApplication.java
├── ObservabilityConfiguration.java
├── CustomModulithObservationConvention.java
├── order/
│   └── OrderService.java
└── inventory/
    └── InventoryService.java
~~~

**File `ObservabilityConfiguration.java`:**

~~~java
package com.example.shop;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithObservationConvention;

@Configuration(proxyBeanMethods = false)
public class ObservabilityConfiguration {

    @Bean
    ModulithObservationConvention moduleObservationConvention() {
        return new CustomModulithObservationConvention();
    }
}
~~~

**File `CustomModulithObservationConvention.java`:**

~~~java
package com.example.shop;

import io.micrometer.common.KeyValues;
import org.springframework.modulith.observability.ModulithContext;
import org.springframework.modulith.observability.ModulithObservationConvention;

public final class CustomModulithObservationConvention
        implements ModulithObservationConvention {

    @Override
    public KeyValues getLowCardinalityKeyValues(ModulithContext context) {
        // Keep module key values defined by Modulith,
        // then append a label with a single fixed value.
        return context.getLowCardinalityValues()
                .and("telemetry.scope", "application-module");
    }
}
~~~

In the example using the 2.1+/2.2 API, the interface already provides **default methods** for `getName()`, `getContextualName(...)`, `getHighCardinalityKeyValues(...)`, and `supportsContext(...)`. We only override `getLowCardinalityKeyValues(...)` to add one label. The `KeyValues.and(String, String)` method returns a new key-values collection with the appended pair.

Three decisions in this example are crucial:

1. **Spring manages the convention:** `@Bean` returns the exact type `ModulithObservationConvention`; the application does not need to invoke the bean manually after each request.
2. **Preserve defaults:** `context.getLowCardinalityValues()` keeps the labels generated by Modulith; we only append `telemetry.scope`.
3. **Bounded cardinality:** the value `application-module` is a constant. Every observation governed by this convention shares that value, without creating a new tag value per request.

The `telemetry.scope` label is an **application-defined convention**, not a default attribute that Spring Modulith is required to provide. It can help group operations/metrics that support this label; whether it appears in the backend depends on handlers, instrumentation, and the export pipeline.

### Why Place Configuration in the Root Package?

Spring Boot typically scans beans from the package containing `@SpringBootApplication` downward. If `ShopApplication` is in `com.example.shop`, a configuration class in that same package will be discovered by default conventions. If the configuration class sits outside the scan scope, the `@Bean` may not be created.

In applications with custom scanning strategies, you can also use `@Import(ObservabilityConfiguration.class)` from a configuration already being loaded. The goal is for Spring to process the class, rather than merely saving the file in a directory named `observability`.

## 5. Why Use `@Bean` Instead of Instantiating the Object at Runtime?

Spring Modulith observability integrates into the **Spring ApplicationContext**. It looks up and uses the convention bean provided by the application. Therefore, the following approach **does not substitute for bean registration**:

~~~java
// Illustrating insufficient behavior:
var convention = new CustomModulithObservationConvention();
// This object is only a local variable; Spring does not recognize it as a bean.
~~~

For Spring to pick up the convention, typically choose **one of two** mechanisms:

1. Use a `@Bean` method in a `@Configuration` class as in the main example.
2. Annotate the implementation class with `@Component` and ensure component scanning covers it.

**Do not use both `@Component` and `@Bean` for the same implementation** without deliberate intent. Two beans of the same type can make convention selection ambiguous or cause application startup failure depending on how auto-configuration retrieves the bean.

For this lesson, `@Configuration` + `@Bean` is easier to control: the registration location is explicit and you can swap implementations per environment via configuration if genuinely needed.

## 6. Minimal Dependencies for the Example

With Maven, declare compatible artifacts via the Spring Boot and Spring Modulith BOMs. When **application code directly imports `ModulithObservationConvention`**, the API artifact is needed in **compile scope**, alongside the runtime integration:

~~~xml
<dependencies>
    <!-- API to compile the CustomModulithObservationConvention class -->
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-observability-api</artifactId>
    </dependency>

    <!-- Module observability integration and Actuator at runtime -->
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-insight</artifactId>
        <scope>runtime</scope>
    </dependency>

    <!-- If you want to see metrics from Actuator/Prometheus -->
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>
</dependencies>
~~~

This is a **configuration illustrating dependency roles**, not a complete `pom.xml`. Starters and dependency management may already bring in some artifacts, so check the dependency tree to avoid duplicates. Depending on your setup, you will also need Spring MVC/WebFlux dependencies, a Micrometer Tracing bridge, and an exporter for HTTP requests and traces to show up in a backend.

**Keep three concerns separate:**

- **Compile:** Java code must see the `ModulithObservationConvention` and `ModulithContext` interfaces.
- **Instrumentation:** Spring Modulith Insight/observability must be enabled to observe module interactions.
- **Export:** if you want to query traces in Tempo/Jaeger/Zipkin or metrics in Prometheus, you must configure the corresponding tracing/metrics backend integration.

Adding the API dependency solely so code compiles **does not** automatically enable tracing. Registering the bean also does not automatically expose Actuator endpoints.

## 7. API Differences Across Versions

Examples online do not always use the same packages. According to the official Spring Modulith API:

| Version line | Package for convention/context types | Implementation notes |
| --- | --- | --- |
| **1.4.x and some 2.0.x** | `org.springframework.modulith.observability.support` | The interface and default implementation may require explicitly overriding additional methods; check that version's Javadoc. |
| **2.1+/2.2** | `org.springframework.modulith.observability` | The interface has default methods; the main example in this lesson uses `context.getLowCardinalityValues()` and overrides one method. |

Tutorial examples **should not be copied to 1.4.x merely by changing imports**, because `ModulithContext` in older branches has a different API. For older projects, the safer approach is to implement the interface according to the Javadoc of the version actually managed by the BOM, and verify default names/key values with tests.

When referencing older blog posts, check artifact names, packages, methods, and compatible Spring Boot versions. Do not guess versions from code snippets.

## 8. What Does the Default Convention Provide?

Spring Modulith creates observations related to **module entry** and instrumented interactions. According to the official documentation, information is typically organized around these attributes:

| Logical attribute | Meaning |
| --- | --- |
| `module.identifier` | Technical ID of the application module |
| `module.name` | Module name |
| `module.invocation-type` | Invocation type, such as bean invocation or event listener |
| `module.method` | Module method executed |

Depending on version and instrumentation, keys may belong to different low/high cardinality groups. **Do not assume** every attribute becomes a Prometheus label: conventions distinguish low/high cardinality, while metric handlers apply their own rules when converting observations into meters. Actual names must be verified in the running application.

The default convention draws information from `ModulithContext`. Therefore, the safe way to add metadata is usually to **extend** the context's key values rather than replacing the entire collection with a new one.

### Anti-pattern: Accidentally Losing Module Metadata

~~~java
@Override
public KeyValues getLowCardinalityKeyValues(ModulithContext context) {
    // DO NOT DO THIS: discards existing low-cardinality keys.
    return KeyValues.of("telemetry.scope", "application-module");
}
~~~

The snippet above can cause operators to lose the ability to filter by module ID if module-related keys are gone. It is only appropriate when you **intentionally** replace the entire key set and accept the impact on queries/dashboards, which is rarely needed here.

Replace it with:

~~~java
@Override
public KeyValues getLowCardinalityKeyValues(ModulithContext context) {
    return context.getLowCardinalityValues()
            .and("telemetry.scope", "application-module");
}
~~~

**Avoid tag name collisions**: do not add a custom key with the same name as a default key but conflicting values. Use a clear new name and verify the final output before deploying dashboards.

## 9. Low Cardinality and High Cardinality

**Cardinality** is the number of distinct values that can appear for a key. A short name does not guarantee low cardinality: `orderId="1"` can generate millions of values, whereas `deployment.zone="north"` has only a few.

| Suggested key | Example | Assessment group | How to use |
| --- | --- | --- | --- |
| `telemetry.scope` | `application-module` | Very low | Safe grouping label |
| `application.module` | `order` / `inventory` | Usually low | Use when no equivalent module label exists |
| `deployment.stage` | `dev` / `test` / `prod` | Low if standardized | Can be used as a metric label if needed |
| `invocation.type` | `bean` / `event-listener` | Low | Groups invocation kinds |
| `module.method` | Method name | Can grow with method count | Assess count and purpose |
| `order.id` | UUID per order | Very high | Do not use as a metric label |
| `customer.email` | User email | Very high and sensitive | Do not put in tags; restrict even in traces/logs |
| `trace.id` | Trace ID per request | Very high | Use for correlation in tracing, not as a metric label |
| `exception.message` | Arbitrary error message | High/unstable | Normalize into error categories or log with controls |

The number of series can grow by the **product of dimensions**. Adding a 3-value key to a metric that already has 4 modules × 2 invocation types changes potential combinations from `8` to `24` (before counting instances, environments, and metric names). Thus, even when each key has few values, avoid adding arbitrary extra dimensions.

**High-cardinality key values** can be suitable for tracing to inspect a single execution, yet must still comply with data policies, sampling, and storage costs. Do not turn personal information or business IDs into trace attributes without a concrete need and proper safeguards.

## 10. Customizing Observation Name and Span Display Name

Besides key values, a convention governs two kinds of names:

- `getName()`: the **logical observation name**, typically used to identify the meter/observation.
- `getContextualName(ModulithContext)`: the **contextual call name**, which tracers can use to display a readable span name.

In the 2.1+/2.2 API, the interface provides default implementations. If you only want to add a tag, keep the default names to reduce the risk of breaking dashboards and queries.

When renaming is needed, distinguish your goal first:

| Goal | Appropriate approach |
| --- | --- |
| Find all module operations with a single label | Add a low-cardinality key such as `telemetry.scope` |
| Make span names easier to read | Check `getContextualName(...)` and the naming convention in use |
| Group metrics under a stable operation name | Consider `getName()` along with time-series impact |
| Inspect individual order IDs | Use controlled tracing/logging/correlation; do not embed IDs in operation names |

**Do not put `orderId`, `userId`, or UUIDs into observation names**, because traffic-dependent names can multiply meters or create endless span names, making dashboards and queries hard to manage.

If you still need to override the contextual name, ensure that:

1. You do not lose module identity or important operation names.
2. The name contains only normalized parts or stable technical metadata.
3. Tests compare traces before and after the change to verify clarity.
4. Filters or dashboards relying on the old name are reviewed and updated.

## 11. Distinguishing Convention Beans from Other Extension Points

In the same application, you may encounter several telemetry configuration APIs. They are not interchangeable:

| Extension point | Primary scope | Example |
| --- | --- | --- |
| `ModulithObservationConvention` | Convention for module observations | Add label `telemetry.scope=application-module` |
| `ModulithEventMetricsCustomizer` | Customize **event publication** counters | Add tag `sales.channel=mobile` for a domain event type |
| Micrometer `ObservationFilter` | Adjust context/key values in the observation pipeline globally | Attach org label under appropriate conditions |
| Micrometer `MeterFilter` | Accept, deny, or transform meter IDs | Bound cardinality or apply metric renames |
| Tracing sampler/exporter | Decide which traces are kept and sent to a backend | Sampling, OTLP endpoint |
| Logging configuration/MDC | Choose log format and correlation fields | Print `traceId`/`spanId` in structured logs |

For example: an `OrderPlaced` event is published and handled by an `inventory` listener. The event publication counter measures **publish count**, while the module observation convention describes **the instrumented module operation**. If the listener fails after commit, the publication counter is insufficient to prove processing outcome; inspect listener metrics, traces/logs, the publication registry (if enabled), and business state.

## 12. Bean Loading and Usage Lifecycle

A custom convention takes effect when **both conditions** are met:

1. Spring has created the `ModulithObservationConvention` bean in the ApplicationContext.
2. Spring Modulith's observability integration is active and uses that bean when instrumenting module interactions.

~~~mermaid
flowchart TD
    Start["Spring Boot startup"] --> Config["Component scan / @Import configuration"]
    Config --> Bean["Create ModulithObservationConvention bean"]
    Start --> Insight["Modulith Insight auto-configuration"]
    Bean --> Wire["Select convention for module observation"]
    Insight --> Wire
    Wire --> Call["Call to module API"]
    Call --> Obs["Create observation with convention"]
    Obs --> Output["Metrics / spans when handler & exporter exist"]
~~~

Your `@Bean` code may be completely valid yet produce no visible telemetry if:

- The configuration file lies outside component scan scope so the bean is never created.
- Multiple beans of the same type exist, making bean selection ambiguous.
- The Modulith Insight/observability runtime dependency is missing.
- Base package/module discovery does not detect modules as expected.
- Calls occur within the same bean or do not cross an instrumentation point.
- Observations exist, but no handler is configured for metrics or tracing.
- The tracing exporter/sampling/backend is not yet active.

Therefore, verifying **that the bean exists** is only the first step, not proof that the convention has affected telemetry.

## 13. Verifying the Bean in Spring ApplicationContext

The quickest check is verifying the Spring context with a test. Example using Spring Boot Test, JUnit 5, and AssertJ if your project already includes these dependencies:

~~~java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.modulith.observability.ModulithObservationConvention;

@SpringBootTest
class ObservationConventionRegistrationTest {

    @Autowired
    ApplicationContext applicationContext;

    @Test
    void registersOneConventionBean() {
        var beans = applicationContext
                .getBeansOfType(ModulithObservationConvention.class);

        assertThat(beans).hasSize(1);
        assertThat(beans.values().iterator().next())
                .isInstanceOf(CustomModulithObservationConvention.class);
    }
}
~~~

This test answers one very specific question: **Spring has one bean of the custom convention type**. It does not prove that any module interaction was instrumented or that a tracing exporter successfully delivered data.

### Directly Testing Tag-Addition Logic

In versions supporting `ModulithContext`, a more detailed test can supply a context constructed from suitable test fixtures, then invoke `getLowCardinalityKeyValues(...)` and assert the key values. However, `ModulithContext` requires module, method invocation, and environment information, so avoid building an overly simplistic "mock context" that strips away module semantics.

For real functionality, the more important verification is sending a module call and inspecting the output telemetry.

## 14. Verifying Effects via Actuator, Metrics, and Tracing

Suppose the `order` module has a REST endpoint that calls the API of the `inventory` module. First, use Spring Modulith to verify the module graph so you know both modules are detected accurately:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleStructureTest {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

Next, enable Actuator and the corresponding backends. For a Prometheus registry, example configuration for **local/test**:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  tracing:
    sampling:
      probability: 1.0
~~~

A sampling value of `1.0` is merely convenient for testing; it is not suitable by default for production. If you need tracing to a backend, add a bridge and exporter compatible with your stack, and configure the appropriate OTLP/Zipkin endpoint. Actuator metrics **do not export spans on their own**.

### Step 1 — Confirm Endpoints

~~~bash
curl -i http://localhost:8080/actuator/health
curl -i http://localhost:8080/actuator/metrics
curl -i http://localhost:8080/actuator/prometheus
~~~

On Windows PowerShell, you can use `curl.exe` if `curl` points to another alias. If it returns `404`, check endpoint exposure, registry, and management port/path. If it returns `401`/`403`, authentication or access permissions are required per configuration. Do not expose management endpoints publicly just for a lab exercise.

### Step 2 — Trigger a Call Across a Module Boundary

Use a real business route or a staging test endpoint:

~~~text
HTTP GET /demo/orders/availability
    ↓
order.OrderService
    ↓ calls module API
inventory.InventoryService
~~~

Send the request a few times, noting timestamps and HTTP status codes. **Do not assume** every Java call produces a module span; it must cross a proper module boundary, hit an instrumentation point, and have matching configuration.

### Step 3 — Verify the New Label

In observations that have a corresponding metric handler, the `telemetry.scope=application-module` label can appear in the generated meter. Check the meter list first:

~~~bash
curl -i http://localhost:8080/actuator/metrics
curl -i http://localhost:8080/actuator/prometheus
~~~

**Meter names must be taken from actual output**, because Modulith/handler meter names and rules can change between versions. Locate the added label and verify that existing module labels remain present; note that some low/high-cardinality keys do not always appear in both metrics and spans alike.

In the tracing backend, select the right `service.name`, request time window, and inspect instrumented spans. An **illustrative** representation example:

~~~text
service.name = shop-application
traceId = 41ad... (example)

HTTP GET /demo/orders/availability   110 ms
  └─ module operation: order           83 ms
     └─ module operation: inventory   24 ms
        telemetry.scope = application-module
~~~

Span names, durations, and tag keys also depend on instrumentation and the bridge/exporter; this is not a fixed Modulith output. If you see the HTTP span without module spans, do not jump to concluding the bean does not work: check module detection and instrumentation points.

### Step 4 — Compare Before and After the Change

| Comparison point | Before registering custom convention | After registering |
| --- | --- | --- |
| Custom convention Spring bean | None | Exactly one bean |
| Module graph | Expected modules | Unchanged merely by adding a convention |
| Default observation name | Per version | Unchanged if name is not overridden |
| Default low-cardinality keys | Present when instrumented | Still present because context is inherited |
| `telemetry.scope` | Absent | `application-module` on matching observations |
| HTTP server span | Per HTTP instrumentation | Not required to change |
| Trace/log correlation | Per tracing context | Does not automatically fix async propagation issues |

**What this proves:** when live observations carry the new label in the right kind of module observation, the convention has taken effect on that instrumentation path. If you only see the bean in the context without labels in the output, testing stopped at **bean registration** and has not yet proved runtime effect.

## 15. Context Propagation with Application Events

A convention does not solve every tracing context loss scenario. Suppose `order` publishes `OrderPlaced` and a listener in `inventory` processes it after commit:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as order
    participant E as Event publisher
    participant I as inventory listener
    participant T as Metrics/Tracing

    C->>O: POST /orders
    O->>T: HTTP/module observations
    O->>E: Publish OrderPlaced
    O-->>C: 201 Created
    Note over E,I: Listener may run on another executor, after commit
    E-->>I: OrderPlaced
    I->>T: Module/listener observation if instrumented
~~~

If the listener is instrumented but the trace context is not transferred to the new thread, the listener's span may appear in **a different trace** or lack a trace ID. The custom convention can still add `telemetry.scope` to the listener's observation, yet it **does not stitch trace IDs automatically**.

To correlate them:

- Check the actual executor used for the listener and the context propagation mechanism in your Spring/Micrometer version.
- For message brokers, instrumentation is needed to propagate and extract trace headers at producer/consumer.
- If async work has an independent lifecycle, use a business event/correlation ID or appropriate span links when tracing relationships.
- Check **publication state** and consumer outcome separately; returning HTTP `201` does not guarantee the listener succeeded.

**Trace context, transaction context, and idempotency keys** solve different problems. Registering a convention does not make listeners synchronous, extend transactions, or guarantee exactly-once processing.

## 16. Common Pitfalls When Registering a Convention

| Symptom | Possibility | What to check |
| --- | --- | --- |
| IDE cannot find `ModulithObservationConvention` | Missing compile dependency or wrong package import for version | Check BOM/Javadoc; add API artifact in compile scope |
| Spring test cannot find custom bean | `@Configuration` outside component scan, not imported, or profile inactive | Check root package, scan config, and ApplicationContext test |
| Two convention beans exist | Registered both `@Component` and `@Bean`, or duplicate configs | Keep one clear option; inspect bean names/types |
| Bean exists but no module spans appear | Missing runtime instrumentation, wrong module discovery, or call did not cross an instrumented boundary | Check dependencies, module graph, actual calls |
| HTTP spans exist without new tag | Tag only attaches to module observations | Look for module spans; do not use HTTP spans as the primary check |
| Module spans exist but lose module labels | Overrode low keys and replaced the entire `KeyValues` | Inherit `context.getLowCardinalityValues()`, then append tags |
| Metrics series count grows abnormally | Tag contains user/request/event IDs, or too many grouping dimensions | Bound value sets; check meter ID and label counts |
| Renaming convention makes dashboards empty | Meter/operation name changed without updating queries | Compare actual names/labels and update dashboards/alerts |
| Trace splits when listener runs | Missing context propagation across executor/broker | Check tracing context and async setup |
| Actuator shows metrics but trace backend is empty | Missing bridge/exporter, sampling, or receiver error | Check each export stage and backend |

Isolate issues using **evidence in sequence**: compile → Spring bean → Modulith instrumentation → observation handler → exporter → backend. Avoid changing multiple settings at once before knowing which stage is failing.

## 17. Lab Exercise: From Bean to Evidence-Backed Telemetry

Prepare a Spring Boot application with at least two modules `order` and `inventory`, a public HTTP endpoint calling from one module to the other, Actuator, and an appropriate telemetry collector.

1. **Identify versions:** note Spring Boot/Spring Modulith versions and the package containing `ModulithObservationConvention`; pick the right Java sample for that version.
2. **Confirm the module graph:** run boundary verification with `ApplicationModules.of(...).verify()` and ensure module APIs are detected.
3. **Register the bean:** create `ObservabilityConfiguration` alongside `CustomModulithObservationConvention`, using `@Bean` returning the interface.
4. **Verify ApplicationContext:** confirm there is only one custom convention bean of the right type.
5. **Establish a baseline:** temporarily use the default convention in a test environment, send the same request, and record module observation names/attributes.
6. **Activate the custom convention:** add `telemetry.scope=application-module` by inheriting low-cardinality values from context; resend the request.
7. **Compare outputs:** inspect Actuator metrics and the tracing backend, recording which labels were added, which were preserved, and whether the observation name changed.
8. **Test an event listener:** publish `OrderPlaced` to see the consumer observation (if covered by instrumentation) and note whether traces are linked.
9. **Test the anti-pattern in a controlled way:** in an isolated test, replace low keys with a single-key collection, observe the loss of module metadata, then restore the safe implementation.
10. **Document operational decisions:** why the new label was chosen, maximum value set, queries/dashboards to use, and limitations when inferring from spans/metrics.

Recording template:

| Item | Expected value | Observed result | Conclusion |
| --- | --- | --- | --- |
| Convention bean | One bean of the right implementation | … | … |
| Module graph | Contains `order` and `inventory` | … | … |
| Module observation | Present after calling a supported module API | … | … |
| Default keys | Not lost | … | … |
| `telemetry.scope` | `application-module` | … | … |
| Metrics in backend | Present when handler/export are configured | … | … |
| Trace/parent context | Linked when propagation works | … | … |
| Listener after commit | Business state verified separately | … | … |

Do not mark PASS merely because the application starts cleanly: explicitly record **which stage was verified**. If no backend is available, record `NOT VERIFIED` for external trace/metric export.

## 18. Self-Check Questions

1. How does `ModulithObservationConvention` differ from `ObservationRegistry`?
2. Why is instantiating `new CustomModulithObservationConvention()` in an arbitrary method not enough for Spring Modulith to use it?
3. What conditions regarding component scanning and dependencies are required when registering a convention as a `@Bean`?
4. Why should you use `context.getLowCardinalityValues().and(...)` instead of returning `KeyValues.of(...)` with only the new tag?
5. Why does an `orderId` label still have high cardinality even if the order code is only a few characters long?
6. How would you check to distinguish "bean not registered" from "bean exists but modules are not instrumented"?
7. Do a module observation convention and `ModulithEventMetricsCustomizer` serve the same target or two different kinds of data?
8. Why can `service.name` still be `shop-application` when a span relates to the `inventory` module?
9. When changing `getName()`, what impacts can occur on metrics, dashboards, and alerts?
10. Why can the same convention still produce a listener observation in a new trace when `@Async` is used?

## 19. Summary

Registering **`ModulithObservationConvention` as a Spring bean** is the centralized way to define naming and key-value conventions for module observations produced by Spring Modulith. In the newer API, preserving `ModulithContext`'s default key values and appending a low-cardinality label is easy to verify and minimizes unexpected effects on module boundary analysis.

Getting it right takes more than a `@Bean` snippet: you must use the right package/API for your version, include proper compile/runtime dependencies, ensure Spring loads the configuration class, make calls cross instrumentation points, and have a metrics/trace collection pipeline. Combined with the module graph, Actuator, tracing, event metrics, and context propagation, labels from the convention become part of the evidence comparing **intended architecture** against **observed behavior**.

## References

- [Spring Modulith 2.2 — Production-ready Features / Conventions](https://docs.spring.io/spring-modulith/reference/production-ready.html).
- [Spring Modulith — ModulithObservationConvention (current API)](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservationConvention.html).
- [Spring Modulith — ModulithContext (current API)](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithContext.html).
- [Spring Modulith 1.4.x — ModulithObservationConvention (older API)](https://docs.spring.io/spring-modulith/docs/1.4.x/api/org/springframework/modulith/observability/support/ModulithObservationConvention.html).
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation/introduction.html).
