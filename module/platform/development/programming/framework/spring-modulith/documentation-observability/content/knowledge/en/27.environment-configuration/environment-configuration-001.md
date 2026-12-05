# Local Profile for Easy-to-Inspect Observability

> **Chapter:** Environment Configuration  
> **Scope:** Spring Modulith — generating application module boundary documentation, verifying the module graph, and observing inter-module interactions in a Spring Boot application.  
> **Goal:** Provide a `local` environment with sufficient signals to inspect architecture, Actuator, metrics, and traces, while still being able to start up without an external monitoring system.

## 1. The Problem: Observing Modules Directly on a Development Machine

Suppose a Spring Boot application `store` has three application modules:

- `catalog`: manages products;
- `orders`: accepts orders and publishes the `OrderPlaced` event;
- `billing`: listens to the event and creates invoice-generation work.

A developer changes how the `billing` module interacts with `orders`. Before promoting the change to a shared environment, the following questions need to be answered:

1. **Architecture:** Which modules does `billing` depend on? Does it access `internal` classes of another module or introduce a dependency cycle?
2. **Runtime state:** Does Actuator list the modules and their relationships accurately?
3. **Events:** Does creating an order publish `OrderPlaced`? Can processing counts be seen in metrics or logs?
4. **Request path:** Does an HTTP request flowing through `orders` and then to `billing` produce useful trace information?
5. **Asynchronous execution:** If the listener runs on another executor, is the trace context propagated?

A **`local` profile** should make these checks easy by enabling the necessary observation points, tagging the environment, logging correlation IDs, and preferring loopback addresses. The configuration only takes effect when the profile is actively enabled.

Four layers should be clearly distinguished:

| Verification Layer | Tool | Question Answered |
|---|---|---|
| Static structure | `ApplicationModules.verify()` | Are module boundaries and dependencies valid? |
| Documentation | `Documenter`, PlantUML, Module Canvas | What do the module graph and published APIs look like? |
| Runtime state | `/actuator/modulith`, `/actuator/metrics` | Which modules and meters does the running application expose? |
| Transaction observability | Logs with trace IDs, tracing exporter, dashboard | How does an interaction travel across modules and threads? |

**Note:** Documentation generation and structural testing happen at build/test time. A profile only manages runtime configuration; enabling the `local` profile does not automatically generate diagrams and does not replace `modules.verify()`.

## 2. Preparing the Appropriate Dependencies

The example targets a project using **Spring Boot 3.x**, **Spring Modulith 1.x**, and Micrometer. Pin the Spring Modulith version via a BOM compatible with the Spring Boot version in use; if the application uses Spring Boot 4 / Spring Modulith 2, cross-check the dependencies and property names against the corresponding version's documentation.

In `pom.xml` (only the snippets to merge into a POM that already has a Spring Boot parent or BOM):

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.modulith</groupId>
            <artifactId>spring-modulith-bom</artifactId>
            <version>1.4.5</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <!-- Demo HTTP endpoint and actuator -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <!-- Module observability integration and Modulith Actuator endpoint -->
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-insight</artifactId>
    </dependency>

    <!-- Expose metrics in Prometheus format at /actuator/prometheus -->
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>

    <!-- In-process tracing and correlation IDs in logs -->
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-otel</artifactId>
    </dependency>

    <!-- Architecture verification and documentation generation during tests -->
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-docs</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

The version `1.4.5` above only illustrates how to pin a BOM release on the 1.x branch; **do not treat this as a default compatible pairing for every Boot 3.x release**. In a real project, choose the BOM recommended for your Spring Boot version, align all Spring Modulith dependencies, and verify dependency resolution.

Each component has a distinct role:

- `spring-modulith-starter-insight` integrates observability capabilities and helps surface Modulith information via Actuator; this is a key dependency if you want to inspect module boundaries at runtime.
- `spring-boot-starter-actuator` provides the endpoint, health, and metrics infrastructure.
- `micrometer-registry-prometheus` provides the Prometheus scrape format; without this registry, the `prometheus` endpoint will not exist even if exposure is configured.
- `micrometer-tracing-bridge-otel` bridges Micrometer Observation with OpenTelemetry tracing; **it does not create a trace-viewing UI on its own**. Sending traces to a collector requires adding a separate exporter and collector.
- `spring-modulith-starter-test` and `spring-modulith-docs` are for architecture tests and documentation generation. They are not meant to be enabled by the `local` profile.

To observe flow from HTTP down to modules, the application must have a real business flow that emits calls or events. Having observability dependencies without any interactions may leave module-related metrics and spans empty.

## 3. Separating Shared Configuration and Local Configuration

Keep shared configuration concise in `src/main/resources/application.yml`:

~~~yaml
spring:
  application:
    name: store-modulith

management:
  endpoints:
    web:
      exposure:
        include: health,info
~~~

Create `src/main/resources/application-local.yml`:

~~~yaml
server:
  address: 127.0.0.1
  port: 8080

management:
  server:
    address: 127.0.0.1
    port: 8081

  endpoints:
    web:
      exposure:
        include: health,info,modulith,metrics,prometheus

  endpoint:
    health:
      show-details: always

  metrics:
    tags:
      application: store-modulith
      environment: local

  tracing:
    sampling:
      probability: 1.0

logging:
  level:
    com.example.store: DEBUG
    org.springframework.modulith: INFO
  pattern:
    level: "%5p [traceId=%X{traceId:-},spanId=%X{spanId:-}]"
~~~

**Purpose of each configuration group:**

| Configuration | Why is it useful for local inspection? |
|---|---|
| `server.address=127.0.0.1` | The demo HTTP server listens only on the development machine. |
| `management.server.port=8081` | Separates management endpoints from the business API running on port 8080. |
| `management.server.address=127.0.0.1` | Allows Actuator access only from the loopback interface of the host running the application. |
| `exposure.include=...` | Exposes exactly the endpoints needed for manual inspection. |
| `management.endpoint.health.show-details=always` | Displays full health details during testing; apply locally only. |
| `management.metrics.tags.environment=local` | Adds a tag to identify metrics originating from the development environment. |
| `management.tracing.sampling.probability=1.0` | Collects all eligible traces created locally, convenient for low-traffic testing. |
| `logging.pattern.level` | Adds trace ID / span ID to log lines if tracing is active and the log layout supports MDC. |

Choosing port 8081 is just an example convention and can be replaced with any free port. The address `127.0.0.1` applies within the **process's network namespace**: when running the application inside Docker/containers and accessing it from the host, consider appropriate bind addresses and port mappings. Do not copy this exposure configuration or sampling rate verbatim into production.

**Activating the profile:** Spring Boot automatically loads `application-local.yml` when the `local` profile is active. There is no need to declare `spring.profiles.active` inside `application-local.yml` itself.

You can run the packaged application with:

~~~bash
java -jar target/store-modulith.jar --spring.profiles.active=local
~~~

Or using the Spring Boot Maven Plugin:

~~~bash
mvn spring-boot:run -Dspring-boot.run.profiles=local
~~~

Adjust the JAR name to match the actual artifact name. During startup, the logs should confirm that the `local` profile is active and that application port 8080 and management port 8081 are listening. In development environments with multiple profiles, avoid accidentally activating `prod` at the same time, which can override properties according to configuration loading order.

## 4. Quick Verification with Actuator

After starting the application with the `local` profile, use a terminal on the machine running the application:

~~~bash
curl -i http://127.0.0.1:8081/actuator/health
curl -i http://127.0.0.1:8081/actuator
curl -i http://127.0.0.1:8081/actuator/modulith
curl -i http://127.0.0.1:8081/actuator/metrics
curl -i http://127.0.0.1:8081/actuator/prometheus
~~~

Results to verify:

1. `/actuator/health` returns the application status (typically `UP` when health indicators are healthy).
2. `/actuator` lists links to exposed endpoints, depending on discovery and security configuration.
3. `/actuator/modulith` returns the module model recognized by Spring Modulith at runtime.
4. `/actuator/metrics` returns the list of registered Micrometer meter names.
5. `/actuator/prometheus` returns metrics in Prometheus text format if the registry is installed.

With a model containing `orders` and `billing`, the output of `/actuator/modulith` might look like this (abbreviated to illustrate meaning; exact structure depends on version):

~~~json
{
  "orders": {
    "displayName": "Orders",
    "basePackage": "com.example.store.orders",
    "dependencies": []
  },
  "billing": {
    "displayName": "Billing",
    "basePackage": "com.example.store.billing",
    "dependencies": [
      {"target": "orders", "types": ["USES_COMPONENT"]}
    ]
  }
}
~~~

Here `orders` and `billing` are **logical identifiers**. `basePackage` indicates where the code resides. Changing a package does not necessarily change the module ID if an explicit ID has been declared. The relationship `types` are computed from code by the tooling rather than hardcoded based on architectural intent.

If an endpoint returns 404, check in order: whether you hit port 8081, whether the `local` profile is active, whether `spring-modulith-starter-insight` is on the classpath, and whether `modulith` is included in exposure. If HTTP 401/403 is returned, check Spring Security rules rather than concluding the endpoint was not created.

## 5. Creating Sample Interactions to Observe Metrics and Traces

Actuator is only meaningful when the application actually produces interactions. Below is a simple test layout in direct subpackages under the root `com.example.store`.

~~~text
com.example.store
├── StoreApplication.java
├── orders
│   ├── OrderService.java
│   ├── OrderPlaced.java
│   └── OrderDemoController.java
└── billing
    └── BillingListener.java
~~~

For convenience, the bootstrap class sits in `com.example.store`:

~~~java
package com.example.store;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class StoreApplication {
    public static void main(String[] args) {
        SpringApplication.run(StoreApplication.class, args);
    }
}
~~~

In `orders/OrderPlaced.java`:

~~~java
package com.example.store.orders;

public record OrderPlaced(String orderId) {}
~~~

In `orders/OrderService.java`:

~~~java
package com.example.store.orders;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private static final Logger log =
        LoggerFactory.getLogger(OrderService.class);

    private final ApplicationEventPublisher publisher;

    public OrderService(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    public void create(String orderId) {
        log.info("Accepting order {}", orderId);
        publisher.publishEvent(new OrderPlaced(orderId));
    }
}
~~~

In `orders/OrderDemoController.java`:

~~~java
package com.example.store.orders;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/demo/orders")
public class OrderDemoController {
    private final OrderService service;

    public OrderDemoController(OrderService service) {
        this.service = service;
    }

    @PostMapping("/{id}")
    public ResponseEntity<Void> create(@PathVariable String id) {
        service.create(id);
        return ResponseEntity.accepted().build();
    }
}
~~~

In `billing/BillingListener.java`:

~~~java
package com.example.store.billing;

import com.example.store.orders.OrderPlaced;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {
    private static final Logger log =
        LoggerFactory.getLogger(BillingListener.class);

    @EventListener
    public void on(OrderPlaced event) {
        log.info("Billing received order {}", event.orderId());
    }
}
~~~

In this example, `@EventListener` runs **synchronously** under Spring's default behavior when no async executor is configured for the event multicaster. Therefore, logs in `OrderService` and `BillingListener` typically share the same HTTP request thread and trace context. This provides a simple baseline before testing propagation across another thread.

Trigger a request:

~~~bash
curl -i -X POST http://127.0.0.1:8080/demo/orders/ORD-1001
~~~

Expected results:

- HTTP 202 Accepted from the controller.
- Logs `Accepting order ORD-1001` and `Billing received order ORD-1001`.
- If tracing is active, logs include `traceId` and `spanId`; lines from the same operation can share a trace ID, while span IDs may differ when each processing segment has its own span.
- In `/actuator/metrics`, HTTP meters typically appear after a request, whereas module/event meters **appear only when the version, dependencies, and supported instrumentation points have observed actual activity**.

Note: `billing` depends on the public type `OrderPlaced` in the API package of `orders`, without accessing classes in `orders.internal`. Switching the listener to `@ApplicationModuleListener` is not a one-to-one drop-in replacement: that annotation carries transactional and asynchronous event-handling semantics; it requires a committed transaction context and appropriate executor configuration.

## 6. Reading Metrics Properly

List the currently available meters:

~~~bash
curl -s http://127.0.0.1:8081/actuator/metrics
~~~

Example query for a common HTTP server meter:

~~~bash
curl -s http://127.0.0.1:8081/actuator/metrics/http.server.requests
~~~

Queries can filter by tag if the meter and tag actually exist:

~~~text
GET /actuator/metrics/http.server.requests?tag=method:POST
~~~

Types of metrics to distinguish:

| Type | Example Observations | Notes |
|---|---|---|
| HTTP | Request count, duration, and status | Reflects the application edge, not the full module graph |
| JVM/process | Heap, threads, CPU, GC | Helps evaluate local environment performance |
| Event/module | Published events, invocations, or processing at module boundaries | Depends on the observability mechanisms provided by your Spring Modulith version |
| Custom business metrics | Orders created, invoices issued | Requires additional application-level instrumentation for business meaning |

Do not assume event metric names are fixed across Modulith versions. The right workflow is to **list meter names first, trigger an event, list again, and inspect the actual meters present**. Some meters are created lazily after the first interaction. If a meter has a `module.identifier` tag, use that tag to correlate with modules; if not, avoid inferring module IDs from Java class names.

Prometheus returns metric names normalized for scraping—for example, dots are converted to underscores. Consequently, names in `/actuator/metrics` may not match the exact names exposed at `/actuator/prometheus`. When building dashboards, pick the exact name format used by your collection system.

### Mini Experiment

1. Open `/actuator/metrics` and record relevant meter names before any action.
2. Send three `POST /demo/orders/{id}` requests with different IDs.
3. Reopen `/actuator/metrics` and check `http.server.requests` (or the equivalent meter for your version), sample counts, and the `uri`, `method`, and `status` tags.
4. Look for any event-related meters/module tags if available; verify the count increase after the interactions.
5. Answer: metrics tell you **how many were processed**; traces tell you **where a single execution went**. These two sources complement each other.

## 7. Two-Level Local Tracing

### Level 1: No Collector Required — Reading Trace IDs in Logs

In `application-local.yml`, `management.tracing.sampling.probability=1.0` makes it easy to inspect traces produced by instrumentation. When `micrometer-tracing-bridge-otel` is present, standard HTTP server observation can create traces/spans, and Logback MDC outputs IDs following this pattern:

~~~text
INFO [traceId=36f0676b7b1d4e6f8a7e9fbe24c12abc,spanId=691dbc5109b905d4] Accepting order ORD-1001
INFO [traceId=36f0676b7b1d4e6f8a7e9fbe24c12abc,spanId=691dbc5109b905d4] Billing received order ORD-1001
~~~

These are **illustrative values**; real IDs are generated per request. If you see `traceId=-` and `spanId=-`, verify the tracing bridge, classpath, whether the processing segment has an active observation/span, and your Logback configuration. If the project defines its own `logback-spring.xml`, `logging.pattern.level` may not control the effective layout; check the pattern in the actual logging configuration.

Logs with trace IDs are a quick way to group log lines, but **they do not substitute for full trace visualization**: to view the span tree, durations, and parent/child relationships, use an exporter together with a trace-capable backend.

### Level 2: Optional OTLP Exporter and Local Collector

Enable this only when an OpenTelemetry OTLP-compatible collector is already listening. Add the dependency:

~~~xml
<dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-exporter-otlp</artifactId>
</dependency>
~~~

Create `src/main/resources/application-local-otel.yml` to keep this capability optional:

~~~yaml
management:
  otlp:
    tracing:
      endpoint: http://127.0.0.1:4318/v1/traces
~~~

Launch with both profiles:

~~~bash
java -jar target/store-modulith.jar --spring.profiles.active=local,local-otel
~~~

In this example, `4318` is the standard port for OTLP/HTTP. The endpoint and exporter must use the same protocol; this configuration cannot deliver successfully to a collector listening only for OTLP/gRPC on `4317`. The collector can forward data to Zipkin, Jaeger, or another trace backend depending on your deployment setup. If no collector is running, enable only `local` to avoid exporter connection errors.

When inspecting traces, check the service name, root HTTP span, internal spans, and module-identifying attributes (if emitted by Spring Modulith instrumentation). Do not assume every version uses the exact same span names or attribute sets; **inspect what is actually emitted**.

## 8. Verifying Context Propagation When Switching to Asynchronous Processing

With synchronous listeners, the trace context usually stays on the same thread. When moving a listener onto an executor or message broker, context propagation must be configured and tested explicitly.

Example executor with `ContextPropagatingTaskDecorator`, available with Spring Framework 6.1+ and the appropriate Micrometer Context Propagation library on the classpath:

~~~java
package com.example.store;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
public class AsyncObservationConfig {

    @Bean("observedExecutor")
    public ThreadPoolTaskExecutor observedExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setThreadNamePrefix("observed-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
~~~

An asynchronous listener using **this exact executor**:

~~~java
package com.example.store.billing;

import com.example.store.orders.OrderPlaced;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;

@Component
public class AsyncBillingListener {
    private static final Logger log =
        LoggerFactory.getLogger(AsyncBillingListener.class);

    @Async("observedExecutor")
    @EventListener
    public void on(OrderPlaced event) {
        log.info("Async billing received order {}", event.orderId());
    }
}
~~~

This option **replaces the synchronous listener in the example**—do not register both `BillingListener` and `AsyncBillingListener` at the same time if you only want to process billing once. When using Spring Modulith's `@ApplicationModuleListener`, you must account for the executor that annotation uses and its transaction-commit semantics rather than assuming the `observedExecutor` bean will be picked automatically.

Cross-check the following:

| Step | Result to Verify |
|---|---|
| HTTP request enters `orders` | Trace ID A is present when the HTTP server span is active |
| `OrderService` publishes the event | Log confirms the request actually published the event |
| `AsyncBillingListener` processes it | Runs on an `observed-*` thread with the matching trace ID |
| Span relationship | Trace backend shows a sensible hierarchy, or logs confirm continuous trace context |
| Module identity | Module IDs correspond to `orders` and `billing` if instrumentation supplies this info |

**Warning on inference:** Two log lines sharing the same `traceId` show they belong to the same trace context; that alone is not enough to prove parent/child span hierarchy or overall business ordering. Inspect spans in the trace backend when you need conclusions about causal relationships. Conversely, setting sampling to 100% does not fix an executor missing context propagation.

If the application uses a message broker, an in-process `TaskDecorator` is not enough: trace headers must be injected on publish and extracted on consume. Propagating context across the network is a separate step.

## 9. Comparing the Module Graph Against Runtime Observations

Actuator lets you inspect the module model of the running application instance; `Documenter` generates documentation for architectural review. Both should rely on the same source code.

Example test using Spring Modulith:

~~~java
package com.example.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleArchitectureTest {

    @Test
    void verifyAndDocumentModules() {
        ApplicationModules modules =
            ApplicationModules.of(StoreApplication.class);

        // Verify dependency cycles and module access constraints.
        modules.verify();

        new Documenter(modules)
            .writeModulesAsPlantUml()
            .writeIndividualModulesAsPlantUml()
            .writeModuleCanvases();
    }
}
~~~

Expected dependency diagram for the example above (arrows indicate source-code dependencies):

~~~mermaid
flowchart LR
    C["catalog"]
    O["orders\npublish OrderPlaced"]
    B["billing\nlisten OrderPlaced"]
    B -->|references type OrderPlaced| O
~~~

`catalog` does not automatically gain an edge merely by being declared as a module. Actual verification reveals which dependencies exist. If `verify()` fails due to accessing an `internal` class or a cycle, fix the source code or module boundaries; architectural violations cannot be cured solely via `application-local.yml`.

Build a before-and-after comparison table for changes:

| Signal | Used to Verify | Pass Condition |
|---|---|---|
| `modules.verify()` | Static constraints | PASS |
| Documenter PlantUML | Module-level nodes/edges | Matches the agreed design |
| `/actuator/modulith` | Runtime module model | IDs, base packages, and dependencies are accurate |
| `/actuator/metrics` | Aggregated metrics | Expected meters appear after interactions |
| MDC logs | Local correlation | Trace IDs are readable along the request flow |
| Trace backend (if enabled) | Path and duration | Spans and context match test operations |

## 10. When the Local Profile Shows No Data

| Symptom | Common Cause | How to Check |
|---|---|---|
| `/actuator/modulith` returns 404 | Missing insight/Actuator, inactive profile, or endpoint not exposed | Check dependencies, active profile, `/actuator`, and port 8081 |
| `/actuator/prometheus` returns 404 | Missing Prometheus registry | Check `micrometer-registry-prometheus` |
| `/actuator/metrics` lacks event meters | No event emitted yet, version does not instrument that point, or missing dependency | Trigger a request first, check actual meter names and your version's observability support |
| Logs show `traceId=-` | No active span, missing bridge, or logging layout does not print MDC properly | Check classpath and correlation on an HTTP request |
| Tracing backend has no data | Exporter not configured, collector not running, or wrong protocol/address | Check `local-otel` profile, port 4318, collector status, and exporter logs |
| Async listener loses trace ID | Executor does not propagate context | Confirm the decorator is applied to the **exact executor** used by the listener |
| Module test PASSES but runtime differs | Comparing wrong build/profile, classpath layout, or module discovery | Compare the running build, actual IDs, and base packages |
| Container cannot reach Actuator from host | Bound to `127.0.0.1` inside container | Adjust port mapping and bind address for your network context |
| Traces exist but no "module span" appears | No instrumented module call/interaction occurred, or version uses a different span model | Check the real execution path and your version's observability docs |

## 11. Acceptance Checklist

Complete the lab when you can demonstrate:

- The application starts with the `local` profile and logs confirm the profile is selected.
- The HTTP API serves on port 8080; Actuator serves over loopback on port 8081.
- `/actuator/health` is accessible; `/actuator/modulith` lists the running modules.
- `ApplicationModules.verify()` PASSES and `Documenter` generates diagrams/Canvases from the source structure.
- Sending a test order creation request produces logs in both `orders` and `billing`.
- `/actuator/metrics` reflects requests; if module/event meters are supported, verify the additional data emitted by interactions.
- Logs include meaningful trace IDs when instrumentation creates spans; the `local-otel` profile can be enabled if using a tracing backend.
- If testing an async listener, verify the executor used propagates context and traces are not unintentionally broken.
- The `local` profile is not enabled by default in production deployments; production exposure, log levels, and sampling settings are managed separately.

**Self-assessment questions:**

1. Why can `application-local.yml` help observe metrics and traces, yet cannot replace the `ApplicationModules.verify()` test?
2. Why does the presence of `http.server.requests` not prove that `orders → billing` communication works properly?
3. For the same request, how do you distinguish between a missing span due to lack of instrumentation versus context failing to propagate across an executor?
4. Why should OTLP collector settings be separated into an optional `local-otel` profile instead of included in every local run?

## 12. References

- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): endpoint exposure and access.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer Observation and tracing.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Actuator, observability, and module-related signals.
- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html): module graph, PlantUML, and Module Canvas.
- [Spring Framework — Task Execution](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `@Async`, task executors, and asynchronous configuration.

> **Remember:** The `local` profile helps create a repeatable observability environment. Treat the **module model**, **operational metrics**, and **trace context** as three complementary pieces of evidence; each piece only confirms what it directly measures.
