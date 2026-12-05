# Sending Traces to Zipkin or OTLP

## 1. Hands-on Project Objectives

Spring Modulith helps structure a Spring Boot application into **application modules**, generate a module graph, and verify dependencies. When interaction observability is enabled, tracing helps answer questions that static diagrams cannot answer on their own: *which modules did a request actually pass through, where did it spend time, and where did it fail?*

The hands-on lab **"Sending Traces to Zipkin or OTLP"** in the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` module walks through building a small application with two modules (`ordering` and `notification`), generating traces with Micrometer Observation, and choosing one of two export paths:

- **Zipkin:** the application exports spans via the Zipkin HTTP API and inspects traces in the Zipkin UI.
- **OTLP:** the application exports spans using the OpenTelemetry Protocol (e.g., OTLP/HTTP) to the OpenTelemetry Collector, inspects spans received by the Collector, and can optionally forward from the Collector to a compatible backend for long-term storage and querying.

Both export paths serve application observability; **you do not need to enable both to complete this lab**. We will use one shared application codebase and pick the bridge/exporter matching each branch.

Upon completion, you should be able to demonstrate:

1. Spring Boot generates spans for the HTTP request, a business operation, and event handling across application modules.
2. Data reaches the destination using the right protocol, endpoint, and exporter configuration.
3. Traces display service name, operation names, durations, and parent-child relationships matching synchronous execution.
4. The module graph, Actuator, and event metrics can be correlated with traces during diagnostics.
5. Access tokens, personal data, dynamic order IDs, and raw event payloads are kept out of metric labels and span attributes.

## 2. Lab Architecture and Runtime Prerequisites

We build the `modulith-tracing-demo` application:

~~~mermaid
flowchart LR
    C["HTTP client"] --> B["Spring Boot"]
    subgraph M["Spring Modulith application"]
      O["ordering module"] --> N["notification module"]
    end
    B --> O
    B --> X["Micrometer Observation/Tracing"]
    X --> Z["Zipkin HTTP API"]
    X --> T["OTLP/HTTP Collector"]
~~~

Actual execution flow:

- `POST /orders` calls `OrderService` in the `ordering` module.
- `OrderService` publishes `OrderPlaced`, a public contract in the module's root package.
- `NotificationListener` in the `notification` module handles the event synchronously, creating an observation with a stable name.
- Spring Boot and Micrometer build the trace; the Zipkin or OTLP exporter sends spans to the receiver.
- You inspect traces in the Zipkin UI or in the Collector's debug logs.

The initial version uses a **synchronous listener** so parent-child relationships are clear. The extension section at the end covers asynchronous listeners, context propagation, sampling, and exporter failures.

### Environment Requirements

| Component | Role |
| --- | --- |
| JDK 21 | Run the Java examples |
| Maven 3.9+ | Build the project |
| Spring Boot 3.4.x and compatible Spring Modulith 1.3.x | Application, Actuator, module structure, observations |
| Micrometer Tracing and an exporter | Ship spans |
| Docker or Docker Compose | Run Zipkin or OpenTelemetry Collector locally |
| HTTP client/cURL | Call test endpoints |

The versions `3.4.3` and `1.3.3` below are **illustrative milestones** for the Spring Boot 3 / Spring Modulith 1 line, not a claim that they are the latest releases. If your project uses a newer line, pick a compatible Spring Boot/Modulith BOM and verify dependency and property names in that version's documentation. Never mix multiple tracing bridges arbitrarily in the same profile.

### Differences Between Key Terms

| Concept | Responsibility |
| --- | --- |
| Spring Modulith | Detects modules, enforces boundaries, documentation, and module interactions |
| Spring Boot Actuator | Management endpoints and Micrometer integration |
| Micrometer Observation | API recording operations and observation context |
| Micrometer Tracing bridge | Connects Observation to Brave or OpenTelemetry |
| Zipkin reporter | Exports spans via the Zipkin API |
| OpenTelemetry OTLP exporter | Exports spans via OTLP |
| Collector | Receives, processes, and forwards spans to backends or a debug exporter |
| Zipkin UI / trace backend | Searches and visualizes traces |

**An observation does not automatically equal a trace arriving at a backend.** To see traces, the system needs a compatible bridge, a span exporter, an available receiver, permitting sampling, and a pipeline that does not drop data.

## 3. Project Structure

~~~text
modulith-tracing-demo/
├── pom.xml
├── compose-otel.yaml                  # OTLP branch
├── otel-collector.yaml                # OTLP branch
└── src/
    ├── main/
    │   ├── java/com/example/shop/
    │   │   ├── ShopApplication.java
    │   │   ├── ordering/
    │   │   │   ├── OrderController.java
    │   │   │   ├── OrderService.java
    │   │   │   ├── PlaceOrder.java
    │   │   │   ├── OrderResult.java
    │   │   │   └── OrderPlaced.java
    │   │   └── notification/
    │   │       └── NotificationListener.java
    │   └── resources/
    │       ├── application.yml
    │       ├── application-local.yml
    │       ├── application-zipkin.yml
    │       └── application-otlp.yml
    └── test/java/com/example/shop/
        └── ModulithArchitectureTest.java
~~~

`ordering` and `notification` are two direct sub-packages of the package containing the `@SpringBootApplication` class. Under default detection, Spring Modulith treats them as two application modules. The `OrderPlaced` event type sits in the root package of `ordering` so other modules can reference it via the public API.

## 4. Maven Setup and Separating the Two Exporter Branches

The `pom.xml` example below keeps application dependencies in the common section and uses Maven profiles to choose **Brave + Zipkin** or **OpenTelemetry + OTLP**. For a real project, you can generate a skeleton from Spring Initializr and add the equivalent Modulith/tracing entries.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.4.3</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>modulith-tracing-demo</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <properties>
        <java.version>21</java.version>
        <spring-modulith.version>1.3.3</spring-modulith.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.springframework.modulith</groupId>
                <artifactId>spring-modulith-bom</artifactId>
                <version>${spring-modulith.version}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-actuator</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.modulith</groupId>
            <artifactId>spring-modulith-starter-core</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.modulith</groupId>
            <artifactId>spring-modulith-observability</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.modulith</groupId>
            <artifactId>spring-modulith-actuator</artifactId>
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
        <dependency>
            <groupId>org.springframework.modulith</groupId>
            <artifactId>spring-modulith-docs</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <profiles>
        <profile>
            <id>zipkin</id>
            <dependencies>
                <dependency>
                    <groupId>io.micrometer</groupId>
                    <artifactId>micrometer-tracing-bridge-brave</artifactId>
                </dependency>
                <dependency>
                    <groupId>io.zipkin.reporter2</groupId>
                    <artifactId>zipkin-reporter-brave</artifactId>
                </dependency>
            </dependencies>
        </profile>

        <profile>
            <id>otlp</id>
            <dependencies>
                <dependency>
                    <groupId>io.micrometer</groupId>
                    <artifactId>micrometer-tracing-bridge-otel</artifactId>
                </dependency>
                <dependency>
                    <groupId>io.opentelemetry</groupId>
                    <artifactId>opentelemetry-exporter-otlp</artifactId>
                </dependency>
            </dependencies>
        </profile>
    </profiles>
</project>
~~~

Spring Boot manages versions of many integration dependencies through its parent/BOM; the Spring Modulith BOM manages Modulith artifacts. **Maven profiles** `zipkin` and `otlp` control which libraries land on the runtime classpath. **Spring profiles** `zipkin` and `otlp` in the YAML files only control application configuration: they must be activated together consistently.

Running with both Maven profiles simultaneously can put both tracing bridges on the classpath, causing unwanted auto-configuration behavior. In this lab, activate **one Maven profile at a time**.

## 5. Spring Boot Source Code and Both Modules

### 5.1. Entrypoint

`src/main/java/com/example/shop/ShopApplication.java`:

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

### 5.2. Request, Result, and Event Contracts

`ordering/PlaceOrder.java`:

~~~java
package com.example.shop.ordering;

public record PlaceOrder(String sku, int quantity) {
}
~~~

`ordering/OrderResult.java`:

~~~java
package com.example.shop.ordering;

public record OrderResult(String orderId, String status) {
}
~~~

`ordering/OrderPlaced.java`:

~~~java
package com.example.shop.ordering;

public record OrderPlaced(String orderId, String sku, int quantity) {
}
~~~

`OrderPlaced` sits in the **root package of the `ordering` module** so `notification` can reference it under default closed-module API rules. In practice, event contracts should carry minimal business data and avoid storing secrets or full HTTP requests. In this example, the ID appears in the event for business use, yet must not be attached to low-cardinality metric tags.

### 5.3. Order Creation and Event Publishing Service

`ordering/OrderService.java`:

~~~java
package com.example.shop.ordering;

import java.util.UUID;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ApplicationEventPublisher events;
    private final ObservationRegistry observations;

    public OrderService(ApplicationEventPublisher events,
                        ObservationRegistry observations) {
        this.events = events;
        this.observations = observations;
    }

    public OrderResult place(PlaceOrder request) {
        return Observation
                .createNotStarted("ordering.place-order", observations)
                .lowCardinalityKeyValue("module", "ordering")
                .lowCardinalityKeyValue("operation", "place-order")
                .observe(() -> {
                    if (request.sku() == null
                            || request.sku().isBlank()
                            || request.quantity() <= 0) {
                        throw new IllegalArgumentException(
                                "Invalid order request");
                    }

                    String orderId = UUID.randomUUID().toString();
                    events.publishEvent(new OrderPlaced(
                            orderId, request.sku(), request.quantity()));

                    return new OrderResult(orderId, "ACCEPTED");
                });
    }
}
~~~

An `Observation` is wrapped around the business operation. This provides a manual span source to verify the pipeline. Spring Modulith's automatic observation of module calls, depending on version and configuration, may create additional spans; inspect actual traces and remove redundant instrumentation where unnecessary.

### 5.4. REST Controller

`ordering/OrderController.java`:

~~~java
package com.example.shop.ordering;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderService service;

    public OrderController(OrderService service) {
        this.service = service;
    }

    @PostMapping
    public ResponseEntity<OrderResult> place(
            @RequestBody PlaceOrder request) {
        return ResponseEntity
                .status(HttpStatus.CREATED)
                .body(service.place(request));
    }
}
~~~

### 5.5. Listener in the Other Module

`notification/NotificationListener.java`:

~~~java
package com.example.shop.notification;

import com.example.shop.ordering.OrderPlaced;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class NotificationListener {

    private final ObservationRegistry observations;

    public NotificationListener(ObservationRegistry observations) {
        this.observations = observations;
    }

    @EventListener
    public void on(OrderPlaced event) {
        Observation
            .createNotStarted(
                "notification.handle-order-placed", observations)
            .lowCardinalityKeyValue("module", "notification")
            .lowCardinalityKeyValue("event.type", "OrderPlaced")
            .observe(() -> {
                // Simulated processing: an email adapter could be called here.
                // Do not attach the raw event or orderId to span tags.
                if (event.quantity() < 1) {
                    throw new IllegalStateException(
                            "Invalid event quantity");
                }
            });
    }
}
~~~

The current listener is **synchronous** (`@EventListener` without `@Async`). Execution runs within the publisher's call stack and can normally inherit the parent operation's observation context. This is an intentional choice to make parent-child verification straightforward. The handler logic is illustrative only — it does not send emails, touch a database, or guarantee event durability if the process stops.

### 5.6. Module Architecture Test

`src/test/java/com/example/shop/ModulithArchitectureTest.java`:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void verifiesApplicationModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This test validates static inter-module dependencies against Spring Modulith rules. It **does not verify that the exporter shipped spans**; to verify that, run the end-to-end checks below.

## 6. Common, Local, and Exporter Profile Configuration

`src/main/resources/application.yml`:

~~~yaml
spring:
  application:
    name: modulith-tracing-demo

server:
  port: 8080

management:
  endpoints:
    web:
      exposure:
        include: "health"
  endpoint:
    health:
      show-details: never
  tracing:
    sampling:
      probability: 0.10
~~~

`application-local.yml`:

~~~yaml
spring:
  config:
    activate:
      on-profile: local

management:
  tracing:
    sampling:
      probability: 1.0
~~~

This lab uses 100% sampling in **local** to make newly generated traces easy to find. Production needs a rate balanced for observability needs and cost; sampling is not a mechanism for filtering sensitive data.

`application-zipkin.yml`:

~~~yaml
spring:
  config:
    activate:
      on-profile: zipkin

management:
  zipkin:
    tracing:
      endpoint: "http://localhost:9411/api/v2/spans"
~~~

`application-otlp.yml`:

~~~yaml
spring:
  config:
    activate:
      on-profile: otlp

management:
  otlp:
    tracing:
      endpoint: "http://localhost:4318/v1/traces"
~~~

The OTLP example uses **HTTP/protobuf** on port 4318. That differs from OTLP/gRPC, which typically uses port 4317. Never send gRPC to an HTTP `/v1/traces` endpoint or vice versa. The configuration above shows standard property names for Spring Boot 3.x with Micrometer tracing; when switching to another Boot line, verify the corresponding exporter mechanism and properties.

**Note on `localhost`:** if the Java app runs on the host machine and Zipkin/Collector runs in Docker with ports published to the host, `localhost` is correct. If both Java and the receiver run inside Docker Compose, `localhost` inside the Java container refers to the Java container itself; use the service name (e.g., `http://zipkin:9411` or `http://otelcol:4318`) on the Compose network.

## 7. Branch A — Sending Traces Directly to Zipkin

### 7.1. Running Zipkin Locally

With Docker:

~~~bash
docker run --rm --name tracing-zipkin \
  -p 9411:9411 \
  openzipkin/zipkin:3
~~~

The command above shows how to start Zipkin v3, expose port 9411, and use default storage for testing. In real environments, pin a specific image tag per project policy and configure appropriate storage, access control, TLS, and retention.

Open the UI:

~~~text
http://localhost:9411
~~~

### 7.2. Running the Application with Brave + Zipkin Reporter

Open a second terminal; PowerShell example:

~~~powershell
$env:SPRING_PROFILES_ACTIVE = "local,zipkin"
mvn -Pzipkin spring-boot:run
~~~

In Bash:

~~~bash
SPRING_PROFILES_ACTIVE=local,zipkin \
  mvn -Pzipkin spring-boot:run
~~~

Both commands select the `zipkin` Maven profile (Brave bridge + Zipkin reporter) and the `local,zipkin` Spring profiles (sampling and exporter URL). Check console logs to verify the app starts cleanly on port 8080 with no auto-configuration exceptions.

### 7.3. Sending a Test Request

~~~bash
curl --request POST "http://localhost:8080/orders" \
  --header "Content-Type: application/json" \
  --data '{"sku":"BOOK-001","quantity":2}'
~~~

Expected response looks like:

~~~json
{
  "orderId": "6f84371a-7a64-4ba2-a83f-ae859b0e710e",
  "status": "ACCEPTED"
}
~~~

The sample `orderId` is a random UUID and will differ on every call. Never use this ID as a span name or metric tag.

### 7.4. Verifying the Trace in Zipkin

In the Zipkin UI, filter for service `modulith-tracing-demo` and the request time window. In the UI or via API, you should identify at least the HTTP operation and the observations recorded by the exporter, for example:

~~~text
HTTP POST /orders
  ordering.place-order
    notification.handle-order-placed
~~~

The span tree above is the **expected relationship structure** for the synchronous listener in this example; exact automatic HTTP span details and total span counts can vary by instrumentation and framework version. If Spring Modulith adds module-interaction spans, inspect whether they add meaning or duplicate the manual spans.

To check the receiver via API after traces are exported:

~~~bash
curl "http://localhost:9411/api/v2/services"
~~~

Expect the service name to appear once spans are ingested. Exporters often batch spans, so if the request just finished yet the UI shows no trace yet, check the pipeline/receiver and batching/export activity first instead of immediately changing sampling or adding more spans.

## 8. Branch B — Sending Traces via OTLP/HTTP to the Collector

This branch uses the **OpenTelemetry bridge and OTLP exporter**. To verify the receiver gets data without deploying another tracing backend, we configure the Collector to send spans to the `debug exporter`. Debug output is strictly for local/lab use; never use it to dump detailed trace payloads into production logs.

### 8.1. Configuring the OpenTelemetry Collector

Create `otel-collector.yaml` in the project root:

~~~yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: "0.0.0.0:4318"

processors:
  batch: {}

exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
~~~

Key points:

- `receivers.otlp.protocols.http` listens for OTLP/HTTP on port 4318.
- `batch` buffers data before forwarding to exporters, mimicking real pipelines.
- `debug` prints spans to Collector logs, giving a quick check that the receiver works.
- There is no storage backend in this branch; **the debug exporter is not a trace database for long-term search**.

`compose-otel.yaml`:

~~~yaml
services:
  otelcol:
    image: otel/opentelemetry-collector:0.104.0
    command: ["--config=/etc/otelcol/config.yaml"]
    volumes:
      - ./otel-collector.yaml:/etc/otelcol/config.yaml:ro
    ports:
      - "4318:4318"
~~~

Image tag `0.104.0` is pinned for reproducibility; when using another Collector version, check `debug` exporter support, config syntax, and compatibility.

### 8.2. Starting the Collector

~~~bash
docker compose -f compose-otel.yaml up -d
docker compose -f compose-otel.yaml logs -f otelcol
~~~

Keep the log window open to watch output. In multi-user environments, Collector debug logs can print rich tracing attributes, so use only synthetic data and restrict access to these logs.

### 8.3. Running the Application with the OpenTelemetry Bridge

PowerShell:

~~~powershell
$env:SPRING_PROFILES_ACTIVE = "local,otlp"
mvn -Potlp spring-boot:run
~~~

Bash:

~~~bash
SPRING_PROFILES_ACTIVE=local,otlp \
  mvn -Potlp spring-boot:run
~~~

Once the application is ready, send a request just like in the Zipkin branch:

~~~bash
curl --request POST "http://localhost:8080/orders" \
  --header "Content-Type: application/json" \
  --data '{"sku":"BOOK-OTLP","quantity":1}'
~~~

### 8.4. Verifying in Collector Logs

In the `docker compose logs` window, look for output equivalent to:

~~~text
ResourceSpans
  Resource attributes:
    service.name: modulith-tracing-demo
  ScopeSpans
    Span: ordering.place-order
      Trace ID: ...
      Span ID: ...
    Span: notification.handle-order-placed
      Trace ID: ...
      Parent ID: ...
~~~

This is an **illustration of the contents** to look for, not the exact log format of every Collector version. Expect `ResourceSpans`, the service name, and span/trace IDs; the synchronous listener should link back to the trace of the initial request.

If you want to **browse trace trees like in Zipkin UI**, connect the Collector to a storage/query backend such as Jaeger, Tempo, or a compatible tracing service using the corresponding exporter. Never confuse the debug exporter with a backend. In production, the Collector needs TLS, authentication, resource limits, retry/queueing, and appropriate security policies.

## 9. Comparing the Two Trace Export Paths

| Criterion | Direct to Zipkin | OTLP/HTTP via Collector |
| --- | --- | --- |
| Tracing bridge | `micrometer-tracing-bridge-brave` | `micrometer-tracing-bridge-otel` |
| Exporter | `zipkin-reporter-brave` | `opentelemetry-exporter-otlp` |
| Application target | Zipkin HTTP API | OTLP receiver |
| Local URL in lesson | `http://localhost:9411/api/v2/spans` | `http://localhost:4318/v1/traces` |
| Inspecting results | Zipkin UI | Collector `debug` logs |
| Trace storage/query | Zipkin includes backend/UI | Collector requires an extra backend |
| Gotcha to check | Zipkin URL differs from OTLP URL | OTLP/HTTP differs from OTLP/gRPC |

If a compatible backend provides an OTLP receiver and meets security requirements, the application can export OTLP directly; the Collector standardizes pipelines, processing, and forwarding, rather than being required by the protocol itself.

## 10. End-to-End Verification at Each Layer

A request returning HTTP 201 **does not prove a trace reached the receiver**. Verify all three layers independently:

### Application Layer

~~~bash
curl --include --request POST "http://localhost:8080/orders" \
  --header "Content-Type: application/json" \
  --data '{"sku":"LAB-100","quantity":3}'
~~~

Expect `201 Created` and JSON containing `orderId` and `status=ACCEPTED`. With PowerShell:

~~~powershell
Invoke-RestMethod -Method Post -Uri "http://localhost:8080/orders" -ContentType "application/json" -Body '{"sku":"LAB-100","quantity":3}'
~~~

### Tracing/Exporter Layer

1. Confirm the active Maven profile (`-Pzipkin` or `-Potlp`) and Spring profiles (`local,zipkin` or `local,otlp`).
2. Check dependencies with `mvn -Pzipkin dependency:tree` or `mvn -Potlp dependency:tree`; ensure only the intended bridge is active per run.
3. Verify local sampling with `management.tracing.sampling.probability=1.0`.
4. Confirm exporter URL and protocol match the receiver. `localhost` must resolve correctly from the Java process's network.
5. Verify the exporter logs no connection errors, 404s, content-type mismatches, or authorization failures.
6. Confirm the receiver shows `service.name=modulith-tracing-demo` and the business operation spans.
7. Compare trace IDs and parent-child links to confirm the synchronous listener inherited context.

### Module Architecture Layer

Use `ApplicationModules.verify()` to check dependencies between `notification` and `ordering`'s API. You can also generate module graph docs (with the `spring-modulith-docs` dependency from section 4):

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModulithDocumentationTest {

    @Test
    void writesModuleGraph() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);
        modules.verify();
        new Documenter(modules).writeDocumentation();
    }
}
~~~

The module diagram shows **static dependencies**; a trace shows the **runtime execution path of a request**. Inspect both when evaluating architecture. Generated docs and Modulith metadata in Actuator should stay within controlled administrative boundaries.

## 11. Extension: Asynchronous Listeners and Context Propagation

The `@EventListener` in section 5 runs synchronously, so it normally inherits the observation context of `ordering.place-order`. To test a listener running on another thread, use an executor with a context-propagating task decorator.

In Spring Boot 3.4.x / Spring Framework 6.2.x, you can use `ContextPropagatingTaskDecorator`. Micrometer context propagation must be on the classpath; if not already pulled in by the dependency tree, add:

~~~xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>context-propagation</artifactId>
</dependency>
~~~

Create `TraceAsyncConfiguration.java` in package `com.example.shop`:

~~~java
package com.example.shop;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskDecorator;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
public class TraceAsyncConfiguration {

    @Bean("traceAwareExecutor")
    ThreadPoolTaskExecutor traceAwareExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("notification-");
        TaskDecorator decorator = new ContextPropagatingTaskDecorator();
        executor.setTaskDecorator(decorator);
        executor.initialize();
        return executor;
    }
}
~~~

On the **existing `on(OrderPlaced event)` method** in the listener, add `@Async`:

~~~java
import org.springframework.scheduling.annotation.Async;

@Async("traceAwareExecutor")
@EventListener
public void on(OrderPlaced event) {
    // Keep the Observation block from NotificationListener in section 5.5.
}
~~~

This modifies the **existing method** rather than creating a second class. When the publisher fires an event inside an observation scope, the task decorator can carry context across to the worker thread.

Verification checks:

- The listener actually executes; never infer completion from the HTTP response because async work may run after the response returns.
- The listener span has a sensible trace relationship to the original request.
- Send two consecutive requests through the same pool and confirm MDC/context from request A does not leak into B.
- Simulate a failure in the listener and inspect error/span status; do not swallow exceptions.
- Monitor thread pool queue size, graceful shutdown, and task rejections.

If switching to `@ApplicationModuleListener` with transactions and after-commit execution, you must also configure a transaction manager and test the event publication lifecycle. The basic lab has no transaction manager, so never assume durability, replay, or transaction guarantees. For retries occurring many minutes later, a **new trace with a span link** back to the publish context (if context was persisted/restored) may be more appropriate than forcing an unnaturally long parent-child tree.

## 12. Security and Telemetry Cost Control

Never put order IDs, emails, tokens, raw HTTP payloads, or serialized events into span names, metric labels, or baggage. Example of **what not to do**:

~~~java
// ID changes on every request, causing severe metric cardinality growth.
Observation.createNotStarted("ordering.place-order", registry)
    .lowCardinalityKeyValue("order.id", orderId);
~~~

Use values from a stable, bounded set:

~~~text
service.name = modulith-tracing-demo
module = ordering
operation = place-order
event.type = OrderPlaced
outcome = success
~~~

Avoid fields like:

~~~text
authorization = Bearer eyJ...
customer.email = person@example.test
payment.card = 4111...
event.payload = entire user JSON payload
~~~

Combine controls across layers:

1. **In the application:** emit spans with safe, meaningful names and attributes; never generate PII or secrets.
2. **In the Collector:** add processors to filter/transform approved attributes, though never rely solely on the Collector to guard secrets.
3. **In the backend:** enforce TLS, authentication, authorization, and retention.
4. **In the exporter:** monitor dropped spans, queues, connection errors, and bandwidth.
5. **In sampling:** retain enough data for investigations; sampling is not a secret-hiding mechanism.

Use event metrics grouped by `module`, `event.type`, and `outcome` to track system-wide error rates and throughput, since traces may be sampled down and do not provide exact total counts.

## 13. Common Errors and Fault Isolation

| Symptom | Possible cause | How to confirm |
| --- | --- | --- |
| API returns HTTP 201 but no trace appears | Wrong profiles, missing exporter, dropped by sampling | Check dependency tree, effective config, and exporter logs |
| Zipkin shows no service name | Zipkin not running, wrong URL, or export failure | Check port 9411, `/api/v2/services`, span send logs |
| OTLP Collector shows no `ResourceSpans` | Wrong endpoint, wrong protocol, or pipeline config | Check HTTP receiver 4318, `/v1/traces` path, container logs |
| OTLP returns HTTP 404 | URL missing `/v1/traces` or wrong receiver | Check `management.otlp.tracing.endpoint` config |
| Connection refused | Receiver not running or Java pointing to wrong host/port | Check Docker ports, network, and address from JVM perspective |
| TLS/401/403 | Receiver requires HTTPS/authentication | Check certificates and credentials in the right config location |
| Only HTTP server span appears | Observation lacks tracing handler or operation wasn't called | Check bridge, code path, sampling, and logs |
| Listener has no span | Event didn't run, context lost, or exporter dropped it | Check event processing state, span names, and trace IDs |
| Listener span lands in a separate trace | Faulty async propagation or independent lifecycle | Check executor decorator, parent/link attributes |
| Duplicate spans | Auto instrumentation and manual wrapper measure the same operation | Compare span names, durations, and hierarchy |
| Trace IDs appear as metric labels | Custom convention puts dynamic IDs into metrics | Remove IDs from low-cardinality tags |
| Actuator accidentally leaks data | Exposure or profile config overridden | Test through ingress, check permissions |

### Decision Tree When Traces Are Missing

~~~mermaid
flowchart TD
    A["POST /orders returns 201?"] -->|No| B["Fix controller/service error"]
    A -->|Yes| C["Correct bridge and Spring/Maven profiles?"]
    C -->|No| D["Check dependencies and effective configuration"]
    C -->|Yes| E["Can exporter reach receiver?"]
    E -->|No| F["Fix host, port, protocol, TLS, auth"]
    E -->|Yes| G["Does receiver see spans?"]
    G -->|No| H["Check sampling, queue/drops, and receiver pipeline"]
    G -->|Yes| I["Are parent-child and module spans right?"]
    I -->|No| J["Check Observation and async context"]
    I -->|Yes| K["PASS, review security and cost"]
~~~

Common mistakes to watch out for:

- **Switching Spring profile without switching Maven profile:** YAML only picks endpoints; it does not add the required bridge/exporter libraries.
- **Running Java inside Docker:** `localhost` refers to the Java container itself; switch to the receiver's service name on the shared Compose network.
- **Receiver gets traces yet UI is blank:** the OTLP Collector is using the `debug exporter` and has no UI; or you are searching the wrong service/time window.
- **Missing trace after sending one request:** check sampling and batch exporter delays first before adding extra spans to guess.
- **Events replayed much later:** do not assume parent-child must always connect back to the original request.

## 14. Production Readiness Checklist

The lab config proves the trace shipping pipeline works, whereas production requires stricter guardrails:

| Item | What to verify |
| --- | --- |
| Endpoint and transport | TLS, authentication, certificates, and network policies |
| Collector | Resource limits, health checks, queues, backpressure, retries |
| Sampling | Rate/strategy aligned with traffic and investigative needs |
| Storage/retention | Trace backend storage/querying, retention TTL, access control |
| Data minimization | No secrets, PII, raw events, or credentials |
| Span names/attributes | Stable names; no unique IDs in metric tags |
| Context propagation | Threads/async/events/retries match real execution semantics |
| Export failures | Backend outages never stall core business flows |
| Module boundaries | `ApplicationModules.verify()` passes |
| Actuator exposure | Only necessary endpoints exposed with proper permissions |
| Telemetry cost | Spans/sec, bytes, ingestion, queues, and backend cost within budget |

Never leave 100% sampling enabled indefinitely in production just because the lab worked fine. Changes to instrumentation or sampling need clear bounds, rollback paths, and monitoring of app performance when exporters degrade.

If automatic HTTP client or database spans are also enabled, inspect traces for duplicate spans alongside module observations. Tracing should help pinpoint faults without forcing operators to sift through hundreds of spans for a simple request.

## 15. Project Acceptance Criteria

| Goal | Required evidence |
| --- | --- |
| App runs and accepts requests | `POST /orders` returns 201 with JSON result |
| Module structure detected | Both `ordering` and `notification` modules; `verify()` passes |
| Instrumentation present | HTTP span and business operation observations exist |
| Trace relationships | Synchronous listener belongs to the request's trace |
| Zipkin branch | Zipkin UI or API receives service and spans |
| OTLP branch | Collector debug logs show `ResourceSpans` and operation names |
| Clean configuration | One matching Maven profile and Spring profile per run |
| Data protection | No tokens, emails, or raw event payloads in spans/metrics |
| Async extension (if implemented) | Tested context propagation and cleanup |
| Architecture documentation | Module graph and telemetry flow description |

Record in your lab report: tools/versions, launch commands, synthetic requests/responses, service name, span names, exporter test results, and an explanation of parent-child relationships. When attaching screenshots or Collector logs, include sanitized data only.

### Self-Assessment Questions

1. How does the Zipkin HTTP API `/api/v2/spans` differ from OTLP/HTTP `/v1/traces`?
2. Why does HTTP 201 not prove that Zipkin or the Collector received a trace?
3. How do Maven profiles and Spring profiles play different roles here?
4. When Java runs inside Docker, where does `localhost:4318` point?
5. Which components does a Micrometer Observation need to be exported as a trace?
6. Why is synchronous `@EventListener` easier for verifying parent-child links than an asynchronous listener?
7. If a listener is retried long after the initial request, does parent-child or a span link reflect reality better?
8. How can head sampling drop rare error traces?
9. Why should `traceId` and `orderId` not be used as Counter/Timer labels?
10. Why does the Collector `debug exporter` not replace a UI-backed tracing backend?
11. Why is it necessary to combine the module graph, Actuator, event metrics, and tracing when evaluating architecture?

## 16. Completion Checklist

- [ ] Selected a compatible Spring Boot and Spring Modulith version pairing.
- [ ] Created a Spring Boot app with two application modules.
- [ ] `OrderPlaced` is a public contract of the `ordering` module.
- [ ] Business observations exist in both `ordering` and `notification`.
- [ ] `ApplicationModules.verify()` verified.
- [ ] Selected the right Maven profile and Spring profile for the chosen exporter branch.
- [ ] Zipkin or Collector has the exact receiver endpoint configured.
- [ ] Executed a real request and captured proof the receiver ingested spans.
- [ ] Service name, operation names, and trace IDs match expectations.
- [ ] Synchronous listener shows proper parent-child structure; async propagation tested if enabled.
- [ ] No tokens, raw payloads, emails, or dynamic IDs in metric labels.
- [ ] Distinguished Collector debug output from a persistent, UI-backed trace backend.
- [ ] Have a troubleshooting procedure covering exporter errors, sampling, ports, and profiles.
- [ ] Understand production constraints around security, retention, sampling, and cost.

**Final outcome:** you can ship traces from a Spring Modulith application via **Zipkin** or **OTLP/HTTP**, verify the receiver actually ingests spans, and trace the flow from HTTP request to business operations and modules. You also know how to verify module structure, limit sensitive observability data, and diagnose context propagation issues that can fragment asynchronous traces.
