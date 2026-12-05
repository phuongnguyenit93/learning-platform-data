# Observing a Bean Call Across Two Modules

> **Chapter:** Hands-on Project  
> **Scope:** `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` — using Spring Modulith to document application module boundaries and observe interactions across parts of a Spring Boot application with module graphs, Actuator, tracing, event metrics, and context propagation.  
> **Lab exercise:** Build a simple modular monolith with `orders` and `inventory`. `OrderQuoteService` calls the public Spring bean `InventoryService`. Then verify the dependency structure, actual invocations, and observability data.

In a modular monolith, two beans may invoke each other inside the same JVM while belonging to different **application modules**. When observing runtime behavior, it is important to distinguish **potential call structure** (the module graph) from **an actual invocation that happened** (a trace). This lesson focuses on the synchronous invocation `orders → inventory`, without database-backed transactions or domain events.

**Example versions:** Java 17+, Spring Boot **4.2.0**, Spring Modulith **2.2.0**, Maven. This pairing belongs to the same release train officially announced in November 2026. All code snippets below are instructions **for practicing in your own project**; no edits to files outside this Markdown article are required.

## 1. Objectives and Acceptance Criteria

You are done when you have all three pieces of evidence:

1. **Architecture:** `ApplicationModules.verify()` passes, and the module graph plus `/actuator/modulith` confirm that `orders` depends on the public API of `inventory`.
2. **Functionality:** `POST /orders/quote` invokes `OrderQuoteService`, then `InventoryService`, returning accurate `available` and `remaining` values.
3. **Observability:** the request trace contains a module-entry span with `module.identifier=inventory` and `module.invocation-type=bean`. Logs and traces can be correlated via trace ID when tracing is active.

After completing this lesson, you must be able to explain why a bean call **does not increment** `module.events.published`, why `inventory.internal` does not require its own module-entry span, and how to diagnose missing spans caused by exporter, sampling, or Spring proxy issues.

## 2. Sample Architecture Design

```mermaid
flowchart LR
    H[HTTP POST /orders/quote] --> C[orders.web.OrderController]
    C --> O[orders.OrderQuoteService]
    O -->|Spring bean call| I[inventory.InventoryService]
    I --> L[inventory.internal.StockLedger]
    L --> I
    I --> O
    O --> C
```

By default, Spring Modulith recognizes direct sub-packages of the package containing `@SpringBootApplication` as application modules. Within each module, the **base package** is the default public interface; nested sub-packages such as `inventory.internal` are internal details.

| Class | Package | Role and accessibility |
|---|---|---|
| `ShopApplication` | `com.acme.shop` | Root package for module detection |
| `OrderQuoteService` | `com.acme.shop.orders` | Public Spring bean of the `orders` module |
| `OrderController` | `com.acme.shop.orders.web` | Internal HTTP adapter of `orders` |
| `InventoryService` | `com.acme.shop.inventory` | Public Spring bean callable by other modules |
| `StockView` | `com.acme.shop.inventory` | Public DTO that `orders` is allowed to reference |
| `StockLedger` | `com.acme.shop.inventory.internal` | Internal infrastructure; `orders` must not import it |

The call from `orders` to `inventory` goes through a Spring-managed bean, not over HTTP or a message broker. Accessing `StockLedger` internally from `InventoryService` remains an operation within the same `inventory` module.

## 3. Dependencies and Tracing Backend

The following `pom.xml` template uses the Boot parent to manage baseline dependencies and the Modulith BOM to manage Modulith artifacts. The snippet uses `spring-boot-starter-webmvc` and `spring-boot-starter-opentelemetry` from **Boot 4**, as starter names may differ in Boot 3.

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
    <groupId>com.acme</groupId>
    <artifactId>module-call-lab</artifactId>
    <version>0.1.0-SNAPSHOT</version>
    <properties>
        <java.version>17</java.version>
        <spring-modulith.version>2.2.0</spring-modulith.version>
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
            <artifactId>spring-boot-starter-webmvc</artifactId>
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
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-opentelemetry</artifactId>
        </dependency>
        <dependency>
            <groupId>io.micrometer</groupId>
            <artifactId>micrometer-registry-prometheus</artifactId>
            <scope>runtime</scope>
        </dependency>
        <dependency>
            <groupId>org.springframework.modulith</groupId>
            <artifactId>spring-modulith-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

| Dependency | Purpose |
|---|---|
| `spring-modulith-starter-core` | Builds the application module model and verifies architecture |
| `spring-modulith-starter-insight` | Integrates Modulith Actuator and observability for API beans |
| `spring-boot-starter-opentelemetry` | Micrometer Tracing + OTLP export, connecting spans to a trace backend |
| `micrometer-registry-prometheus` | Exposes metrics via `/actuator/prometheus`; optional |
| `spring-modulith-starter-test` | `@ApplicationModuleTest`, `Documenter`, and Modulith test utilities |

To view traces in a backend, you need a running **OTLP/HTTP receiver** (e.g., OpenTelemetry Collector or Jaeger/Tempo configured to accept OTLP). The Insight starter only instruments modules; it **does not provide a tracing backend itself**.

### `src/main/resources/application.yml`

```yaml
spring:
  application:
    name: module-call-lab

management:
  endpoints:
    web:
      exposure:
        include: health,info,modulith,metrics,prometheus
  tracing:
    sampling:
      probability: 1.0
  opentelemetry:
    otlp:
      endpoint: ${OTLP_ENDPOINT:http://localhost:4318}
    resource-attributes:
      deployment.environment.name: local
```

In Boot 4.2, `management.opentelemetry.otlp.endpoint` is the **base** URL; when exporting traces over HTTP, the `/v1/traces` path is appended automatically. Make sure the collector is actually listening on port 4318 and has a pipeline exporting data to a trace viewing backend. `sampling.probability: 1.0` is only to make every request visible in the lab; in production, account for cost.

Actuator endpoints expose internal information: only open them in lab environments or protect them via management networks and authentication. If the backend is not running yet, architecture and functional checks still work, though successful trace export cannot yet be concluded.

## 4. Creating the Package Structure

```text
src/
  main/
    java/com/acme/shop/
      ShopApplication.java
      orders/
        package-info.java
        OrderQuote.java
        OrderQuoteService.java
        web/
          OrderController.java
      inventory/
        package-info.java
        StockView.java
        InventoryService.java
        internal/
          StockLedger.java
    resources/
      application.yml
  test/
    java/com/acme/shop/
      ArchitectureDocumentationTest.java
      orders/
        OrderQuoteModuleTest.java
```

### `ShopApplication.java`

```java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

### The Two `package-info.java` Files

`orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    id = "orders",
    displayName = "Orders",
    allowedDependencies = "inventory"
)
package com.acme.shop.orders;
```

`inventory/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    id = "inventory",
    displayName = "Inventory"
)
package com.acme.shop.inventory;
```

Use the fixed module IDs `orders` and `inventory` as the linking keys across the graph, Actuator, and span tags. `allowedDependencies` only permits calling the public API of inventory; it does not grant access to `inventory.internal.*`.

## 5. Writing the `inventory` Module

### `inventory/internal/StockLedger.java`

```java
package com.acme.shop.inventory.internal;

import java.util.Map;
import org.springframework.stereotype.Component;

@Component
public class StockLedger {
    private final Map<String, Integer> stock = Map.of(
        "BOOK-1", 8,
        "PEN-2", 20
    );

    public int remaining(String sku) {
        return stock.getOrDefault(sku, 0);
    }
}
```

Stock quantities are kept in a fixed `Map` so operations are repeatable without a database. This lesson does not reserve or deduct stock.

### `inventory/StockView.java`

```java
package com.acme.shop.inventory;

public record StockView(
    String sku,
    int requested,
    boolean available,
    int remaining
) {}
```

### `inventory/InventoryService.java`

```java
package com.acme.shop.inventory;

import com.acme.shop.inventory.internal.StockLedger;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
public class InventoryService {
    private static final Logger log =
        LoggerFactory.getLogger(InventoryService.class);

    private final StockLedger ledger;

    public InventoryService(StockLedger ledger) {
        this.ledger = ledger;
    }

    public StockView checkAvailability(String sku, int requested) {
        int remaining = ledger.remaining(sku);
        boolean available = requested <= remaining;

        log.info("Inventory check sku={} requested={} available={}",
            sku, requested, available);
        return new StockView(sku, requested, available, remaining);
    }
}
```

Place `InventoryService` directly in the `inventory` base package, annotate it with `@Service`, and let Spring manage the bean. Spring Modulith Insight decorates Spring components exposed at module APIs to measure invocations, making this the observation point needed for the exercise. `StockLedger` in the `internal` sub-package is an implementation detail and does not require its own module-entry span.

## 6. Writing the `orders` Module and HTTP Endpoint

### `orders/OrderQuote.java`

```java
package com.acme.shop.orders;

public record OrderQuote(
    String sku,
    int quantity,
    boolean available,
    int remaining
) {}
```

### `orders/OrderQuoteService.java`

```java
package com.acme.shop.orders;

import com.acme.shop.inventory.InventoryService;
import com.acme.shop.inventory.StockView;
import org.springframework.stereotype.Service;

@Service
public class OrderQuoteService {
    private final InventoryService inventory;

    public OrderQuoteService(InventoryService inventory) {
        this.inventory = inventory;
    }

    public OrderQuote quote(String sku, int quantity) {
        StockView stock = inventory.checkAvailability(sku, quantity);
        return new OrderQuote(
            stock.sku(),
            stock.requested(),
            stock.available(),
            stock.remaining()
        );
    }
}
```

The key line of this lesson is `inventory.checkAvailability(sku, quantity)`. The dependency is injected via constructor so the call to the Spring-managed bean passes through a proxy. Using `new InventoryService(new StockLedger())` would still run, yet would bypass Spring container instrumentation.

### `orders/web/OrderController.java`

```java
package com.acme.shop.orders.web;

import com.acme.shop.orders.OrderQuote;
import com.acme.shop.orders.OrderQuoteService;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/orders")
public class OrderController {
    private final OrderQuoteService quotes;

    public OrderController(OrderQuoteService quotes) {
        this.quotes = quotes;
    }

    @PostMapping("/quote")
    public OrderQuote quote(@RequestBody QuoteRequest input) {
        if (input == null || input.sku() == null
                || input.sku().isBlank() || input.quantity() <= 0) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid sku or quantity");
        }
        return quotes.quote(input.sku(), input.quantity());
    }

    public record QuoteRequest(String sku, int quantity) {}
}
```

The controller is placed in `orders.web` because it is only an internal HTTP adapter for the `orders` module. Check the sample data: `BOOK-1` has 8 items remaining, so requesting 3 is available; requesting 12 is unavailable. There are no events, writes, or transactions in this example.

## 7. Verifying Module Boundaries and Generating Documentation

`src/test/java/com/acme/shop/ArchitectureDocumentationTest.java`:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ArchitectureDocumentationTest {

    @Test
    void verifyAndGenerateDocumentation() {
        var modules = ApplicationModules.of(ShopApplication.class);
        modules.verify();
        new Documenter(modules).writeDocumentation();
    }
}
```

Run `mvn test` in the lab project. `verify()` checks module boundaries and dependencies, and `Documenter` generates component diagrams and the Application Module Canvas (typically under `target/spring-modulith-docs` with Maven). Look for the **`orders → inventory`** edge. The diagram proves the code holds a dependency; it does not measure actual runtime requests.

A negative experiment: temporarily let `OrderQuoteService` directly import `com.acme.shop.inventory.internal.StockLedger` and run `verify()`. This is unauthorized internal access under the module model and must be flagged. Revert the change after observing the error; do not switch a module to `Type.OPEN` just to bypass boundaries.

## 8. Testing the Bean Call via `@ApplicationModuleTest`

`src/test/java/com/acme/shop/orders/OrderQuoteModuleTest.java`:

```java
package com.acme.shop.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderQuoteModuleTest {
    @Autowired
    OrderQuoteService quotes;

    @Test
    void callsInventoryPublicApi() {
        OrderQuote available = quotes.quote("BOOK-1", 3);
        assertTrue(available.available());
        assertEquals(8, available.remaining());

        OrderQuote unavailable = quotes.quote("BOOK-1", 12);
        assertFalse(unavailable.available());
        assertEquals(8, unavailable.remaining());
    }
}
```

`DIRECT_DEPENDENCIES` lets the slice test bootstrap the `orders` module and the `inventory` module it directly depends on. `STANDALONE` mode only loads the `orders` module, which would lack the `InventoryService` bean; full isolation would require mocking that dependency. In this lesson, we want the real bean to verify **wiring across the module API**.

The test can pass even while a trace exporter is inactive: Spring Boot typically does not enable network reporters by default in `@SpringBootTest`. To prove trace capture, verify against a backend or configure a dedicated test exporter.

## 9. Sending Requests and Checking Actuator

Inside the lab project directory:

```bash
mvn test
mvn spring-boot:run
```

In a second terminal (Bash):

```bash
curl -sS -X POST http://localhost:8080/orders/quote \
  -H 'Content-Type: application/json' \
  -d '{"sku":"BOOK-1","quantity":3}'
```

On Windows PowerShell, you can use a single line:

```powershell
Invoke-RestMethod -Method POST -Uri 'http://localhost:8080/orders/quote' -ContentType 'application/json' -Body '{"sku":"BOOK-1","quantity":3}'
```

Illustrative result:

```json
{
  "sku": "BOOK-1",
  "quantity": 3,
  "available": true,
  "remaining": 8
}
```

Call again with quantity `12` to get `available=false`. Inspect the logs to confirm `InventoryService.checkAvailability` executed.

Next:

```bash
curl -sS http://localhost:8080/actuator/modulith
```

Look for both modules in the response. An **illustrative excerpt**:

```json
{
  "orders": {
    "basePackage": "com.acme.shop.orders",
    "displayName": "Orders",
    "dependencies": [
      {"target": "inventory", "types": ["USES_COMPONENT"]}
    ]
  },
  "inventory": {
    "basePackage": "com.acme.shop.inventory",
    "displayName": "Inventory",
    "dependencies": []
  }
}
```

The real JSON may contain additional dependency types, such as `DEFAULT`, since the code also references the `StockView` type. Confirm that `orders.dependencies[*].target` includes `inventory` rather than asserting the response verbatim. If the endpoint returns 404, check the Insight/Actuator starter, exposure, management path, and access permissions before concluding module discovery failed.

## 10. Inspecting the `inventory` Module-Entry Span

When `POST /orders/quote` runs, Spring Boot can create an HTTP server span; Spring Modulith Insight adds an observation on the invoked API bean. Sample synchronous flow:

```mermaid
sequenceDiagram
    autonumber
    participant C as HTTP client
    participant O as orders.OrderQuoteService
    participant I as inventory.InventoryService
    participant L as inventory.internal.StockLedger
    C->>O: POST /orders/quote
    O->>I: checkAvailability("BOOK-1",3)
    Note over I: module.identifier=inventory
    Note over I: module.invocation-type=bean
    I->>L: remaining("BOOK-1")
    L-->>I: 8
    I-->>O: StockView(available=true)
    O-->>C: JSON response
```

**Observation procedure:**

1. Ensure an OTLP/HTTP collector is genuinely running at `OTLP_ENDPOINT` and the backend receives traces from a test request. Without a backend, only architecture and HTTP checks can be performed.
2. Keep `management.tracing.sampling.probability=1.0` in the lab and call `POST /orders/quote`. Note the timestamp and locate the trace for `service.name=module-call-lab`.
3. Open the HTTP trace and find the span tagged with **`module.identifier=inventory`**. Also check **`module.invocation-type=bean`** and `module.method` referencing `checkAvailability`.
4. Verify the parent-child relationship: the inventory module-entry span sits inside the trace tied to the request under inspection. There may also be a span for `OrderQuoteService` in the `orders` module depending on which beans are instrumented.
5. Call again with `quantity=12`. The business result changes from `available=true` to `false`, while the module identifier and invocation type must remain identical.

Per the Modulith reference, module-entry spans carry these fields:

| Tag | Value in lab | Purpose |
|---|---|---|
| `module.identifier` | `inventory` | Identifies the entered module |
| `module.name` | `Inventory` | Human-readable module name |
| `module.invocation-type` | `bean` | Distinguishes a bean call from an event listener |
| `module.method` | `checkAvailability` details | Pinpoints the executed API method |

**Do not hard-code literal span names** in assertions, because `ModulithObservationConvention` and framework versions may choose different contextual names. Span names and total span counts in a trace can also depend on HTTP instrumentation, AOP interception, and the exporter.

A span only proves the invocation was observed; it does **not** by itself confirm a business transaction succeeded or data was persisted. This example only reads an in-memory `Map`.

## 11. When Do Metrics Appear vs. When Do Traces Appear?

This lesson makes a **synchronous Spring bean call**, with no `ApplicationEventPublisher.publishEvent(...)` and no domain events. Therefore:

```text
OrderController -> OrderQuoteService
                -> InventoryService
                -> StockLedger

Domain events published in this lesson: 0
```

Spring Modulith's `module.events.published` is a **counter of domain event publications**. It may remain uninitialized or stay unchanged after `/orders/quote`. That is normal behavior, not a module observability failure.

Other signals you can observe:

| Signal | Meaning |
|---|---|
| HTTP request metrics | Throughput, response latency, HTTP status |
| Module-entry span | Invocation at a module API with tags |
| Module graph / Canvas | Static dependencies and module interfaces |
| `InventoryService` log | Evidence the method ran; can correlate with traces via MDC |
| Event publication counters | Meaningful only when the application publishes domain events |

Verification commands in the lab:

```bash
curl -sS http://localhost:8080/actuator/metrics
curl -sS http://localhost:8080/actuator/metrics/http.server.requests
curl -sS http://localhost:8080/actuator/prometheus
```

Metric names exported to Prometheus may differ from Micrometer meter names. Read the actual names before writing queries. Do not assume there is a meter corresponding to **every** module-entry span.

## 12. Controlled Instrumentation Experiments

The following experiments are only for a temporary lab branch; revert them to return to a valid program:

| Experiment | Expected outcome | Explanation |
|---|---|---|
| Keep `InventoryService` as `@Service` in the `inventory` API, called via constructor injection | Inventory module-entry span appears when tracer and exporter work | Call passes through a Spring-managed bean and Aspect |
| Set sampling to `0.0` | HTTP still returns properly, sampled spans do not appear in backend | **No visible trace** does not mean **no call occurred** |
| Disconnect the collector | HTTP may still succeed while export errors occur | Instrumentation and trace transport are separate layers |
| Instantiate `new InventoryService(new StockLedger())` outside the container | Direct call bypasses module-entry interception | Object is not managed by a Spring AOP proxy |
| Move `InventoryService` into `inventory.internal` and let `orders` import it | Violates boundaries and loses standard API bean instrumentation | Public class placement defines the module boundary |
| Call a bean method via `this.otherMethod()` | Proxy advice on the internally called method may be skipped | Self-invocation does not pass through the outer proxy |
| Offload work to an executor on another thread without context propagation | Worker span may split away from the HTTP trace | Context propagation is required in addition to keeping span names |

**Scientific investigation approach:** change only one factor at a time, resend the same payload, and compare HTTP results, logs, the Actuator model, span tags, and exporter errors. Avoid changing packages, tracing config, and dependencies simultaneously because isolating root cause becomes hard.

## 13. Context Propagation: Extending Beyond Synchronous Calls

In the main exercise, both `OrderQuoteService` and `InventoryService` run on the same request thread. The observation context is normally preserved within the request scope. If switched to `@Async`, an `Executor`, or an event listener on a different thread, `ThreadLocal` does not automatically carry context across to the new thread.

Example executor configuration in Spring Framework supporting `ContextPropagatingTaskDecorator`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
class AsyncTracingConfiguration {

    @Bean
    ThreadPoolTaskExecutor observedTaskExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setThreadNamePrefix("observed-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        return executor;
    }
}
```

The decorator bean only takes effect if the task **actually executes** on this executor. For Boot's auto-configured executor, use the propagation setting appropriate for your Boot version; across brokers or other processes, propagate context via message headers. This is an **extension exercise** — do not add it to the main code without redesigning the synchronous HTTP contract.

## 14. Verifying Results Across Three Evidence Layers

| Layer | How to check | Required evidence |
|---|---|---|
| **Static architecture** | `mvn test`, `modules.verify()`, `Documenter` | Two valid modules, `orders → inventory` diagram, no unauthorized internal dependencies |
| **Runtime bean wiring** | `@ApplicationModuleTest(DIRECT_DEPENDENCIES)` and HTTP | In stock: `true/8`; out of stock: `false/8` |
| **Runtime module model** | `GET /actuator/modulith` | `orders.dependencies.target` includes `inventory` |
| **Observed execution** | Inspect trace backend | Span with `module.identifier=inventory` and `module.invocation-type=bean` attached to the same HTTP request |
| **Log correlation** | Inspect logs and tracing MDC | Inventory log can be matched to timestamp/trace ID when context is enabled |

When writing your report, record Boot/Modulith versions, payloads, HTTP status, module graph, internal trace IDs, and actual tags; never just write "tracing enabled".

### Acceptance Checklist

- [ ] Root package and both modules follow the intended structure.
- [ ] `orders` only calls the `inventory` API and does not import `inventory.internal`.
- [ ] `ApplicationModules.verify()` passes and `Documenter` generates the graph/Canvas.
- [ ] `@ApplicationModuleTest` verifies wiring and both stock scenarios.
- [ ] `POST /orders/quote` returns the expected JSON.
- [ ] `/actuator/modulith` includes the `orders → inventory` dependency.
- [ ] The trace backend receives the `inventory` module span tagged with invocation type `bean`.
- [ ] You can explain why `module.events.published` does not increment.
- [ ] You tested at least one missing-span scenario and identified the true cause.

## 15. Quick Diagnostics

| Symptom | Primary cause to check | Action |
|---|---|---|
| `verify()` fails | `orders` imports a class from `inventory.internal`, or module config is wrong | Route communication through the module's public API |
| Module test lacks bean | `STANDALONE` mode does not load `inventory` | Use `DIRECT_DEPENDENCIES` or mock dependencies if testing in isolation |
| `/actuator/modulith` returns 404 | Missing Insight/Actuator or not exposed | Check dependencies and Actuator path |
| HTTP 200 succeeds but no traces appear | Exporter, collector, sampling, proxy instrumentation | Check pipeline, sampling 1.0, and bean placement |
| Trace has HTTP span but lacks module span | `InventoryService` not in module API or Insight missing | Check class package, `@Service`, and DI |
| Incorrect `module.identifier` | Module ID changed or inspecting the wrong span | Compare `@ApplicationModule(id)` with Actuator graph |
| `/actuator/prometheus` returns 404 | Missing Prometheus registry or exposure | Add registry, configure endpoint |
| Event meter missing | No events were published | Normal expected behavior for this lesson |
| Trace breaks when using async | Missing propagation on executor | Attach decorator / use version-appropriate propagation mechanism |

## 16. Extended Exercises

**Exercise A:** add a `pricing` module with a public `PriceService` bean. Have `orders` call this bean as well, update allowed dependencies, generate the graph, and observe both module-entry spans within the same HTTP trace.

**Exercise B:** add a simulated technical failure in `StockLedger` and inspect HTTP 500/logs/spans. Distinguish infrastructure errors from `available=false` — a valid business outcome. Never place exception messages or sensitive SKUs into metric labels.

**Exercise C:** run a side task that does not affect the response through an executor; compare traces before and after `ContextPropagatingTaskDecorator`. If moving the core business flow to async, redesign the API contract accordingly.

**Exercise D:** attach the module graph to a code review report. If inter-module dependencies change, explain why and run `verify()` before merging; runtime traces only supplement execution-path evidence.

## 17. References

1. [Spring Modulith 2.2 — Production-ready Features](https://docs.spring.io/spring-modulith/reference/2.2/production-ready.html): Insight starter, Modulith Actuator, module-entry span tags, event counters.
2. [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): module discovery, public APIs, `@ApplicationModule`.
3. [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html): `Documenter`, component diagrams, Canvas.
4. [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest` and bootstrap modes.
5. [Spring Boot 4.2 — Tracing](https://docs.spring.io/spring-boot/4.2/reference/actuator/tracing.html): OpenTelemetry starter, trace sampling, MDC correlation.
6. [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer Observation, resource attributes, context propagation.
7. [Spring Boot 4.2 — Build Systems](https://docs.spring.io/spring-boot/4.2/reference/using/build-systems.html): WebMVC and test starters.
8. [Spring Modulith 2.2 GA](https://spring.io/blog/2026/11/19/spring-modulith-2-2-ga-2-1-3-and-2-0-10-released/) and [Spring Boot 4.2 GA](https://spring.io/blog/2026/11/19/spring-boot-4-2-0-available-now/): paired release line for practice.

**Key takeaway:** the module graph confirms **dependency permission** between two modules; tests and HTTP confirm **results**; and the module-entry span confirms **an actual Spring bean invocation** crossed into the public API of `inventory`. Combining all three is what validates both architecture and runtime observability.
