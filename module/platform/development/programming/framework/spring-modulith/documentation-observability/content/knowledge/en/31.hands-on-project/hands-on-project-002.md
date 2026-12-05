# Exposing the Modulith Endpoint and Reading the Module Graph

> **Chapter:** Hands-on Project  
> **Technology:** Spring Modulith, Spring Boot Actuator  
> **Exercise:** Expose the application module structure at `/actuator/modulith`, parse the JSON into a dependency diagram, and verify the application's architectural boundaries.

## 1. Objectives and Expected Outcomes

A Spring Boot application can be split into **application modules** to constrain cross-dependencies, define public APIs, and isolate internal implementations. Spring Modulith analyzes package structure and inter-module relationships; **Spring Boot Actuator** allows exposing this model via the `modulith` endpoint for inspection in a running environment.

After completing this lab, you will be able to:

1. Create a sample application with three modules: `catalog`, `orders`, and `billing`.
2. Add the dependency to enable Spring Modulith Actuator and configure exposure under the `local` profile.
3. Open `/actuator/modulith` via browser, `curl`, or PowerShell; confirm the endpoint is discovered.
4. Read `displayName`, `basePackage`, `dependencies[].target`, and `dependencies[].types` to draw the **module graph**.
5. Distinguish the direction of **source-code dependencies** from the direction of **runtime event flows**.
6. Use `ApplicationModules.verify()` to enforce architectural rules, and use `Documenter` when PlantUML/Module Canvas documentation is needed.
7. Recognize the boundaries of the static graph compared to Actuator metrics, module entry spans, and trace context.

**Core criterion:** A call to the endpoint returns JSON containing three modules, with edges `orders → catalog` and `billing → orders`. You can explain why the second edge points in the opposite direction of the event flow from `orders` to `billing`.

## 2. Understanding the Module Graph Before You Start

By default, Spring Modulith detects application modules as **direct sub-packages** under the root package of the `@SpringBootApplication` class. Each module has a logical identifier and a base package containing its code. A dependency from module A to module B appears when code in A has a relationship with B that Modulith recognizes.

Expected example:

~~~mermaid
flowchart LR
    O["orders\ncom.example.shop.orders"]
    C["catalog\ncom.example.shop.catalog"]
    B["billing\ncom.example.shop.billing"]
    O -->|"USES_COMPONENT\nOrders calls ProductCatalog"| C
    B -->|"EVENT_LISTENER\nBilling listens to OrderPlaced"| O
~~~

**Arrow direction:** `A → B` means **A depends on B**. It does not necessarily mean requests or events flow from A to B.

In this example, `orders` directly calls a Spring bean from `catalog`, so `orders → catalog`. The `billing` module has an `@EventListener` listening for the `OrderPlaced` type published by `orders`, so `billing` depends on the event contract of `orders`. However, the **runtime event** is published inside `orders` and delivered to the listener in `billing`. These two perspectives do not contradict each other.

The Actuator module graph is an **architectural model** detected from code/classpath and metadata, not a count of runtime calls. The graph does not spontaneously add new edges just because an HTTP request arrives today.

## 3. Preparing Versions and Dependencies

The implementation example uses **Java 17, Spring Boot 3.5.x, Spring Modulith 1.4.x, and Maven**. The Boot 3.5 / Modulith 1.4 pairing belongs to the compatible matrix in the official documentation. Projects using Boot 4.x should select a compatible Spring Modulith 2.x line and check the BOM instead of mixing branches.

If you already have a POM from Spring Initializr with `spring-boot-starter-parent`, add the following entries to your **existing** `dependencyManagement` and `dependencies` sections. Each section must appear only once in the POM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.modulith</groupId>
            <artifactId>spring-modulith-bom</artifactId>
            <version>1.4.14</version>
            <scope>import</scope>
            <type>pom</type>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <!-- HTTP API to exercise business logic -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <!-- Required on compile classpath to use @ApplicationModule. -->
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-core</artifactId>
    </dependency>

    <!-- Insight pulls in Modulith Actuator, observability, and Boot Actuator -->
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-insight</artifactId>
        <scope>runtime</scope>
    </dependency>

    <!-- Module structure verification and JUnit -->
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

    <!-- Only needed when generating diagrams and Module Canvases -->
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-docs</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

**Minimal alternative:** If you only need the **`modulith` endpoint** and do not yet need module metrics/tracing, you can replace the Insight starter with two runtime dependencies:

~~~xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-actuator</artifactId>
    <scope>runtime</scope>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
    <scope>runtime</scope>
</dependency>
~~~

Choose **one of the two ways** to configure Actuator: Insight starter *or* Modulith Actuator + Boot Actuator. If you choose Insight, do not redundantly declare the artifacts it already pulls in. `spring-modulith-core` is kept in compile scope because the example uses `@ApplicationModule` in main source code; runtime starters do not replace that compile dependency. `spring-modulith-docs` is for build/test; adding it alone does not create a runtime endpoint.

Expanding to tracing requires a tracer bridge, registry/exporter, and collector compatible with Spring Boot; merely opening `/actuator/modulith` **does not require** setting up OTLP, Zipkin, or Prometheus.

## 4. Creating a Three-Module Application

Organize the Java code in the structure below, placing the application class in the parent package `com.example.shop`:

~~~text
src/main/java/com/example/shop/
├── ShopApplication.java
├── catalog/
│   ├── package-info.java
│   └── ProductCatalog.java
├── orders/
│   ├── package-info.java
│   ├── OrderPlaced.java
│   ├── OrderService.java
│   └── OrderController.java
└── billing/
    ├── package-info.java
    └── BillingListener.java
src/main/resources/
├── application.yml
└── application-local.yml
src/test/java/com/example/shop/
└── ModuleGraphTest.java
~~~

The three modules declare explicit IDs so that renaming a package later does not accidentally change identifiers in the graph or observability queries.

### 4.1. Startup Class

Create `ShopApplication.java`:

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

### 4.2. The `catalog` Module — Providing the Product API

Create `catalog/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
        id = "catalog",
        displayName = "Product Catalog"
)
package com.example.shop.catalog;
~~~

Create `catalog/ProductCatalog.java`:

~~~java
package com.example.shop.catalog;

import org.springframework.stereotype.Service;

@Service
public class ProductCatalog {
    public boolean isAvailable(String sku) {
        // Sample data to avoid configuring a database.
        return "SKU-001".equals(sku);
    }
}
~~~

`ProductCatalog` is a public Spring bean in the base package of the `catalog` module, so by default it can serve as a **module API** used by other modules. If you move the class to `catalog.internal`, you must revisit the API boundary rather than just fixing imports.

### 4.3. The `orders` Module — Depending on `catalog` and Publishing Events

Create `orders/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
        id = "orders",
        displayName = "Order Management",
        allowedDependencies = "catalog"
)
package com.example.shop.orders;
~~~

Create `orders/OrderPlaced.java`:

~~~java
package com.example.shop.orders;

public record OrderPlaced(String orderId, String sku) {}
~~~

Create `orders/OrderService.java`:

~~~java
package com.example.shop.orders;

import com.example.shop.catalog.ProductCatalog;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private final ProductCatalog catalog;
    private final ApplicationEventPublisher events;

    public OrderService(ProductCatalog catalog,
                        ApplicationEventPublisher events) {
        this.catalog = catalog;
        this.events = events;
    }

    public boolean place(String orderId, String sku) {
        // This is a bean dependency: orders -> catalog.
        if (!catalog.isAvailable(sku)) {
            return false;
        }

        events.publishEvent(new OrderPlaced(orderId, sku));
        return true;
    }
}
~~~

Create `orders/OrderController.java`:

~~~java
package com.example.shop.orders;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/demo/orders")
public class OrderController {
    private final OrderService orders;

    public OrderController(OrderService orders) {
        this.orders = orders;
    }

    @PostMapping("/{id}")
    public ResponseEntity<String> place(
            @PathVariable String id,
            @RequestParam String sku) {

        if (!orders.place(id, sku)) {
            return ResponseEntity.badRequest().body("unknown-sku");
        }
        return ResponseEntity.ok("created:" + id);
    }
}
~~~

Because `orders` injects `ProductCatalog` from `catalog`, Modulith can detect the `orders → catalog` edge. Declaring `allowedDependencies = "catalog"` only permits that dependency; it does not create an edge when code does not reference `catalog`.

### 4.4. The `billing` Module — Listening to Events from `orders`

Create `billing/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
        id = "billing",
        displayName = "Billing",
        allowedDependencies = "orders"
)
package com.example.shop.billing;
~~~

Create `billing/BillingListener.java`:

~~~java
package com.example.shop.billing;

import com.example.shop.orders.OrderPlaced;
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
        log.info("Billing received order {} for {}",
                event.orderId(), event.sku());
    }
}
~~~

`billing` knows the `OrderPlaced` event type published by `orders`, so the code in `billing` has a dependency on `orders`. Under Spring's default mechanism, `@EventListener` in this example runs **synchronously** when the event is published, unless the application configures an asynchronous event multicaster.

This relationship is represented in the module graph in the direction **`billing → orders`**. At runtime, `orders` publishes the event and the listener in `billing` receives it. Do not draw the graph edge in reverse just because of the observed event direction.

## 5. Configuring the `local` Profile to Expose the Endpoint

In `src/main/resources/application.yml`:

~~~yaml
spring:
  application:
    name: shop-modulith
~~~

In `src/main/resources/application-local.yml`:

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
        include: health,info,modulith
~~~

Key points:

- `server.port=8080` is for the business API; `management.server.port=8081` is for Actuator in the local environment.
- `management.server.address=127.0.0.1` restricts Actuator connections to the loopback interface of the running process's environment.
- `management.endpoints.web.exposure.include` enables HTTP access to `modulith`; Spring Boot does not expose all management endpoints over the web by default.
- The `local` configuration is only loaded when the profile is active. Do not declare `spring.profiles.active` inside `application-local.yml`.
- With Docker/containers or remote IDEs, `127.0.0.1` inside a container is **different** from the host machine's loopback; ports and access controls must be designed for the target environment.

If the application uses Spring Security, the endpoint may still return 401/403 even when exposed. That is an **authorization** issue, not necessarily a missing dependency.

Run the application from the Maven project root:

~~~bash
mvn spring-boot:run -Dspring-boot.run.profiles=local
~~~

In Windows PowerShell, you can use:

~~~powershell
mvn spring-boot:run "-Dspring-boot.run.profiles=local"
~~~

Watch the startup logs: the application activates the `local` profile; the API listens on port 8080 and the management server listens on port 8081.

## 6. Opening `/actuator/modulith` and Fetching the JSON

Follow step by step, using **management port 8081**:

~~~bash
curl -i http://127.0.0.1:8081/actuator/health
curl -i http://127.0.0.1:8081/actuator
curl -i http://127.0.0.1:8081/actuator/modulith
~~~

In PowerShell, prefer `curl.exe` (to avoid confusion with the `curl` alias in some PowerShell versions):

~~~powershell
curl.exe -i http://127.0.0.1:8081/actuator/modulith
~~~

Or parse the JSON into a PowerShell object to explore it:

~~~powershell
$modules = Invoke-RestMethod -Uri "http://127.0.0.1:8081/actuator/modulith"
$modules | ConvertTo-Json -Depth 10
$modules.PSObject.Properties.Name
$modules.orders.dependencies
~~~

You can also open this URL in a browser:

~~~text
http://127.0.0.1:8081/actuator/modulith
~~~

**Verification flow explanation:**

1. `/actuator/health` confirms the management server is responding.
2. `/actuator` typically lists endpoint links; if discovery is enabled, look for the `"modulith"` entry.
3. `/actuator/modulith` returns JSON describing the application; receiving this JSON does not require calling the order creation API beforehand.
4. If `/actuator` does not show the link, still try calling the path directly and check discovery/exposure/security configuration before drawing conclusions.

To test the business logic and view module logs afterwards, send:

~~~bash
curl -i -X POST "http://127.0.0.1:8080/demo/orders/ORD-1001?sku=SKU-001"
~~~

Expect an HTTP 200 response with body `created:ORD-1001`, and a log containing `Billing received order ORD-1001`. This step proves the demo application runs; it **does not alter** the graph detected from source.

## 7. Parsing the JSON into a Module Graph

Expected structural response (illustrative example; element order and actual `types` may vary depending on version/code analysis):

~~~json
{
  "catalog": {
    "displayName": "Product Catalog",
    "basePackage": "com.example.shop.catalog",
    "dependencies": []
  },
  "orders": {
    "displayName": "Order Management",
    "basePackage": "com.example.shop.orders",
    "dependencies": [
      {
        "target": "catalog",
        "types": ["USES_COMPONENT"]
      }
    ]
  },
  "billing": {
    "displayName": "Billing",
    "basePackage": "com.example.shop.billing",
    "dependencies": [
      {
        "target": "orders",
        "types": ["EVENT_LISTENER"]
      }
    ]
  }
}
~~~

### 7.1. Reading Graph Nodes

Each **top-level key** such as `"orders"` is the **technical name / ID** of an application module; other modules use this ID to reference it in `dependencies[].target`.

| JSON field | How to read it |
|---|---|
| `catalog`, `orders`, `billing` | Logical node/ID of the module |
| `displayName` | Human-readable display name |
| `basePackage` | Root package containing the module implementation |
| `dependencies` | **Outgoing dependencies** from the current module |
| `dependencies[].target` | ID of the module **being depended on** |
| `dependencies[].types` | One or more relationship types recognized by Modulith |
| `parent` (if present) | Parent module ID in a nested module structure |
| `nested` (if present) | List of modules nested inside the current module |

**Example:** `catalog.dependencies = []` means Modulith detected no *outgoing* dependencies from `catalog` to other application modules in this model. That does **not** mean no module uses `catalog` — because `orders.dependencies` references it.

### 7.2. Reading Graph Edges

For each entry in `dependencies`, take the current node as the **source**, `target` as the **destination**, and `types` as the edge label.

| Source | Target | Type | Interpretation |
|---|---|---|---|
| `orders` | `catalog` | `USES_COMPONENT` | Orders uses a Spring bean from the Catalog API |
| `billing` | `orders` | `EVENT_LISTENER` | Billing listens to an event belonging to Orders' contract |

According to the Spring Modulith Actuator documentation, `types[]` may contain:

- `DEFAULT`: standard Java type dependency between modules.
- `USES_COMPONENT`: dependency on another module's Spring component/bean.
- `EVENT_LISTENER`: dependency arising from a listener receiving another module's event.

A pair of modules can have **multiple dependency types simultaneously**, for example when a service both injects a bean and listens to an event. Do not assume `types` only contains one element. These types represent **how code depends**, and do not by themselves report call frequency, latency, or processed event counts.

### 7.3. Drawing the Graph Manually from JSON

~~~mermaid
flowchart LR
    B["billing"] -->|"EVENT_LISTENER"| O["orders"]
    O -->|"USES_COMPONENT"| C["catalog"]
~~~

Manual derivation steps:

1. Collect the list of top-level keys as the vertex set `V`.
2. For each module `u`, iterate through all `dependencies` entries.
3. For each entry, add a directed edge `u → target` to the edge set `E`.
4. Label the edge with `types` to know why it exists.
5. Compare against the expected architecture; check for unexpected edges, circular dependencies, or unintended modules.

With three nodes, we have:

~~~text
V = {catalog, orders, billing}
E = {(orders, catalog), (billing, orders)}
~~~

There is no `orders → billing` edge in the graph simply because `orders` publishes `OrderPlaced`. `orders` knows Spring's `ApplicationEventPublisher` and the event type it owns itself, and does not need to import any class from `billing`.

### 7.4. Nested Modules and Package Refactoring

In larger systems with nested modules, the JSON may include `parent` and `nested`. This is structural metadata, **distinct** from dependency edges. Do not draw parent-child relationships as `USES_COMPONENT` edges if they are not inside `dependencies`.

When renaming `com.example.shop.orders` to `com.example.shop.sales` while keeping `@ApplicationModule(id = "orders")`, the logical key can remain `orders` while `basePackage` changes. Therefore, dashboards, tests, and diagrams should distinguish a **stable ID** from **source code location**.

## 8. Verifying the Graph with Architecture Tests

Actuator helps you **see** the published module model. To **verify the validity of dependencies**, add tests using `ApplicationModules`.

Create `src/test/java/com/example/shop/ModuleGraphTest.java`:

~~~java
package com.example.shop;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleGraphTest {

    @Test
    void verifiesTheIntendedModuleModel() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        // Checks for cycles, internal API access, and allowedDependencies.
        modules.verify();

        Map<String, String> basePackages = modules.stream()
                .collect(Collectors.toMap(
                        module -> module.getIdentifier().toString(),
                        module -> module.getBasePackage().getName()));

        assertEquals(Set.of("catalog", "orders", "billing"),
                basePackages.keySet());
        assertEquals("com.example.shop.catalog",
                basePackages.get("catalog"));
        assertEquals("com.example.shop.orders",
                basePackages.get("orders"));
        assertEquals("com.example.shop.billing",
                basePackages.get("billing"));
        assertTrue(modules.stream().anyMatch(module ->
                module.getIdentifier().toString().equals("orders")));
    }
}
~~~

Run in the Maven project:

~~~bash
mvn test
~~~

`verify()` can detect architectural violations such as **dependency cycles**, **access to internal types** of another module, and **`allowedDependencies` violations**. The test above also checks the exact set of IDs and base packages for the example.

**Limitation:** The test only checks constraints recognized by the Modulith model; it does not automatically prove that every database connection, out-of-process HTTP call, reflection usage, or message broker link is represented in the module graph.

### Adding Diagram Documentation (Optional)

If you have the test-scope `spring-modulith-docs` dependency, you can create a separate test:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentationTest {

    @Test
    void writesModuleDiagrams() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
        modules.verify();

        new Documenter(modules)
                .writeModulesAsPlantUml()
                .writeIndividualModulesAsPlantUml()
                .writeModuleCanvases();
    }
}
~~~

Generated documentation supports reviewing the module graph and API boundaries in pull requests. The **Actuator endpoint** describes the running application; **Documenter** generates documentation during test execution. Both tools may rely on the same module model, yet serve two different verification workflows.

## 9. Distinguishing the Module Graph from Metrics and Tracing

Within Spring Modulith Documentation & Observability, it is important to know when to use each type of evidence:

| What you need to find out | Appropriate source of evidence | What cannot be concluded |
|---|---|---|
| Which modules exist? | `/actuator/modulith` | Whether a module is receiving requests |
| How Module A depends on Module B? | `dependencies[].target`, `types` | How many times it was called today |
| Are there any boundary violations? | `ApplicationModules.verify()` | Where a specific trace traveled |
| How many times was an event published? | Event metrics (if instrumentation is enabled) | That the listener succeeded on every event |
| Which steps did a module API call pass through? | Module entry spans and trace backend | That all static dependencies were invoked |
| Is the trace continuous across `@Async`? | Trace context/spans on sender and receiver threads | Graph alone is not enough |

The Insight starter provides the foundation for module observability; to **view traces out-of-process**, you also need a compatible Micrometer tracing bridge and exporter/collector. To **read aggregated metrics**, you need the corresponding registry and exposure of the metrics endpoint if querying over HTTP. These pieces are extensions, **not prerequisites** for reading the module graph.

Example of accurate interpretation: The graph shows `billing` depends on `orders` by listening to `OrderPlaced`; tracing can show at runtime that `orders` published the event and `billing` processed it. If the listener runs on another thread, you must also verify **context propagation** to connect the spans — the module graph does not provide that information.

## 10. Troubleshooting Common Issues When Exposing the Endpoint

| Symptom | Possible cause | Check and resolution |
|---|---|---|
| Cannot connect to `/actuator/health` either | Wrong port, application not running, or management server not listening | Check startup logs, `8081`, `local` profile |
| Health works but `/actuator/modulith` returns 404 | Missing Modulith Actuator/Insight at runtime; endpoint not exposed; wrong path | Check dependencies, `management.endpoints.web.exposure.include`, base path |
| HTTP 401/403 | Spring Security or gateway requires authorization | Check dev environment security config/credentials |
| Empty JSON or missing modules | Unexpected root package or altered module detection strategy | Check location of `ShopApplication`, sub-packages, `spring.modulith.detection-strategy` |
| Graph shows strange module names | Package renamed or stable ID not declared | Check `@ApplicationModule(id = "...")` and base package |
| Missing `orders → catalog` | Orders does not actually use a Catalog type/bean; different demo code | Check constructor injection and running code |
| Missing `billing → orders` | Listener does not reference the right event type or detection misses listener | Check `@EventListener`, `OrderPlaced` type, package, version |
| Unexpected `DEFAULT` in `dependencies` | Plain Java type dependency outside bean/event dependencies | Find imports/fields/signatures between the two modules |
| Cycle error in `modules.verify()` | Two-way dependency forming a cycle or indirect cycle via a third module | Inspect source/target of each edge and adjust module contracts |
| Graph exists but no spans/module metrics | Actuator graph and instrumentation are separate components | Check tracer bridge, sampling, runtime instrumentation, exporter |
| Accessible on host but not from another container | Binding `127.0.0.1` applies only within the process's network namespace | Revisit binding/port mapping and environment-appropriate access controls |

A common mistake is reading `dependencies` as **incoming dependencies**. Always read from the module being inspected to `target`. To find which modules use `catalog`, look through `dependencies[]` of **every other module** where `target = "catalog"`.

## 11. Securing the Endpoint Outside Local Environments

`/actuator/modulith` can reveal module lists, package names, business boundaries, and dependency relationships. This information is helpful for developers and operators, yet can be sensitive in publicly deployed systems.

When promoting to staging/production:

1. Only expose `modulith` in environments where it is genuinely needed; use dedicated profile configs.
2. Restrict access to the management port via network policies, a reverse proxy, or Spring Security.
3. Do not rely solely on "hard-to-guess paths": the endpoint has the explicit ID `modulith`.
4. Avoid enabling all Actuator endpoints with `*` without a clear reason and proper access controls.
5. When running behind containers or proxies, verify bind addresses, management ports, and permissions.
6. Never leak Actuator JSON directly into public business API responses.

In internal environments, the endpoint is a **runtime architectural observability** tool. It does not replace CI tests designed to catch broken architecture before deployment.

## 12. Extended Exercises and Acceptance Checklist

### Exercise A — Reading the Graph

From the JSON response in section 7, answer:

1. How many modules are detected? What is each module's ID?
2. Which module depends on `catalog`? Which JSON field proves this?
3. Does `billing → orders` represent a source-code relationship or the runtime event flow direction?
4. If `catalog.dependencies=[]`, can we conclude no module uses Catalog? Why or why not?
5. If `orders` additionally injects a bean from `billing`, how might the graph and `modules.verify()` change?

### Exercise B — Intentionally Making a Change

Add a Spring bean `CatalogDiscounts` to the `catalog` **API package**, then have `orders` call this bean. Re-open Actuator after rebuilding and running the updated application.

**Expected:** `orders → catalog` remains a single dependency relationship; the JSON does not necessarily add a second edge just because two beans from the same module are used. The `USES_COMPONENT` type remains appropriate. If you move the bean into `catalog.internal` while `orders` keeps calling it directly, `verify()` should report an API boundary violation.

### Exercise C — Refactoring Package While Preserving ID

Rename package `com.example.shop.orders` to `com.example.shop.sales`, moving `package-info.java` and classes together, updating imports, and keeping `id="orders"`. Re-open the endpoint: the `orders` key stays as the logical ID, while `basePackage` changes to `com.example.shop.sales`. Compare the module graph before and after using the same reading steps from section 7.

### Completion Checklist

- [ ] Application starts with the `local` profile.
- [ ] Three modules `catalog`, `orders`, and `billing` appear in the graph.
- [ ] `GET http://127.0.0.1:8081/actuator/modulith` returns JSON with valid module keys.
- [ ] Can read `displayName`, `basePackage`, `dependencies.target`, and `types`.
- [ ] Correctly draws `orders → catalog` and `billing → orders` edges and explains arrow directions.
- [ ] Distinguishes the code dependency graph from runtime event/trace execution flow.
- [ ] `ApplicationModules.verify()` passes on the sample model.
- [ ] Endpoint is only exposed within administrative scope appropriate to the environment.

**Summary question:** If a trace shows an event moving from `orders` to `billing`, yet the Actuator JSON displays `billing → orders`, is that a Spring Modulith bug? Explain using **dependency type** and **execution flow direction**.

## 13. References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Insight starter, `modulith` endpoint, JSON schema, and `dependencies.types`.
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): application modules, API packages, IDs, and module detection.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` and boundary rules.
- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html): PlantUML and Module Canvas.
- [Spring Modulith — Spring Boot Compatibility](https://docs.spring.io/spring-modulith/reference/appendix.html): checking Modulith and Spring Boot version pairings.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): exposure, security, and HTTP management endpoints.

> **Remember:** To read a module graph, start from the **module ID**, identify **outgoing dependencies**, and turn each `target` into a directed edge. Use `verify()` to check boundaries and metrics/tracing to understand runtime behavior; the three sources of evidence complement one another.
