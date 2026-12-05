# Module Span Not Created

> **Chapter:** Troubleshooting  
> **Technologies:** Spring Modulith, Spring Boot Actuator, Micrometer Observation/Tracing  
> **Scenario:** The application has a valid module graph and completes business processing successfully, yet no interaction span appears between application modules.

## 1. Identify the Exact Issue

Spring Modulith supports observing interactions between **application modules** by intercepting calls entering Spring components that belong to a module's exposed API. When integrated with Micrometer Observation/Tracing, eligible interactions can appear as a **module entry span** in traces. The span typically carries metadata such as `module.identifier`, `module.name`, `module.method`, and `module.invocation-type`; exact keys depend on the Spring Modulith version and active conventions.

However, saying "no module span is created" can refer to at least four distinct situations:

| Observed Signal | Initial Interpretation | Branch to Investigate |
|---|---|---|
| Neither HTTP span nor module span appears | Tracing is not active, or sampling/observability config has an issue | Micrometer, tracer, sampling |
| HTTP span exists, but no module span/attribute | Modulith instrumentation is not enabled, or the call does not go through an observed API Spring bean | Module model, API, Spring AOP |
| Logs show trace ID/span ID, backend shows no trace | Trace may be created locally but not exported, ingested, or displayed | Exporter, collector, UI query |
| Module span exists in sync flow, disconnected in async listener | Context is not propagated across threads, executors, or messages | Context propagation |

**Do not conflate signals:** `/actuator/modulith` returning the module list only confirms the published architectural model. The `module.events.published` metric recording published events does not prove a module entry span was created. Logs containing a trace ID only show that a trace context existed at the logging point; to confirm a **module span**, look for the corresponding span/observation with module metadata.

## 2. How a Module Span Is Created

In a typical module setup, a Spring bean belonging to the `catalog` module's API is called by the `checkout` module through the container:

~~~mermaid
flowchart LR
    H["HTTP request"] --> C["CheckoutController\ncheckout module"]
    C --> S["CheckoutService\ncheckout module"]
    S --> A["CatalogOperations\ncatalog API bean"]
    A --> I["Inventory logic\ncatalog.internal"]
    S -. "Call through Spring bean" .-> O["Modulith observation\nmodule.identifier=catalog"]
    O --> T["Micrometer Tracing"]
    T --> X["Exporter / backend"]
~~~

With this structure, **the call into `CatalogOperations`** is the critical point for verifying a module span: the bean sits in an application module's API, is managed by the container, and is invoked in the business flow. Internal calls within a module to plain Java classes or private methods do not automatically become module entry spans.

In many Spring Modulith versions, API component observation is applied via an interceptor/proxy mechanism on Spring beans. Consequently, creating objects manually with `new`, self-invoking methods on the same instance, or calling non-Spring-bean code can bypass the required interception point. Making a class `public` is not enough; verify that the class is part of a **detected module's API** and that a **Spring bean is actually invoked**.

A module span does not mean every Java method gets its own span. Modulith targets module interaction boundaries, not line-by-line business instrumentation.

## 3. Diagnostic Workflow in Least-Effort Order

~~~mermaid
flowchart TD
    A["Send fixed test request"] --> B{"HTTP span / trace ID present?"}
    B -->|No| C["Check bridge, tracing,\nsampling, and logs/collector"]
    B -->|Yes| D{"Module API bean actually called?"}
    D -->|No| E["Fix call path or test data"]
    D -->|Yes| F{"Module present in\n/actuator/modulith?"}
    F -->|No| G["Check root package,\ndetection strategy, and classpath"]
    F -->|Yes| H{"Insight/observability on\nruntime classpath?"}
    H -->|No| I["Add proper dependency,\nalign BOM"]
    H -->|Yes| J["Check API package,\nSpring proxy, and conventions"]
    J --> K{"Recorded locally but missing in UI?"}
    K -->|Yes| L["Check sampling, exporter,\ncollector, UI filters"]
    K -->|No| M["Minimize case, inspect\nlogs/autoconfiguration"]
~~~

Capture **one piece of evidence** at each step (HTTP response, logs, Actuator JSON, dependency tree, or trace screenshot) before switching branches. This process avoids changing multiple configurations at once without knowing which factor caused the issue.

### Step 1 — Ensure the Request Reaches the Observed Logic

Pick a short, deterministic flow: HTTP → `checkout` → a public API bean of `catalog`. Log before and inside the target method. If the request returns 200 but the target method does not execute due to caching, branching conditions, or mocks, the expected module span will not exist.

### Step 2 — Verify the Module Model Independently of Tracing

Call `/actuator/modulith` or check via `ApplicationModules.of(...).verify()`. Confirm the target module is detected, its base package is right, and the API class resides in the public interface. If the graph omits that module, instrumentation cannot infer the expected boundary either.

### Step 3 — Verify Dependencies on the **Runtime Classpath**

Modulith observability support is required; for instance, `spring-modulith-starter-insight` integrates Actuator and observability. Adding only `spring-modulith-core` or documentation libraries **does not automatically enable** runtime observation interceptors.

To turn Micrometer observations into actual traces, a tracer implementation/bridge and proper exporter configuration are needed. Observing modules and exporting traces are two separate steps: missing either one can leave the backend empty.

### Step 4 — Check Conditions for Method Interception

Check where the bean sits in the module API, how it is instantiated, the actual invocation style, proxies, and version-specific instrumentation behavior. Do not rush to raise sampling or swap collectors when no call actually passes through an observed object.

### Step 5 — Distinguish "Not Created" from "Not Displayed"

Search traces by the specific request just sent, the right service name, the right time window, and `module.identifier`. Searching only for span names containing the word `module` can miss spans due to different naming conventions. Once you confirm a trace ID exists, inspect the exporter, UI filters, and sampling before concluding instrumentation is broken.

## 4. Setting Up a Minimal Reproduction Environment

The examples below use **Spring Boot 3.x and Spring Modulith 1.x** with Maven; dependencies are managed by the Spring Boot parent/BOM and a **compatible Spring Modulith BOM**. Do not hardcode a Modulith version per artifact when the BOM already manages versions.

In `pom.xml`, add the needed dependencies to your existing `dependencies` section:

~~~xml
<dependencies>
    <!-- HTTP API to create a reproducible request -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <!-- Actuator, module graph, and Modulith instrumentation -->
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-insight</artifactId>
        <scope>runtime</scope>
    </dependency>

    <!-- OpenTelemetry tracer bridge for Spring Boot 3 -->
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-otel</artifactId>
    </dependency>

    <!-- Testing the application model; does not replace runtime instrumentation -->
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

In Spring Modulith 1.x releases, the standalone observability artifact is usually named `spring-modulith-observability`; in some 2.x releases, this module is split into artifacts such as `spring-modulith-observability-core`. Using `spring-modulith-starter-insight` compatible with your running version reduces the risk of artifact naming mismatches. Do not pair Spring Boot 3 with Spring Modulith 2 by swapping a single dependency; check the compatibility matrix and adjust configuration for your actual branch.

You can inspect the dependency tree without editing code:

~~~bash
mvn dependency:tree -Dincludes=org.springframework.modulith
mvn dependency:tree -Dincludes=io.micrometer
~~~

**What to look for:** the insight and observability artifacts are present at runtime, and multiple conflicting Modulith versions are not pulled into the same application. The `spring-modulith-docs` dependency is for generating Module Canvas/PlantUML during tests; having `docs` without `insight`/`observability` is not enough to create runtime spans.

### Configuring the Local Profile

In `src/main/resources/application-local.yml`:

~~~yaml
spring:
  application:
    name: shop-modulith

management:
  endpoints:
    web:
      exposure:
        include: health,info,modulith,metrics
  tracing:
    sampling:
      probability: 1.0

logging:
  pattern:
    level: "%5p [traceId=%X{traceId:-},spanId=%X{spanId:-}]"
  level:
    com.example.shop: DEBUG
~~~

Enable these verbose settings only locally or in access-restricted test environments. 100% sampling eliminates a common cause of dropped traces; it should not be used as the default production setting. When a trace arrives from upstream, a *parent-based* sampler can also inherit the parent's unsampled decision. To test independently, send a fresh request **without upstream trace headers**.

Start the application:

~~~bash
mvn spring-boot:run -Dspring-boot.run.profiles=local
~~~

If using PowerShell, quote the Maven argument if needed to prevent the shell from misparsing it:

~~~powershell
mvn spring-boot:run "-Dspring-boot.run.profiles=local"
~~~

### Choosing a Clear Module Model

~~~text
src/main/java/com/example/shop/
├── ShopApplication.java
├── checkout/
│   ├── CheckoutController.java
│   └── CheckoutService.java
└── catalog/
    ├── CatalogOperations.java       # API bean of the catalog module
    └── internal/
        └── InventoryState.java
~~~

With default detection, `checkout` and `catalog` are two direct sub-packages of the `com.example.shop` root; each package can become an application module. Typically, public types in a module's base package form that module's default API.

Create the bootstrap class in the parent package `com.example.shop`:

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

Create the API bean in `catalog/CatalogOperations.java`:

~~~java
package com.example.shop.catalog;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
public class CatalogOperations {
    private static final Logger log =
            LoggerFactory.getLogger(CatalogOperations.class);

    public boolean reserve(String sku) {
        log.info("CatalogOperations.reserve called, sku={}", sku);
        return true;
    }
}
~~~

Create the caller in `checkout/CheckoutService.java`:

~~~java
package com.example.shop.checkout;

import com.example.shop.catalog.CatalogOperations;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {
    private static final Logger log =
            LoggerFactory.getLogger(CheckoutService.class);

    private final CatalogOperations catalog;

    public CheckoutService(CatalogOperations catalog) {
        this.catalog = catalog;
    }

    public String checkout(String orderId) {
        log.info("Checkout for {}", orderId);
        boolean reserved = catalog.reserve("SKU-001");
        return reserved ? "accepted:" + orderId : "unavailable:" + orderId;
    }
}
~~~

Create the HTTP entry point in `checkout/CheckoutController.java`:

~~~java
package com.example.shop.checkout;

import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/demo/checkouts")
public class CheckoutController {
    private final CheckoutService service;

    public CheckoutController(CheckoutService service) {
        this.service = service;
    }

    @PostMapping("/{id}")
    public String checkout(@PathVariable String id) {
        return service.checkout(id);
    }
}
~~~

Send a request with no trace headers:

~~~bash
curl -i -X POST http://127.0.0.1:8080/demo/checkouts/ORD-1001
~~~

Expected response:

~~~text
HTTP/1.1 200
...
accepted:ORD-1001
~~~

From the logs, confirm both `Checkout for ORD-1001` and `CatalogOperations.reserve called` appear. The method names, URL, and response string are only for reproduction; what matters is that `checkout` **invoked a Spring bean belonging to the `catalog` module's API**. Under proper observability configuration, this call is a candidate for a `catalog` module entry span.

## 5. Verifying the Module Model via Actuator and Tests

If Actuator `modulith` is enabled and exposed over HTTP:

~~~bash
curl -i http://127.0.0.1:8080/actuator/health
curl -i http://127.0.0.1:8080/actuator/modulith
~~~

An illustrative `modulith` response looks like:

~~~json
{
  "catalog": {
    "displayName": "Catalog",
    "basePackage": "com.example.shop.catalog",
    "dependencies": []
  },
  "checkout": {
    "displayName": "Checkout",
    "basePackage": "com.example.shop.checkout",
    "dependencies": [
      {
        "target": "catalog",
        "types": ["USES_COMPONENT"]
      }
    ]
  }
}
~~~

In practice, ordering, display names, and types may vary depending on code layout. Confirm that the **ID `catalog` exists**, `basePackage` is right, and the `checkout → catalog` dependency is detected when code references the target module's bean.

You can add a structural test:

~~~java
package com.example.shop;

import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleStructureTest {

    @Test
    void modulesAreDetectedAndValid() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
        modules.verify();

        boolean hasCatalog = modules.stream()
                .anyMatch(module ->
                    module.getIdentifier().toString().equals("catalog"));

        assertTrue(hasCatalog);
    }
}
~~~

This test proves the model contains the module and validates basic architectural rules supported by Spring Modulith; **it does not prove a module span was created**. To test spans, execute a call with actual instrumentation/tracing or add an observation integration test suited to your version.

If `/actuator/modulith` does not contain `catalog`, check:

1. Location of `ShopApplication`: the parent package must enclose the desired modules.
2. `spring.modulith.detection-strategy`: if set to `explicitly-annotated`, packages intended as modules must declare the corresponding annotation.
3. Package organization: modules nested deeply under another package may be detected differently under the active strategy.
4. Module metadata and package scanning after moving classes into new packages.

**Note:** Actuator endpoints can be blocked by Spring Security; HTTP 401/403 differs from HTTP 404. If the deployment separates the management port, use the right port before concluding the endpoint is missing.

## 6. Checking API Boundaries and Proxies

After confirming the module model is valid, this is usually the most important branch when **HTTP spans exist but module spans do not**.

### 6.1. Is the Bean in the Module API or Internal Package?

A commonly misunderstood layout:

~~~text
catalog/
├── CatalogOperations.java           # Public API
└── internal/
    └── InventoryService.java        # Implementation details
~~~

If code only calls a method on `InventoryService` or an internal helper, do not assume a span will appear on each of those methods. Spring Modulith targets observing calls through **a module's exposed API**. The default API is usually public types in the base package; additional APIs can be exposed via `@NamedInterface`.

Verify by changing the test flow to `CheckoutService → CatalogOperations.reserve()`. If a span appears along this path but not the previous one, the issue is likely the API/call boundary, and there is no need to change the exporter yet.

### 6.2. Is the Object a Spring-Managed Bean?

This is a call pattern that easily bypasses interceptors:

~~~java
// Incorrect example for observation: manually instantiating the object, bypassing the Spring container.
CatalogOperations catalog = new CatalogOperations();
catalog.reserve("SKU-001");
~~~

And here is the proper usage matching the example:

~~~java
// Constructor-injected Spring bean:
public CheckoutService(CatalogOperations catalog) {
    this.catalog = catalog;
}
~~~

If a class exists on the classpath but is not created by the container as a bean (`@Component`/`@Service` or an equivalent `@Bean`), Modulith's bean observation logic will not automatically recognize a manually instantiated object.

### 6.3. Is the Proxy Being Bypassed?

Cases to review:

- **Self-invocation:** a bean method calls another method on `this`, so certain calls do not pass through the Spring AOP proxy.
- **Private/final methods or final classes:** depending on proxy type and configuration, methods may not be advised as expected.
- **Specially constructed beans:** custom wrappers/proxies, beans initialized too early, or other AOP configurations can interfere with call interception.
- **Execution path never enters the target bean:** mocks, caching, unexecuted event listeners, or returning from a different branch.

Do not rely on `AopUtils.isAopProxy(bean)` as sole proof. A bean can already be a proxy due to `@Transactional` while still lacking Modulith's advice. The practical test is to make a known call from another module to the API bean and observe the span while checking configuration conditions.

## 7. Distinguishing Spans, Metrics, Logs, and Actuator

These signals are frequently misinterpreted as one another:

| Signal | What It Proves | What It Cannot Prove |
|---|---|---|
| `/actuator/modulith` lists `catalog` | Spring Modulith recognizes this module | Calling the module produced a span |
| Log `CatalogOperations.reserve called` | The method executed | The method was instrumented as a module entry span |
| Log contains `traceId` | The thread held a trace context at log time | The current span is a module span |
| `module.events.published` meter increases | An event was published and recorded | A bean's module entry span was exported |
| HTTP span appears | Tracing for HTTP works | Modulith interceptor is working |
| Span has `module.identifier=catalog` | Tracing data exists for the target module | Every method in the module is observed |
| Trace has both HTTP and module spans | Cross-module boundary observation works for this flow | Other async flows also propagate context |

In the trace backend, search by **service name** `shop-modulith`, the time range immediately after the request, and tag/attribute `module.identifier=catalog`. Attributes `module.invocation-type` and `module.method` can help distinguish events from bean methods when supported by your version.

Do not insist that the displayed span name must match one fixed string. Observation conventions can alter span names while preserving module metadata. Inspect attributes and call paths before concluding a span is missing.

## 8. Tracing Bridge, Sampling, and Exporter

### 8.1. Not Even an HTTP Span Exists

If requests succeed without any trace ID, first check tracing dependencies, sampling, and logging configuration. For Spring Boot 3, a common choice is `micrometer-tracing-bridge-otel` combined with Actuator. The tracing bridge and exporter are two distinct pieces: the bridge integrates with Micrometer; the exporter sends spans to storage.

Check three things together:

1. Is an actual tracer implementation on the runtime classpath?
2. Does `management.tracing.sampling.probability` have a value that keeps samples?
3. Does the test request carry trace headers from another system conveying a sampling decision?

If relying solely on MDC logs, verify the application uses an effective logging pattern that prints `traceId` and `spanId`. Custom Logback configs can override `application-local.yml` patterns; missing IDs in logs do not always mean no spans exist at all.

### 8.2. Local Traces Exist, but Backend Is Empty

To view traces in a backend over OTLP/HTTP in Spring Boot 3, add the exporter when a collector is actually running:

~~~xml
<dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-exporter-otlp</artifactId>
</dependency>
~~~

Example in `application-local-otel.yml` (an additional profile):

~~~yaml
management:
  otlp:
    tracing:
      endpoint: http://127.0.0.1:4318/v1/traces
~~~

Start with both profiles while the collector is running:

~~~bash
mvn spring-boot:run -Dspring-boot.run.profiles=local,local-otel
~~~

Port `4318` is typically for OTLP/HTTP; port `4317` is typically for OTLP/gRPC. A backend UI address (Jaeger, Zipkin, Grafana Tempo, etc.) is not necessarily the OTLP ingest URL. Confirm collector configuration and the trace ingestion pipeline.

If testing locally without a collector, configure only the tracing bridge to read logs and leave the exporter disabled when unneeded; once an exporter is on the classpath, watch how your Boot version auto-configures trace export to avoid noisy connection error logs.

**Version differences to remember:**

- The example above uses Spring Boot **3.x**: the common OTLP trace endpoint property is `management.otlp.tracing.endpoint`.
- In Spring Boot **4.x**, current documentation uses newer starters and OTLP property groups, such as `spring-boot-starter-opentelemetry` and `management.opentelemetry.tracing.export.otlp.*`.
- Do not copy dependencies and properties verbatim from another Boot branch without checking your project's version documentation.

### 8.3. Still No Module Span at 100% Sampling?

Sampling only decides which traces are recorded and exported. If a method does not belong to an instrumented API bean, raising sampling from 10% to 100% creates no new measurement points. Conversely, if instrumentation created an observation but the trace was dropped or the exporter failed, the module span may not appear in the backend even though calls and metrics exist.

To test, send a new request with no upstream parent, configure an appropriate sampler, allow time for flush/export, and search traces by the right service/time range. Do not raise sampling to 100% in production just to investigate an issue.

## 9. Event Listeners and Context Propagation: A Special Branch

For events, separate **event published**, **listener executed**, **listener instrumented**, and **trace context reached listener** into four distinct checks.

~~~mermaid
sequenceDiagram
    participant H as HTTP / checkout
    participant O as orders
    participant E as Event publisher
    participant B as billing listener
    participant T as Tracing backend
    H->>O: Create order
    O->>E: publish(OrderPlaced)
    E-->>B: handle event
    B->>T: span (if instrumented)
    Note over E,B: Async requires propagating observation/trace context
~~~

A default synchronous `@EventListener` running on the publisher's thread is generally easier to observe. When switching to `@Async`, `@ApplicationModuleListener`, or another executor/message broker, the following can happen:

- The listener did not run because the transaction has not committed, processing failed, or event conditions did not match.
- The listener ran, but is not covered by the active instrumentation point.
- The listener has a span, but under a different trace ID because context was lost across a thread switch.
- The listener shares the same trace, but its span was dropped by sampling or never sent to the backend.

**Verify the listener actually ran first**, using logs keyed by event ID; then verify module attributes and trace IDs.

### Example Propagating Context Across an Executor

With Spring Framework 6.1+ and compatible Micrometer Context Propagation:

~~~java
package com.example.shop;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
public class AsyncTracingConfig {

    @Bean(name = "tracedExecutor")
    ThreadPoolTaskExecutor tracedExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setThreadNamePrefix("trace-demo-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
~~~

When an `@Async("tracedExecutor")` listener runs, the decorator helps restore observation context on the worker thread. Confirm the listener **is actually using this executor**. With `@ApplicationModuleListener`, asynchronous execution also depends on the listener mechanism and the executor/transaction infrastructure Spring Modulith actually uses; do not assume that annotation automatically picks `tracedExecutor` without corresponding configuration.

With message brokers, an in-process task decorator is not enough: trace headers must be injected into messages on publish and extracted on consume. Compare `traceId`, `parentSpanId`, or span links (depending on the tool's context propagation model), rather than relying merely on seeing the listener's log line.

**Key takeaway:** A broken trace between two execution flows does not necessarily mean "Modulith did not create a module span." Each side may still create its own span while propagation or trace linking is missing.

## 10. Quick Troubleshooting Table

| Symptom | Hypothesis to Check | How to Verify | Resolution |
|---|---|---|---|
| `/actuator/modulith` 404 | Missing insight starter, endpoint unexposed, wrong management port | Check dependencies and `/actuator` | Enable Actuator/insight and proper environment exposure |
| Graph exists, no HTTP trace | Missing/disabled tracing bridge, not sampled | Check runtime dependencies, sampling, MDC logs | Add appropriate tracer, retry with new request |
| HTTP trace exists, no module span | API bean not invoked or Modulith instrumentation missing | Reproduce via `CheckoutService → CatalogOperations` | Fix call path and runtime dependencies |
| Bean executes, no span | Internal bean, self-invocation, unintercepted proxy | Check API package, DI wiring, call stack | Invoke through the module's API bean |
| `module.events.published` increases, no span | Event metrics and module entry spans are distinct signals | Check instrumented listener/bean | Do not treat event metrics as proof of spans |
| Logs have trace ID, backend empty | Wrong exporter/collector, UI filter, or delay | Check OTLP endpoint, exporter logs, service name | Fix export pipeline and trace query |
| Traces appear intermittently | Sampling, upstream parent, low traffic | Repeat fresh requests, inspect sampling config | Temporarily adjust sampling locally |
| Sync module span works, async disconnected | Missing context propagation across executor/broker | Compare trace ID before/after thread hop | Apply appropriate decorator/propagation |
| Span has unexpected module tag | Package refactor changed module ID, different discovery config | Compare Actuator ID and `module.identifier` | Keep logical IDs stable or update config |
| Module attributes lost in backend | Custom observation convention, exporter processor, or filter | Compare raw attributes and pipeline | Inspect convention/processor and tag mapping |
| Works locally, no module span in production | Different dependencies, profiles, sampling, security, or artifact | Compare runtime dependencies and effective config | Standardize build/deployment and verify per environment |

## 11. Regression Testing After the Fix

Save a repeatable verification suite for every module span issue:

1. **Startup check:** the test profile is active, runtime dependencies are complete, and no instrumentation/exporter errors appear in startup logs.
2. **Architecture check:** `ApplicationModules.verify()` passes; `/actuator/modulith` lists the expected modules and base packages.
3. **Business check:** `POST /demo/checkouts/ORD-1001` returns `accepted:ORD-1001`; logs confirm `CatalogOperations.reserve()` executed.
4. **Baseline tracing check:** the HTTP request's trace/logs carry valid IDs in the test environment when sampling permits.
5. **Module span check:** locate the span with `module.identifier=catalog` matching the `reserve` call inside the same trace; verify attributes published by your version.
6. **Exporter check:** if a backend is configured, the trace appears in the backend at the right time, service, and environment; inspect exporter/collector if absent.
7. **Separate async check:** if async listeners exist, confirm they run and trace context/parent relationships propagate properly.

You can use an evidence recording template:

| Check Item | Result Before Fix | Result After Fix |
|---|---|---|
| Module ID / base package | `catalog / ...` | `catalog / ...` |
| API bean invoked | Yes / No | Yes |
| Tracing bridge active | Yes / No | Yes |
| HTTP span | Yes / No | Yes |
| Module span with `module.identifier=catalog` | No | Yes |
| Trace exported | Yes / No / Not configured | Yes if collector present |
| Async listener preserves trace context | Yes / No / Not applicable | Yes if async present |

**Do not declare victory merely because HTTP returns 200 or Actuator returns JSON.** The core completion criterion here is observing a **span for an intentional cross-module call** and clearly explaining which components create and display it.

## 12. Self-Assessment Questions

1. Why can a Spring bean in `catalog.internal` execute normally yet lack the expected module entry span?
2. If `/actuator/modulith` returns `catalog` and `checkout` accurately, why does that not prove runtime observability is enabled?
3. Logs share the same trace ID in controller and service, yet no span carries `module.identifier`. What do you check before modifying the OTLP collector?
4. Why does setting `management.tracing.sampling.probability=1.0` not fix self-invocation?
5. An `@Async` listener logs successful processing, yet uses a new trace ID. Is this an instrumentation, context propagation, or exporter issue? What evidence distinguishes them?

## 13. References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Insight starter, Actuator module, module observation, module entry spans, and event metrics.
- [Spring Modulith 1.4 — Production-ready Features](https://docs.spring.io/spring-modulith/reference/1.4/production-ready.html): `spring-modulith-observability` artifact in the 1.x line.
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): module discovery, API packages, named interfaces.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): tracer, sampling, and exporter for the current Spring Boot release.
- [Spring Boot 3.4 — Common Application Properties](https://docs.spring.io/spring-boot/3.4/appendix/application-properties/): OTLP tracing properties in the 3.x line.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): observation and context propagation across threads.
- [Spring Framework — Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html): relationship among observations, metrics, and traces.

> **Remember:** Diagnose "module span not created" in order: **actual call → module model → API Spring bean → instrumentation → tracing/sampling → exporter/backend → propagation**. Each layer has its own evidence; do not treat missing UI data as sole proof that Modulith failed to create a span.
