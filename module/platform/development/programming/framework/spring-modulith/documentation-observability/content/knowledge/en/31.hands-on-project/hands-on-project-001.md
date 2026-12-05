# Hands-on Project: Adding the Insight Starter to a Spring Modulith Application

A Spring Boot application can organize packages into architecturally sound **application modules**, yet still struggle to answer operational questions: which module depends on which, which boundaries a request crosses, which events were published, and why a listener's trace is disconnected. This lesson walks through adding the **Spring Modulith Insight starter**, exposing module metadata via Actuator, observing event metrics, and wiring up tracing to turn architectural boundaries into verifiable evidence.

This lesson belongs to the **Hands-on Project** chapter of the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` module. The goal is to combine the **module graph**, Actuator, event metrics, tracing, and context propagation while running a small application with three modules: `api`, `orders`, and `inventory`. The examples use Spring Modulith **2.2.0** and Spring Boot **4.2.0** for illustration; when integrating into an existing application, choose the BOM that matches your project's Spring Boot version.

> **Important distinction:** In Spring Modulith 2.2, the Actuator endpoint exposing the module model has the ID `modulith`, i.e., `GET /actuator/modulith`. Some very old documentation or APIs use a different endpoint name. Always verify the endpoint actually exposed via `GET /actuator` on the running version.

## 1. Understanding the Capabilities of the Insight Starter

`spring-modulith-starter-insight` is the official starter that bundles Spring Modulith's observability and Actuator capabilities. According to the Spring Modulith 2.2 documentation, it brings in `spring-modulith-actuator`, `spring-modulith-observability-api`, `spring-modulith-observability-core`, and `spring-boot-starter-actuator` in its dependency graph.

| What do you want to do? | What the Insight starter provides | What you still need to prepare |
|---|---|---|
| View the application module model | Infrastructure for the `modulith` Actuator endpoint | Enable exposure, control access, structure module packages properly |
| Observe cross-module calls | Instrumentation creating Micrometer observations/spans at supported module APIs | Tracing bridge, exporter, trace viewing backend |
| Count published domain events | Event publication metrics | Dashboards, distinguishing publish from successful processing |
| View metrics over HTTP | Spring Boot Actuator | Enable `metrics`; add Prometheus registry if `prometheus` is needed |
| Verify the graph before running | Module model readable at runtime | `ApplicationModules.verify()` and `Documenter` in test scope |
| Track async/retry events | Observability foundation to trace execution paths | Transactions, persistent event registry, idempotency, context propagation |

Adding Insight alone is **not enough** to get Zipkin, Grafana Tempo, Prometheus, or a persistent event store. Those are optional components depending on your needs. The initial example uses synchronous events to verify Insight before expanding to transactions and asynchronous listeners.

### Target Diagram

```mermaid
flowchart LR
    C["HTTP client"] --> A["api"]
    A -->|"calls OrderService API"| O["orders"]
    O -->|"publishes OrderPlaced"| E["Spring event"]
    E -->|"event listener"| I["inventory"]
    O -. "observations / metrics" .-> M["Micrometer"]
    I -. "observations / metrics" .-> M
    M --> ACT["Actuator metrics"]
    M -. "optional OTLP exporter" .-> T["Trace backend"]
    G["Module metadata"] --> MOD["Actuator /modulith"]
```

In the module graph, `api` depends on `orders`; `inventory` depends on the event named interface `orders :: events`. Events published by `orders` lead to processing in `inventory` without creating a reverse source-code dependency from `orders` to `inventory`.

## 2. Preflight: Recording Project State

If working on an existing application, before editing build files you should know:

- The actual versions of Java, Spring Boot, Spring Modulith, Micrometer, and the build system.
- Existing dependencies: `spring-boot-starter-actuator`, `spring-modulith-actuator`, `spring-modulith-observability-core`, tracing bridge, and registry.
- Which Actuator endpoints are currently exposed; management server port and access controls.
- How application modules are structured (default package convention, nested modules, or custom detection strategy).
- Which metric names, tags, and traces existing dashboards/alerts already rely on.

With Maven, inspect the dependency tree:

```bash
./mvnw dependency:tree
```

The command above is meant for practitioners to run on their own project; on Windows you can use `mvnw.cmd`. In projects with multiple direct Modulith dependencies, verify they are on the same version line before adding the umbrella starter.

## 3. Adding the Starter via Maven or Gradle

### 3.1. Maven: Managing Versions with the BOM

For a new Spring Boot 4.2.0 project, you can use a concise `pom.xml` example that still includes all essential parts:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>4.2.0</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>modulith-insight-lab</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <properties>
        <java.version>17</java.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.springframework.modulith</groupId>
                <artifactId>spring-modulith-bom</artifactId>
                <version>2.2.0</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-webmvc</artifactId>
        </dependency>

        <dependency>
            <groupId>org.springframework.modulith</groupId>
            <artifactId>spring-modulith-starter-core</artifactId>
        </dependency>

        <!-- Main dependency for this lesson -->
        <dependency>
            <groupId>org.springframework.modulith</groupId>
            <artifactId>spring-modulith-starter-insight</artifactId>
            <scope>runtime</scope>
        </dependency>

        <dependency>
            <groupId>org.springframework.modulith</groupId>
            <artifactId>spring-modulith-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test-classic</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
```

In an existing project with a parent/BOM, **keep the existing configuration** and only add the missing dependency. Do not pin a separate version on Insight if the Spring Modulith BOM already manages it. The 2.2.0 line targets Spring Boot 4.2; for Boot 3.x applications, do not copy this version set. Pick a compatible Spring Modulith release line and check the release notes.

**Why runtime scope?** By the starter's design, the Actuator and instrumentation parts are primarily needed at application runtime. Any application code that directly imports observability customization APIs must declare an appropriate compile dependency separately (for example `spring-modulith-observability-api` if needed).

### 3.2. Gradle Equivalent

Example for Gradle Groovy DSL with the `io.spring.dependency-management` plugin:

```groovy
dependencyManagement {
    imports {
        mavenBom "org.springframework.modulith:spring-modulith-bom:2.2.0"
    }
}

dependencies {
    implementation "org.springframework.boot:spring-boot-starter-webmvc"
    implementation "org.springframework.modulith:spring-modulith-starter-core"
    runtimeOnly "org.springframework.modulith:spring-modulith-starter-insight"

    testImplementation "org.springframework.modulith:spring-modulith-starter-test"
    testImplementation "org.springframework.boot:spring-boot-starter-test-classic"
}
```

If the project uses Kotlin DSL or native Gradle platforms, adjust the BOM management syntax accordingly. You only need to choose one build tool.

### 3.3. Checking Dependencies

```bash
./mvnw dependency:tree -Dincludes=org.springframework.modulith:*
```

Inspect the resolved version of `spring-modulith-starter-insight` and its `actuator` and `observability` components. A classpath version mismatch can prevent auto-configuration from activating even when Maven/Gradle downloaded the JARs cleanly.

## 4. Writing a Sample Application with Real Module Boundaries

Place `@SpringBootApplication` in the parent package; Spring Modulith identifies direct sub-packages as application modules by default.

```text
src/main/java/com/example/insightlab/
├── InsightLabApplication.java
├── api/
│   ├── package-info.java
│   └── CheckoutController.java
├── orders/
│   ├── OrderService.java
│   └── events/
│       ├── package-info.java
│       └── OrderPlaced.java
└── inventory/
    ├── package-info.java
    └── InventoryListener.java
```

### 4.1. Root Application

```java
package com.example.insightlab;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class InsightLabApplication {
    public static void main(String[] args) {
        SpringApplication.run(InsightLabApplication.class, args);
    }
}
```

### 4.2. The `orders` Module and Public Event

`src/main/java/com/example/insightlab/orders/events/OrderPlaced.java`:

```java
package com.example.insightlab.orders.events;

public record OrderPlaced(String orderId) {
}
```

`src/main/java/com/example/insightlab/orders/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.example.insightlab.orders.events;
```

`src/main/java/com/example/insightlab/orders/OrderService.java`:

```java
package com.example.insightlab.orders;

import com.example.insightlab.orders.events.OrderPlaced;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ApplicationEventPublisher events;

    public OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void place(String orderId) {
        events.publishEvent(new OrderPlaced(orderId));
    }
}
```

This is a simple example to observe **event publication**; it does not yet persist orders to a database. Returning from `place` only means the publisher dispatched the event into Spring's in-JVM event mechanism, not that a business transaction succeeded.

### 4.3. The `api` Module Calling the Public API of `orders`

`src/main/java/com/example/insightlab/api/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders"
)
package com.example.insightlab.api;
```

`src/main/java/com/example/insightlab/api/CheckoutController.java`:

```java
package com.example.insightlab.api;

import com.example.insightlab.orders.OrderService;
import java.util.Map;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/demo")
public class CheckoutController {

    private final OrderService orders;

    public CheckoutController(OrderService orders) {
        this.orders = orders;
    }

    @PostMapping("/checkout/{orderId}")
    public ResponseEntity<Map<String, String>> checkout(
            @PathVariable String orderId) {
        orders.place(orderId);
        return ResponseEntity.accepted().body(
            Map.of("orderId", orderId, "result", "EVENT_PUBLISHED"));
    }
}
```

There is a call across the `api → orders` boundary to the public service `OrderService`. This is a point where you can correlate the module graph with invocation observations. Returning HTTP 202 in this example only indicates that the event was published.

### 4.4. The `inventory` Module Consuming the Named Interface

`src/main/java/com/example/insightlab/inventory/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders :: events"
)
package com.example.insightlab.inventory;
```

`src/main/java/com/example/insightlab/inventory/InventoryListener.java`:

```java
package com.example.insightlab.inventory;

import com.example.insightlab.orders.events.OrderPlaced;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class InventoryListener {

    private static final Logger log =
        LoggerFactory.getLogger(InventoryListener.class);

    @EventListener
    void on(OrderPlaced event) {
        log.info("inventory received OrderPlaced, orderId={}",
                 event.orderId());
    }
}
```

In this initial step, `@EventListener` handles events **synchronously**, avoiding dependencies on a transaction manager and database. `@ApplicationModuleListener` is used for asynchronous handling with transactional semantics; if you swap the annotation right away in an application without transactions, a post-commit listener may not run as expected. The extension in section 9 explains the required prerequisites.

### 4.5. Architectural Relationships and Event Flow

```mermaid
flowchart LR
    API["api"] -->|"uses OrderService"| O["orders"]
    I["inventory"] -->|"uses orders :: events"| O
    O -. "OrderPlaced delivered at runtime" .-> I
```

Solid arrows depict source-code dependencies; the dashed arrow depicts runtime event delivery. `orders` does not import beans from `inventory`, so the module graph does not form a cycle just because a listener consumes an event.

## 5. Verifying Architecture and Generating the Module Graph

Create `src/test/java/com/example/insightlab/ArchitectureTest.java`:

```java
package com.example.insightlab;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ArchitectureTest {

    @Test
    void verifyDependencies() {
        ApplicationModules.of(InsightLabApplication.class).verify();
    }

    @Test
    void generateDocumentation() {
        var modules = ApplicationModules.of(InsightLabApplication.class);
        modules.verify();

        new Documenter(modules)
            .writeModulesAsPlantUml()
            .writeIndividualModulesAsPlantUml()
            .writeModuleCanvases();
    }
}
```

Run:

```bash
./mvnw test
```

Module documentation can be generated inside the build directory (typically `target/modulith-docs` with Maven). Verify the module names, the `api → orders` and `inventory → orders` dependencies, the `orders :: events` named interface, and that no other module accesses `orders.internal`.

**Experiment:** temporarily add an import of `orders.internal.OrderRepository` from `inventory` when a corresponding internal class exists. `ApplicationModules.verify()` must detect the violation. Then remove the import. Running the graph test does not prove metrics or traces work, but it establishes the architectural boundaries that observability will monitor.

## 6. Enabling Actuator and Inspecting Module Metadata at Runtime

Add `src/main/resources/application.yml`:

```yaml
spring:
  application:
    name: modulith-insight-lab

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,modulith
  tracing:
    sampling:
      probability: 1.0
```

This configuration is intended for **local/lab** use. `sampling.probability=1.0` helps you see traces when an exporter is present; in production, choose a sampling rate suited to traffic and cost. The `modulith` endpoint exposes structural metadata and should not be exposed to the public Internet.

Start the application:

```bash
./mvnw spring-boot:run
```

From another terminal:

```bash
curl -i http://localhost:8080/actuator/health
curl -i http://localhost:8080/actuator
curl -i http://localhost:8080/actuator/modulith
```

Check that `GET /actuator` contains the `modulith` link (when the endpoint is exposed), then read `GET /actuator/modulith`. According to the Spring Modulith 2.2 documentation, the metadata contains top-level module names, `basePackage`, `displayName`, and a `dependencies` list with `target` and `types`.

**Shortened, illustrative** example:

```json
{
  "api": {
    "displayName": "API",
    "basePackage": "com.example.insightlab.api",
    "dependencies": [
      { "target": "orders", "types": ["USES_COMPONENT"] }
    ]
  },
  "orders": {
    "displayName": "Orders",
    "basePackage": "com.example.insightlab.orders",
    "dependencies": []
  },
  "inventory": {
    "displayName": "Inventory",
    "basePackage": "com.example.insightlab.inventory",
    "dependencies": [
      { "target": "orders", "types": ["EVENT_LISTENER"] }
    ]
  }
}
```

Relationship types can include `DEFAULT`, `USES_COMPONENT`, and `EVENT_LISTENER`. Actual display names/dependency types are determined by the detected model; the returned JSON is not required to match every character of this example. What matters is that **the modules and relationships** align with the architecture tests.

If you use custom module detection, make sure that detection strategy also lives in **production sources**, because Actuator runs at runtime; configuration that exists only in tests can cause `Documenter` diagrams to diverge from the endpoint.

## 7. Generating Traffic and Reading Event Metrics

Send a request:

```bash
curl -i -X POST http://localhost:8080/demo/checkout/order-101
```

You should expect an `EVENT_PUBLISHED` response and a log line similar to:

```text
inventory received OrderPlaced, orderId=order-101
```

After sending the event, inspect the metrics:

```bash
curl -s http://localhost:8080/actuator/metrics
curl -s http://localhost:8080/actuator/metrics/module.events.published
```

Spring Modulith 2.2 records domain event publications using these documented meters:

| Logical metric name | Meaning |
|---|---|
| `module.events.published` | Total counter of published events; tags include `module.event.type`, `module.identifier`, and `module.name`. |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Dedicated counter for a specific event type of a module; additional tags can be customized via supported APIs. |

These are **Micrometer logical** names; when exported to Prometheus, names may be normalized with underscores and a `_total` suffix. Adding Insight alone does not automatically provide `/actuator/prometheus`; you must add an appropriate Prometheus registry if you want to scrape it.

Example for inspecting tag values:

```bash
curl -s http://localhost:8080/actuator/metrics/module.events.published \
  | jq '{name, measurements, availableTags}'
```

If the meter does not appear yet, confirm the publisher actually ran before concluding observability isn't working. In some setups, a meter is only registered once an event is actually published; a request that fails before calling the publisher will not create the corresponding meter.

### 7.1. Distinguishing Event Metrics from Business Metrics

| Metric | Exact unit | What cannot be inferred |
|---|---|---|
| `module.events.published` | Recorded event publications | That the consumer completed successfully |
| `inventory.listener.attempts` (custom) | Number of times the listener started, including retries | Number of unique orders with reserved inventory |
| `inventory.reservations.confirmed` (custom) | Number of committed business outcomes per unique key | Number of times the listener was invoked |
| `module invocation duration` | Duration of a single observed operation | Full end-to-end latency if retries and queues are involved |

For example, an `OrderPlaced(orderId=O1)` published once, where the listener fails the first time, retries and succeeds, and later receives a duplicate: **one publication, three attempts, but only one business reservation**. Do not rename the publish counter to "orders confirmed", and do not use `eventId`, `orderId`, or `correlationId` as metric tags because those values have high cardinality.

## 8. Connecting a Tracing Backend

Insight adds instrumentation for module interactions, but to see spans in a backend you need a tracing bridge and an exporter. With **Spring Boot 4.2**, one official option is:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-opentelemetry</artifactId>
</dependency>
```

This dependency adds OpenTelemetry/OTLP support following Spring Boot conventions; configure the trace export destination according to your Boot version's properties and actual collector endpoint. For example, test using environment variables or `management.opentelemetry.*` properties per the Boot 4.2 documentation, while ensuring the collector/trace backend is running. Do **not** assume Actuator or Insight starts a collector automatically, and do not mix OTLP properties across different Boot release lines.

If you are still on Boot 3.x, the Micrometer bridge/exporter choice may differ. Keep a single primary tracing bridge for the application rather than adding incompatible bridges simultaneously just to "get more spans".

When sending `POST /demo/checkout/order-101`, look in the trace backend for:

- The HTTP server span from Spring Boot (if instrumented).
- The call into `orders.OrderService` across the module boundary (if instrumented by Spring Modulith in this structure and version).
- Documented Modulith attributes such as `module.identifier`, `module.name`, `module.method`, and `module.invocation-type`.
- Valid parent–child relationships when the trace context is in the right scope.

**A module graph is not a trace graph**: a dependency arrow does not guarantee a span. Additionally, missing spans in the UI can be caused by sampling/exporter/collector issues; do not rush to change your package structure.

### 8.1. Context Propagation When Switching Listeners to Async

In the synchronous `@EventListener` demo, the event executes on the same thread as the publisher. When expanding to `@ApplicationModuleListener` or `@Async`, the listener typically runs on a different executor, so the trace/MDC context must be captured and restored across the right executor.

An illustrative configuration (Spring Framework provides `ContextPropagatingTaskDecorator`):

```java
package com.example.insightlab;

import java.util.concurrent.Executor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
class AsyncTracingConfig {

    @Bean(name = "taskExecutor")
    Executor taskExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setThreadNamePrefix("module-events-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
```

Verify **the listener actually runs on this executor**; if Spring selects a different executor, the decorator will have no effect. Custom MDC keys may require a dedicated context accessor; `ContextPropagatingTaskDecorator` does not automatically copy every arbitrary variable. When an event is replayed after a restart, the original parent HTTP span has already ended: a new trace sharing the business `correlationId` may be the expected result.

To correlate independent retry attempts, carry `eventId` and `correlationId` in event payload/metadata and look them up via logs/traces; do not attach these IDs as tags on time-series metrics.

## 9. Extending to the Event Publication Registry and Idempotency

The Insight starter is **not** an event publication persistence starter. To use post-commit `@ApplicationModuleListener` and verify durable retries, you need to:

1. Configure a datasource, transaction manager, and appropriate publication persistence starter (`spring-modulith-starter-jdbc`, `spring-modulith-starter-jpa`, or another BOM-supported option).
2. Persist the order and publish `OrderPlaced` within a consistent transaction.
3. Switch `@EventListener` to `@ApplicationModuleListener` once the listener runs on ready transactional infrastructure.
4. Guard inventory side effects with a unique constraint or durable inbox keyed by business key (`orderId`/reservation ID) so duplicates cannot decrement stock twice.
5. Observe incomplete, failed/abandoned publications and resubmission strategies according to the version in use.
6. Separate attempt metrics from committed business results.

In Spring Modulith 2.2, event publication completion can be marked inside the listener's transaction under default settings; check the `spring.modulith.events.completion` property for your running version. This does not eliminate the need for idempotency on APIs or brokers outside the transaction.

For a single event invoked on a consumer three times, verify against the database: `attempts=3` may be accurate while `confirmed=1` must still hold. Insight helps observe the execution flow; data integrity belongs to transactions and business keys.

## 10. Troubleshooting When Insight Is Added but No Data Appears

| Symptom | Common cause | How to verify |
|---|---|---|
| `GET /actuator/modulith` returns 404 | Missing starter, endpoint not exposed, wrong base path/port, or different Modulith line | Check dependency tree and `GET /actuator` to see exposed links |
| `GET /actuator/modulith` returns 401/403 | Actuator is secured | Check management credentials or network permissions |
| Missing `inventory` module in metadata | Package outside root, custom module detection differs at runtime | Inspect package structure and production configuration |
| `ApplicationModules.verify()` fails | Allowed dependencies violation, circular dependency, calling internal API | Fix module boundaries or named interfaces |
| `module.events.published` metric missing | Publisher has not run, registry not registered, or instrumentation filtered | Send demo request, inspect logs and Actuator metrics |
| Metrics appear but traces do not | Missing tracing bridge/exporter/collector or sampling | Check Boot tracing, exporter, collector, and logs |
| Trace loses parent in listener | Thread switch without propagation, or replay after original scope ended | Check executor and event correlation metadata |
| Event count increases but order count does not | Counting publishes/attempts instead of business commits | Query transactional data, check retries/deduplication |
| Runtime metadata differs from test graph | Detection strategy configured only in test sources | Synchronize production and test configuration |
| Multiple Modulith versions in tree | BOM override or inconsistent direct dependency declarations | Standardize BOM and build configuration |

**Note:** `/actuator/modulith` is the endpoint for Spring Modulith 2.2, while `/actuator/metrics` is Spring Boot's Actuator endpoint. Do not assume all versions expose `/actuator/applicationmodules`.

### Layered Verification Flow

```mermaid
flowchart TD
    A["Application started?"]
    B{"modulith link in /actuator?"}
    C["Fix dependency/BOM, exposure, port/path"]
    D{"All application modules present?"}
    E["Fix root package and module detection"]
    F{"module.events.published after POST?"}
    G["Check publisher, meter registration"]
    H{"Traces reaching backend?"}
    I["Check tracing bridge, exporter, sampling, collector"]
    J["Correlate graph, metrics, and traces on same scenario"]
    A --> B
    B -->|"No"| C
    B -->|"Yes"| D
    D -->|"No"| E
    D -->|"Yes"| F
    F -->|"No"| G
    F -->|"Yes"| H
    H -->|"No"| I
    H -->|"Yes"| J
```

## 11. Test Matrix and Acceptance Evidence

| ID | Scenario | Expected outcome |
|---|---|---|
| INS-01 | Inspect dependency tree after adding starter | `spring-modulith-starter-insight` and required Actuator/observability components present |
| INS-02 | Run `ApplicationModules.verify()` | No rule-violating dependencies |
| INS-03 | Generate `Documenter` diagrams | `api`, `orders`, `inventory` and matching relationships present |
| INS-04 | Call `GET /actuator` | `modulith` link present with proper exposure config |
| INS-05 | Call `GET /actuator/modulith` | JSON metadata includes base package, dependencies, types |
| INS-06 | Send `POST /demo/checkout/order-101` | Appropriate HTTP response; listener logs message |
| INS-07 | Read `/actuator/metrics/module.events.published` | Publication data present after running scenario |
| INS-08 | Send two different `orderId` values | Metric does not create tags with dynamic orderId values |
| INS-09 | Add tracing bridge and collector | Spans for HTTP/module interactions observed if instrumented |
| INS-10 | Switch listener to async in lab with transactions | Verify propagation on the intended executor |
| INS-11 | Retry same event in lab with persistence | Attempts may increment, business commit is not duplicated |
| INS-12 | Non-admin user accesses Actuator | Rejected per security policy |
| INS-13 | Temporarily add dependency on `orders.internal` | `verify()` reports error before removing offending import |
| INS-14 | Disable exporter in test environment | Distinguish internal metrics from spans not reaching backend |

### Step-by-Step Smoke Test

```bash
# Run architecture tests:
./mvnw test

# Start in first terminal:
./mvnw spring-boot:run

# Once server is ready, check from second terminal:
curl -i http://localhost:8080/actuator/health
curl -i http://localhost:8080/actuator/modulith
curl -i -X POST http://localhost:8080/demo/checkout/order-101
curl -i http://localhost:8080/actuator/metrics/module.events.published
```

These commands are instructions to run in a **lab project**, not test outputs already executed for this article. For the async/retry extensions, prepare transaction/persistence infrastructure before running INS-10/11.

Deliverables include the dependency configuration, sample code by module, graph test results, `/actuator/modulith` response, meter details, and (if an exporter is configured) a verified trace. Clearly report which test cases ran and which require additional infrastructure.

## 12. Self-Assessment Questions

1. Which dependency groups does the Insight starter pull in, and why is a tracing exporter still needed?
2. How does the information provided by `/actuator/modulith` in Spring Modulith 2.2 differ from `/actuator/metrics`?
3. Why should you still run `ApplicationModules.verify()` even if you can inspect runtime metadata?
4. Why does `orders` publish `OrderPlaced` for `inventory` without needing to import the `inventory` module?
5. Why does a single arrow in the module graph not necessarily correspond to exactly one span in a trace?
6. When the `module.events.published` meter increments, can you conclude the order was completed successfully?
7. What steps should you check if `/actuator/metrics` has data but the tracing backend shows no spans?
8. Why does the demo use `@EventListener` before adopting `@ApplicationModuleListener`?
9. Why can an event retried three times result in an attempt metric of three while the business outcome remains one?
10. If module detection configuration exists only in tests, how might the runtime Actuator output differ from the diagrams?
11. How does `ContextPropagatingTaskDecorator` help in async execution, and why must you verify the actual executor?
12. Why should `orderId`, `eventId`, or `correlationId` not be attached as metric tags?

**Completion criteria:** you have verified that the starter is loaded properly, the module graph is valid, the Actuator endpoint returns accurate metadata, and event metrics reflect published events; when an exporter is present, traces provide evidence of module interactions. You can also explain the limitations: Insight does not by itself guarantee transactions, idempotency, context propagation across every boundary, or secure exposure of management endpoints.

## Official References

- [Spring Modulith — Production-ready Features: Insight, Actuator, and Observability](https://docs.spring.io/spring-modulith/reference/production-ready.html)
- [Spring Modulith — Overview and BOM](https://docs.spring.io/spring-modulith/reference/)
- [Spring Modulith — Starters, Artifacts, and Configuration Reference](https://docs.spring.io/spring-modulith/reference/appendix.html)
- [Spring Boot — Tracing and OpenTelemetry](https://docs.spring.io/spring-boot/reference/actuator/tracing.html)

Cross-check documentation for your exact Spring Boot/Spring Modulith version and verify against real data from your application runtime before applying these examples to production.
