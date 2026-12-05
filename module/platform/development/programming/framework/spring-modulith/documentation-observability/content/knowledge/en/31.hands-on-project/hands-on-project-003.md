# Enabling Module Entry Spans

## 1. Lab Objectives

In a Spring Boot application with multiple **application modules**, Java calls between modules typically occur within the same process. A tracing tool that only recognizes HTTP servers, JDBC, or HTTP clients might show a request completing in 200 ms without revealing how much time was spent in **orders**, **catalog**, or **billing**. **Spring Modulith Documentation & Observability** provides a way to observe entries into application module APIs, letting you correlate the source architecture with execution flows recorded at runtime.

The lesson **"Enabling Module Entry Spans"**, part of the **Hands-on Project** chapter, builds a small application where the **orders** module calls the public API of **catalog**, enables Spring Modulith instrumentation, configures Micrometer Tracing, and inspects the resulting spans. After completing this lesson, you will be able to:

1. Explain which boundary a **module entry span** records and how it differs from HTTP spans, JDBC spans, and event metrics.
2. Declare modules via package structure, verify dependencies, and identify which APIs are instrumented.
3. Add the right dependencies so Spring Modulith creates observations/spans for module calls.
4. Connect **ObservationRegistry → Micrometer Tracing → tracer bridge → SDK/exporter** to see finished spans.
5. Send an HTTP request and inspect spans using the **module.identifier**, **module.name**, **module.method**, and **module.invocation-type** attributes.
6. Test with an in-memory exporter, and troubleshoot missing spans, incorrect sampling, or context loss when switching to asynchronous listeners.

The examples target **Java 17+, Spring Boot 3.x, a compatible Spring Modulith 1.x release, Micrometer Tracing, and OpenTelemetry**. For Spring Boot/Spring Modulith 2.x or newer lines, use the BOM and artifacts from the matching version's documentation; in particular, observability artifact names may differ in the 2.x line. Do not copy a version number from an example and paste it into a project using a different BOM.

## 2. What Does a Module Entry Span Actually Observe?

When a **Spring component resides in the API of an application module**, Spring Modulith can decorate that bean with an interceptor/aspect. A call through the proxy to an instrumented API method creates a Micrometer observation and, if a tracing handler is active, a **module entry span**. This mechanism is designed to highlight **module boundaries** when calls cross exposed APIs.

~~~mermaid
sequenceDiagram
    participant H as HTTP caller
    participant O as orders module
    participant P as catalog API proxy
    participant C as catalog module
    participant T as Micrometer + Tracer
    H->>O: POST /orders?sku=SKU-1
    Note over O: HTTP server span / orders logic
    O->>P: isAvailable(SKU-1)
    P->>T: Open module entry observation (catalog)
    P->>C: CatalogFacade.isAvailable()
    C-->>P: true
    P->>T: Close observation / end span
    P-->>O: true
    O-->>H: ACCEPTED
~~~

Key takeaways:

- A **module entry span** describes an entry into an observed API/module; it does not represent every Java line, private method, or internal operation within the module.
- Spring Modulith **does not require splitting the application into microservices**. Modules are logical boundaries inside the same application.
- Adding observability dependencies **does not fix architecture on its own**. It helps observe call paths across APIs; enforcing source dependencies remains the responsibility of **ApplicationModules.verify()** and architecture tests.
- A **span** has start/end timestamps, a trace ID, a span ID, optional parent, tags/attributes, and an error status. A **metric** is an aggregated measurement; an incremented event counter is not proof that a module entry span was created.
- The **module graph** from source shows possible dependency relationships, while a trace shows the interactions actually executed and recorded in a specific scenario.

The Spring Modulith documentation describes four key attributes on a module entry span:

| Span attribute | Meaning | Illustrative example |
| --- | --- | --- |
| **module.identifier** | Technical identifier of the application module | **catalog** |
| **module.name** | Human-readable module name | **Catalog** or the default name determined by the framework |
| **module.invocation-type** | Type of instrumented invocation, such as **bean** or **event listener** | **bean** |
| **module.method** | Method executing on the module | **CatalogFacade.isAvailable(...)** or the representation provided by the framework |

Exact values and span names can vary by convention and version. When writing assertions, prefer the keys confirmed by the documentation for the version in use; avoid assuming the span display name is an immutable string.

## 3. Building an Application with a Clear Cross-Module Call Path

Suppose an application named **shop** has the root package **com.example.shop**. Under default module detection, direct sub-packages become application modules:

~~~text
src/main/java/com/example/shop/
├── ShopApplication.java
├── orders/
│   ├── OrderController.java
│   └── OrderService.java
└── catalog/
    ├── CatalogFacade.java
    └── internal/
        └── CatalogRepository.java
~~~

**catalog** exposes **CatalogFacade** in the module's root package; internal implementation details can reside under **catalog.internal**. **orders** depends only on catalog's public API and avoids importing classes from **catalog.internal**.

### 3.1. Spring Boot Entry Point

~~~java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

### 3.2. Public API of `catalog`

~~~java
package com.example.shop.catalog;

import org.springframework.stereotype.Service;

@Service
public class CatalogFacade {

    public boolean isAvailable(String sku) {
        // Mock data to isolate module boundary observation.
        return "SKU-1".equals(sku);
    }
}
~~~

In this lesson, **CatalogFacade** lives directly in the **catalog** package, is a Spring bean, and exposes a **public** method. This is an appropriate call target for verifying module API instrumentation. If you move the entire API into **catalog.internal**, Spring Modulith may no longer treat it as an exposed API under default module rules; **do not move code just to force instrumentation**. Design clean boundaries first.

### 3.3. `orders` Calling `catalog` via a Spring Bean

~~~java
package com.example.shop.orders;

import com.example.shop.catalog.CatalogFacade;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final CatalogFacade catalog;

    public OrderService(CatalogFacade catalog) {
        this.catalog = catalog;
    }

    public String place(String sku) {
        return catalog.isAvailable(sku) ? "ACCEPTED" : "OUT_OF_STOCK";
    }
}
~~~

~~~java
package com.example.shop.orders;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderService service;

    public OrderController(OrderService service) {
        this.service = service;
    }

    @PostMapping
    public ResponseEntity<String> place(@RequestParam String sku) {
        return ResponseEntity.ok(service.place(sku));
    }
}
~~~

The path to verify is **HTTP → orders → catalog**. A call to **CatalogFacade.isAvailable()** goes through a Spring-managed bean; this is where module instrumentation intercepts and records a span. Calling **new CatalogFacade().isAvailable(...)** or invoking another method on the same object bypasses AOP proxying and may prevent you from seeing the expected span.

**Demo scope:** the **place** method only simulates an ordering decision and does not yet persist orders or open transactions. In a real project, add input validation, transactions, repositories, error handling, and business tests.

## 4. Enabling Spring Modulith Instrumentation

In the Spring Modulith **1.x** line, **spring-modulith-starter-insight** is a convenient practical choice because it integrates **Actuator + Modulith observability**. If Actuator is already present, you can use the appropriate observability artifact rather than repeating the starter. In the **2.x** line, the Insight starter remains a stable choice, though internal implementation artifact names changed; use the BOM for the right branch.

Example Maven dependencies to place in the **pom.xml** of an application already using a compatible Boot parent or Boot BOM and Modulith BOM:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-core</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-insight</artifactId>
        <scope>runtime</scope>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-otel</artifactId>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
        <scope>runtime</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

**Important version notes:**

- **Spring Boot BOM** manages many Micrometer, OTel, and Spring dependencies; **Spring Modulith BOM** manages Modulith artifacts. Declare the Modulith BOM matching your project's Spring Boot line.
- When using individual artifacts on **1.x**, the name is typically **spring-modulith-observability**; in **2.x**, the documentation references **spring-modulith-observability-core**. Using **starter-insight** avoids depending directly on those internal details when unnecessary.
- **starter-insight** brings in Actuator/module observation support, but does not by itself guarantee a trace exporter. **micrometer-tracing-bridge-otel** bridges Micrometer Tracing to OTel; the SDK/exporter and corresponding configuration complete the span shipping pipeline.
- If the project already uses **micrometer-tracing-bridge-brave**, use the matching Brave exporter/reporter. Do not add two bridges side by side just to enable Modulith.
- Place **spring-modulith-starter-insight** in runtime scope and use **spring-modulith-starter-core** in compile scope when core APIs are needed; never let production configuration accidentally depend on test classes.

Official reference for mechanisms and artifacts: **https://docs.spring.io/spring-modulith/reference/production-ready.html**. When integrating into a specific project, always consult the documentation matching your locked Spring Modulith version.

### No Need to Write a Custom Aspect for Entry Spans

When observability integration is properly enabled and application modules are detected, Spring Modulith automatically decorates Spring components in module APIs to create observations at entry points. There is no need to add a custom **@Aspect** around the same method to capture module entry spans, as doing so easily creates duplicate spans and double-counts latency. You can still use **@Observed** for separate tasks not instrumented by Modulith; just ensure it targets a distinct operation rather than wrapping the same boundary twice.

## 5. Configuring Actuator, Sampling, and Exporter

In a test environment, configure **src/main/resources/application.yml**:

~~~yaml
spring:
  application:
    name: shop-modulith

management:
  tracing:
    sampling:
      probability: 1.0
  endpoints:
    web:
      exposure:
        include: health,info,metrics,modulith
  otlp:
    tracing:
      endpoint: http://localhost:4318/v1/traces
~~~

This is a **local/integration configuration** illustrating Spring Boot 3.x with HTTP OTLP tracing; a collector must actually be running at the configured address. Properties and exporter setup can differ in other Boot versions: check configuration metadata and your project's startup logs. **Sampling 1.0 (100%)** makes it easy to confirm spans during this exercise; in production, choose an appropriate sampling rate rather than leaving it fixed at 100% unchecked.

When you only want to test spans without running a collector, you can use **InMemorySpanExporter** and the test configuration in section 9; no running OTLP endpoint is needed for that test. You can also inspect trace logs if configured, though seeing a trace ID in logs **does not prove** spans reached the backend.

The **Actuator endpoint** **/actuator/modulith** provides architectural metadata about application modules when dependencies and exposure are configured. It is not an API for listing runtime module entry spans. **/actuator/metrics** shows meters, while spans must be inspected via the tracer/exporter/backend.

In production environments, restrict Actuator exposure, require authentication/authorization, and never expose the module graph openly to the Internet. OTLP endpoints should use TLS and protect credentials according to your infrastructure standards.

## 6. Running a Test Call and Identifying the Module Entry Span

Start the application using your project's build tool:

~~~bash
./mvnw spring-boot:run
~~~

With Gradle, the equivalent command is typically **./gradlew bootRun**. With the local app running on port 8080, run:

~~~bash
curl -i -X POST 'http://localhost:8080/orders?sku=SKU-1'
curl -s http://localhost:8080/actuator/modulith
~~~

The first HTTP response is expected to be **200 OK** with body **ACCEPTED**; try **sku=SKU-404** to see **OUT_OF_STOCK**. The Actuator response (if properly enabled) should display modules such as **orders** and **catalog**, along with the dependency from **orders** to **catalog**. Actual JSON output depends on the Spring Modulith version; avoid hard-coding an unverified response shape.

In Jaeger, Zipkin, or Grafana Tempo (depending on collector and exporter), select the **shop-modulith** service and locate the trace for the HTTP request you just sent. Logically, a trace may look like:

~~~text
HTTP POST /orders            [HTTP server span]
└── orders ...               [optional span depending on API entry point]
    └── catalog ...          [module entry span at CatalogFacade]
~~~

**What to verify instead of looking only at the name:**

1. A span tagged with **module.identifier=catalog** exists when **CatalogFacade.isAvailable()** is called via the Spring bean.
2. **module.invocation-type** reflects the bean call; **module.method** points to the executed API according to the active convention.
3. Start/end timestamps correspond to the catalog execution segment and sit inside or correlate causally with the HTTP request depending on the tracing pipeline.
4. A valid **traceId** and parent/link are present if applicable; within the same process, same thread, and properly wired instrumentation, a parent-child relationship usually holds.
5. No sensitive fields such as order IDs, emails, or secret keys appear in span attributes unless explicitly approved for collection.

**Not seeing a separate span for a private method inside `catalog` is normal.** Module entry spans target module/API boundaries; internal methods do not necessarily produce new spans.

### Distinguishing Module Entry Spans from Event Metrics

Spring Modulith can also record metrics for domain event publications; in several documentation branches, an aggregate counter is described as **module.events.published** alongside per-module/event-type counters. Metrics may appear when an event is published, but they **do not replace** execution traces of listeners. If the example only calls a synchronous method and has not published an event yet, do not expect the event counter to increment just because a module entry span appeared.

## 7. Checking Source Boundaries Before Evaluating Traces

Create an application architecture test:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void modulesObeyDeclaredBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

**ApplicationModules.verify()** can detect violations supported by Spring Modulith checks, such as circular dependencies or references to unexposed implementations. It validates **source structure**, while traces/entry spans provide **runtime** evidence; use both.

If you add **spring-modulith-docs** to the test classpath, you can generate the module graph with **Documenter**:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentationTests {

    @Test
    void generateModuleGraph() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
        new Documenter(modules).writeModulesAsPlantUml();
    }
}
~~~

Artifacts are generated in the location determined by your test version/configuration. Compare a module graph showing **orders → catalog** against the trace for calling **POST /orders**. A module dependency present in source without a corresponding span can happen because that branch was not executed, the call bypassed the proxy, sampling dropped the trace, or instrumentation/collector setup is incomplete. Never equate **source edges** with **runtime edges**.

## 8. Understanding Conditions and Limits of Automatic Instrumentation

To ensure a call into `catalog` can produce a module entry span, check each condition in order:

| Condition | Why it is required | How to verify |
| --- | --- | --- |
| Module is detected by Spring Modulith | The framework must know module boundaries and which beans belong to each module. | **ApplicationModules.of(...).verify()**, Actuator module metadata. |
| Target is a Spring bean | Bean post-processors/aspects operate on Spring-managed objects. | Inject **CatalogFacade** via constructor; avoid **new CatalogFacade()**. |
| API is part of the module's public surface | Modulith observes module API components. | **CatalogFacade** resides in the root package or a valid named interface. |
| Call passes through the proxy | The interceptor needs a chance to intercept the method invocation. | Do not draw conclusions from self-invocation or private methods. |
| Observability integration is present | Without Modulith observability, only business logic executes. | Check **starter-insight**/matching artifacts on the runtime classpath. |
| Observation handler is active | Observations must be translated into spans. | Inspect **ObservationRegistry** and tracing handlers. |
| Tracing pipeline is ready | SDK/exporter/sampler determine whether spans are exported. | Test with an in-memory exporter before checking the backend. |

**Limitations to keep in mind:** Spring AOP has constraints around final classes/methods, non-proxied methods, self-invocation, and bypassed proxies. If a module API is an interface with multiple implementations, check the proxy type and actual injection point. **Never change the visibility of business classes solely to increase span counts**; instrumentation should reflect real boundaries.

A bean inside **catalog.internal** might still be called via an architectural violation, yet Spring Modulith does not guarantee a module entry span for such a call. Fix boundary violations first before adding observability assertions.

## 9. Writing an Integration Test to Verify the Module Entry Span

Instead of relying on a network collector in every test, use **InMemorySpanExporter** from the OpenTelemetry SDK. The following example applies only to the **micrometer-tracing-bridge-otel** option; with Brave, use its corresponding span collection mechanism.

Add test-classpath dependencies:

~~~xml
<dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-sdk</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-sdk-testing</artifactId>
    <scope>test</scope>
</dependency>
~~~

In **src/test/java/com/example/shop/InMemoryTracingConfig.java**:

~~~java
package com.example.shop;

import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.testing.exporter.InMemorySpanExporter;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.SimpleSpanProcessor;
import io.opentelemetry.sdk.trace.samplers.Sampler;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration(proxyBeanMethods = false)
public class InMemoryTracingConfig {

    @Bean
    InMemorySpanExporter testSpanExporter() {
        return InMemorySpanExporter.create();
    }

    @Bean(destroyMethod = "close")
    SdkTracerProvider testTracerProvider(InMemorySpanExporter exporter) {
        return SdkTracerProvider.builder()
                .setSampler(Sampler.alwaysOn())
                .addSpanProcessor(SimpleSpanProcessor.create(exporter))
                .build();
    }

    @Bean
    @Primary
    OpenTelemetry testOpenTelemetry(SdkTracerProvider provider) {
        return OpenTelemetrySdk.builder()
                .setTracerProvider(provider)
                .build();
    }
}
~~~

**Essential requirement:** The Micrometer Tracing bridge in the ApplicationContext must use the exact **OpenTelemetry SDK** wired to **InMemorySpanExporter**, and **ObservationRegistry** must have a tracing observation handler. **@Primary** only prioritizes a bean during injection; if the project creates another provider/exporter through auto-configuration, adjust configuration per your Boot version and disable network exporters in tests. Creating an in-memory exporter without wiring it into the real tracing pipeline will leave the span list empty.

In **src/test/resources/application-test.yml**, set sampling to 100% and disable network exporters depending on your version/stack. For applications with custom export config, verify no telemetry leaves the test machine:

~~~yaml
management:
  tracing:
    sampling:
      probability: 1.0
~~~

Create the integration test **src/test/java/com/example/shop/ModuleEntrySpanTests.java**:

~~~java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;

import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.sdk.testing.exporter.InMemorySpanExporter;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
@Import(InMemoryTracingConfig.class)
class ModuleEntrySpanTests {

    @Autowired MockMvc http;
    @Autowired InMemorySpanExporter exporter;

    @Test
    void recordsCatalogModuleEntry() throws Exception {
        exporter.reset();

        http.perform(post("/orders").param("sku", "SKU-1"))
                .andExpect(status().isOk())
                .andExpect(content().string("ACCEPTED"));

        assertThat(exporter.getFinishedSpanItems())
                .anySatisfy(span -> {
                    String moduleId = span.getAttributes()
                            .get(AttributeKey.stringKey("module.identifier"));
                    assertThat(moduleId).isEqualTo("catalog");
                });
    }
}
~~~

When testing on a specific version, check that **module.identifier** is recorded as a string span attribute as described in that version's docs. This test does not lock in a specific span name; it locates the **catalog module entry span** via its tag. If the integration setup runs requests asynchronously or exports spans via **BatchSpanProcessor**, wait for span completion with an explicit timeout before asserting; the example configuration uses **SimpleSpanProcessor**, which exports synchronously when a span ends.

**Deeper verification:** after locating the catalog span, also assert **module.invocation-type** and **module.method** if your version records those attributes; compare the catalog span's `traceId` against the corresponding HTTP request span. Do not force **parentSpanId** to equal the HTTP span if valid intermediate spans exist.

In the examples, test classes and test configurations are illustrations for integrating into a real Spring Boot project; they do not imply this lesson has already executed the app or verified every auto-configuration of an unknown version.

## 10. Extension: Module Entry Spans with Asynchronous Event Listeners

Enterprise systems commonly feature a flow where **orders** publishes **OrderPlaced** and **billing** handles the event. With Spring Modulith, instrumenting event listener entry can produce spans with **module.invocation-type** set to **event listener** depending on your chosen version's support. When using **@ApplicationModuleListener**, remember that delivery can be asynchronous and post-transaction commit.

~~~mermaid
sequenceDiagram
    participant H as HTTP
    participant O as orders
    participant E as Event infrastructure
    participant B as billing
    H->>O: placeOrder
    O->>E: publish OrderPlaced
    E-->>B: deliver event after commit/async
    B->>B: handle OrderPlaced
    Note over E,B: Context may break across thread/commit boundaries
~~~

The **billing** module entry span may appear in a separate trace if context is lost across an executor, transaction callback, or replay. This does not necessarily mean the event was lost or the architecture is wrong. When diagnosing:

1. Verify the listener actually ran and whether the publication completed or is still pending.
2. Check whether the tracing handler/exporter created a span for the listener.
3. Compare traceId/parent spans or links between publisher and consumer, and identify the **actual thread and executor**.
4. For tasks running in the same process, use **ContextPropagatingTaskDecorator** (Spring Framework 6.1+ and **io.micrometer:context-propagation**) on the executor actually receiving the task.
5. For post-commit events, check whether the original context has already gone out of scope. With a message broker or retry/replay after restart, propagate context via message headers or use span links/correlation IDs; the old `ThreadLocal` no longer exists.

Do not assume every async span must be a direct child of the HTTP request. Traces and event IDs can be linked in a model suited to the real execution flow and lifecycle.

## 11. Distinguishing Actuator/Module Graph, Spans, and Event Metrics

Spring Modulith gives us three complementary kinds of data:

| Source | Questions it answers | What it does not answer on its own |
| --- | --- | --- |
| **ApplicationModules / Documenter / /actuator/modulith** | Which modules exist, and which dependencies are detected? | Did a call actually run in this request? |
| **Module entry spans** | Which API/module methods were entered during a traced scenario? | All source dependencies and all unexecuted branches? |
| **Event publication metrics / registry** | Which events were published, how many per event type; processing state if registry is supported? | Whether trace context remained connected across async? |

A module graph having an **orders → catalog** edge without showing a catalog entry span may occur because the test request did not hit the branch calling catalog or instrumentation is missing. A **catalog** span appearing in a trace also does not prove all module boundary rules are obeyed. Maintain both layers of verification: **static architecture** and **runtime observation**.

If you notice spans with hard-to-read names or inaccurate tags, inspect **ModulithObservationConvention** (if your version provides this SPI) and Micrometer conventions before customizing. Changing conventions can break old dashboards/tests expecting prior span names; document which key names the project standardizes on, lock versions, and add regression tests.

## 12. Troubleshooting Common Errors

| Symptom | Likely cause | How to check |
| --- | --- | --- |
| **/actuator/modulith** returns 404 | Missing Actuator/Modulith actuator, endpoint not exposed, or different URL/context path. | Check dependencies, endpoint exposure, and Spring Security. |
| Graph shows `catalog` but trace has no `catalog` entry | API placed in internal package, called without Spring proxy, or instrumentation not enabled. | Inspect package structure, injection point, runtime classpath. |
| HTTP span exists but no module entry span | Missing Modulith observability or bean post-processor/interceptor not applied. | Check starter, detected modules, and actual bean/API. |
| Counters appear but no spans | Metric handler present, tracing handler/bridge/sampler/exporter missing or misconfigured. | Test with in-memory exporter, check **Tracer.currentSpan()**. |
| Spans appear in tests but collector is empty | OTLP endpoint, protocol, TLS, authentication, or exporter not working. | Read exporter logs, collector logs, and test network connectivity. |
| Listener appears in a different trace | Context lost across thread switch, post-commit, or replay. | Check executor, context propagation, message carrier. |
| Span lacks **module.identifier** | Viewed span is not a module entry span, or convention/version differs. | Inspect raw attributes, distinguish HTTP/JDBC spans from module spans. |
| Span/module names differ from expected | Changed module display name, conventions, or Modulith version. | Compare against module graph and API docs for current version. |
| Test exporter empty despite service returning OK | Test SDK not used by bridge, span unfinished, or sampler dropped it. | Check injected bean/provider/handler and span status. |
| Duplicate spans with same meaning | Auto instrumentation and **@Observed**/custom **@Aspect** measure the same API. | Find overlapping instrumentation and pick one boundary to observe. |

### Reproducible Debugging Workflow

1. Pin revision, active profile, dependency versions, and sampling; use a repeatable request.
2. Run **ApplicationModules.verify()**, checking the API package and the `orders → catalog` relationship.
3. Call **CatalogFacade** directly via a Spring bean; if no entry span appears, check Modulith instrumentation.
4. Confirm `ObservationRegistry` has a tracing handler, the bridge uses the right SDK, and the exporter receives spans.
5. If the in-memory exporter receives spans while the external collector does not, shift focus to network/exporter/collector checks.
6. If async events are added, separate **unprocessed event** bugs from **processed but disconnected trace** bugs.
7. After fixing, re-run the same test, comparing span tags/trace links and business outcomes.

Never "fix" issues by permanently raising production sampling to 100% or deleting span assertions. When inspecting telemetry containing user data, avoid putting **orderId**, **email**, or **traceId** into high-cardinality metric labels, limit trace/log retention, and enforce access control.

## 13. Extended Exercises and Acceptance Criteria

### Exercises

1. Add a **shipping** module and a public **ShippingFacade** API. Have **orders** call **catalog** and **shipping** sequentially; compare the module graph and trace after an HTTP request.
2. Temporarily move **CatalogFacade** from the root package to **catalog.internal** in a controlled test branch; run **ApplicationModules.verify()** and observe instrumentation behavior. Revert to keep the valid design.
3. Use **InMemorySpanExporter** to verify **module.identifier=catalog**. Add an assertion for **module.invocation-type** for your version and avoid pinning the display span name if it is an implementation detail.
4. Enable the **OrderPlaced** event with a **billing** listener. Verify event execution, matching publication counters, and listener module entry spans if supported by instrumentation.
5. Switch the listener to async, test a context decorator on the exact executor, and compare before/after; note conditions where after-commit or replay may require span links instead of a direct parent.
6. Switch from the OTel bridge to Brave in an isolated test branch with a matching BOM, use an appropriate exporter/test handler, and compare span names/tags and trace relationships.

### Acceptance Table

| Criterion | Evidence to keep | Expected result |
| --- | --- | --- |
| Module structure | **ApplicationModules.verify()** and module graph | Recognizes **orders**, **catalog**, and valid dependencies |
| Module API call | POST **/orders?sku=SKU-1** | HTTP 200, **ACCEPTED**, CatalogFacade method executes |
| Modulith instrumentation | Raw span attributes | **catalog** module entry span present |
| Tracing pipeline | InMemorySpanExporter or test collector | Finished span present with valid traceId |
| Trace relationship | Parent/span link or same trace per scenario | HTTP → module relationship clearly explained |
| Events (if extended) | Publication state, listener logs/traces | Event processed properly; delivery not confused with trace |
| Security and operations | Actuator exposure, sampling, labels | No sensitive data leaked, no unreasonable cardinality growth |

### Self-Check Questions

1. Why does calling **CatalogFacade** through a Spring bean produce a module entry span, while **new CatalogFacade()** cannot rely on the same instrumentation?
2. What do **module.identifier**, **module.invocation-type**, and **module.method** help explain about a trace?
3. Why might **/actuator/modulith** display modules while the collector still shows no spans?
4. Why does an incremented **module.events.published** counter not guarantee the listener has a span connected to the publisher?
5. When a span only shows up in the test exporter and not in Jaeger/Tempo, which layer should you investigate?
6. With a post-commit **@ApplicationModuleListener**, why might a properly configured decorator still miss the original parent span?
7. When does changing **ModulithObservationConvention** break dashboards or assertions?

**Deliverables:** the two-module sample application, source graph and boundary verification test, Modulith observability configuration with Micrometer Tracing, sample HTTP request, **catalog** module entry span with matching attributes, exporter test, and before/after evidence table (if troubleshooting was needed). By completing this, you enable and verify **module entry spans** to connect application module design with actual observed behavior in Spring Boot.
