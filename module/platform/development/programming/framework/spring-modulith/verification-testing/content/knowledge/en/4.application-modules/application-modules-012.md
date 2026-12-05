# Using the Model as Input for Other Tools

## Learning Objectives

After this lesson, you will be able to:

1. Treat `ApplicationModules` as a **shared architectural model** for multiple tools, rather than just an object on which to call `verify()`.
2. Pass the same model into `Documenter` to generate diagrams and *Application Module Canvases* for design documentation.
3. Export metadata as JSON using `ApplicationModulesExporter`, and know when to build custom reports from the model's APIs.
4. Build deterministically ordered dependency reports so CI systems, review tools, or internal dashboards can consume them.
5. Distinguish between **generating documentation at build/test time** and **exposing metadata at runtime** via Spring Boot Actuator and observing module interactions.
6. Combine model reuse, module list checks, `verify()`, `@ApplicationModuleTest`, and integration tests into an appropriate quality gate.

This lesson belongs to the **ApplicationModules** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** track. This learning track focuses on verifying Spring Modulith application boundaries, testing modules, events, databases, and integrations, as well as establishing CI quality gates to prevent invalid dependencies and regressions. In this lesson, we expand how the model is used: **analyze once, leverage for multiple outputs**, while still distinguishing static analysis results from runtime behavior.

## 1. Idea: One Model, Multiple Consumers

`ApplicationModules` is the representation of application modules recognized by Spring Modulith from the application class/package. Each `ApplicationModule` holds information about its identifier, base package, exposed APIs, internal types, and analyzed dependencies.

From this, different toolchains may need different **slices** of information:

| Consumer | Data Taken from the Model | Output or Action |
| --- | --- | --- |
| `ApplicationModules.verify()` | Boundaries and dependencies in the model | Test fails when architectural rules are violated |
| `Documenter` | Modules, dependencies, notable components | PlantUML diagrams, Module Canvases, aggregated docs |
| `ApplicationModulesExporter` | Module metadata | JSON for storage, transfer, or processing by other tools |
| Custom reports | ID, base package, direct dependency list | CSV, Markdown tables, dashboard data |
| Architecture contract tests | Module set, package ownership, dependency edges | JUnit assertions executed in CI |
| Spring Modulith runtime infrastructure | Metadata/module arrangement suited for runtime | Actuator, observability, and tracing when configured |

```mermaid
flowchart TB
    S["Java code, packages, annotations,<br/>and classpath"] --> M["ApplicationModules.of(...)"]
    M --> V["verify() + JUnit<br/>Quality gate"]
    M --> D["Documenter<br/>Diagrams + Canvases"]
    M --> J["ApplicationModulesExporter<br/>JSON"]
    M --> R["Custom exporter<br/>CSV / dashboard"]
    J -.-> T["Other tools<br/>Analysis, comparison, storage"]
    D -.-> T
    R -.-> T
```

The diagram above depicts **data flow during the analysis/build phase**. Actuator and observability features running inside a Spring application context require separate runtime configuration/components; they do not appear automatically just because a test created `ApplicationModules`.

### What the Model Can and Cannot Do

The model helps answer: "Which modules exist?", "Where are package boundaries?", "Which other modules does a module know about?", and "Which types are exposed?". It does not verify on its own that:

- Spring beans will instantiate successfully in the deployment environment.
- Repositories connect to the right database or transactions commit.
- Events are actually published, handled successfully by listeners, or retried properly.
- Actual runtime interactions occur with a particular frequency or latency.

From the model you can generate a **static dependency graph**; to obtain **real call traces**, you must use observability tools and run the application.

## 2. Running Example: E-Commerce Application

We use the root package `com.example.shop` with three business modules:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── catalog/
│   ├── ProductCatalog.java
│   └── internal/
│       └── ProductService.java
├── orders/
│   ├── OrderPlaced.java
│   └── internal/
│       └── OrderService.java
└── notifications/
    └── internal/
        └── OrderNotificationListener.java
```

Here:

- `catalog` exposes `ProductCatalog` to check product availability.
- `orders` uses this API during order creation.
- `notifications` listens to the `OrderPlaced` event published by `orders`.

```mermaid
flowchart LR
    N["notifications"] -->|"listens to OrderPlaced"| O["orders"]
    O -->|"uses ProductCatalog"| C["catalog"]
```

This is the **static dependency direction**: the listener module references the event type in `orders`, creating the edge `notifications → orders`. Having `orders` publish an event does not automatically create a reverse edge to `notifications`.

Application class:

```java
// src/main/java/com/example/shop/ShopApplication.java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

Public API of `catalog`:

```java
// src/main/java/com/example/shop/catalog/ProductCatalog.java
package com.example.shop.catalog;

public interface ProductCatalog {
    boolean exists(String productId);
}
```

A service in the `orders` module:

```java
// src/main/java/com/example/shop/orders/internal/OrderService.java
package com.example.shop.orders.internal;

import com.example.shop.catalog.ProductCatalog;
import org.springframework.stereotype.Service;

@Service
class OrderService {

    private final ProductCatalog catalog;

    OrderService(ProductCatalog catalog) {
        this.catalog = catalog;
    }

    boolean canOrder(String productId) {
        return catalog.exists(productId);
    }
}
```

`orders` event and listener in `notifications`:

```java
// src/main/java/com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

public record OrderPlaced(String orderId) {}
```

```java
// src/main/java/com/example/shop/notifications/internal/OrderNotificationListener.java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderNotificationListener {

    @EventListener
    void on(OrderPlaced event) {
        System.out.println("Notifying about " + event.orderId());
    }
}
```

These classes allow tools to detect dependencies. To run a real application, you must add beans implementing `ProductCatalog` and the corresponding `OrderPlaced` creation/publishing flow; this example **only sets up the structure to illustrate the model**, without claiming to provide a complete business application.

## 3. Building the Model Once and Verifying Scope

In a JUnit 5 test:

```java
// src/test/java/com/example/shop/ModuleModelTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleModelTests {

    private final ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

    @Test
    void inspectModules() {
        modules.stream()
                .map(module -> module.getIdentifier().toString())
                .sorted()
                .forEach(System.out::println);
    }
}
```

With default module detection, expected output:

```text
catalog
notifications
orders
```

Storing `ApplicationModules` in a field lets tests in the same class **reuse a single model instance**. If multiple test classes or tools use the model, you can create it in a shared factory method in test sources; what matters is that **every tool uses the same root, classpath, and detection strategy**, not that they must share the exact same object in memory.

`ApplicationModules.of(...)` does not start a Spring application context. Therefore, checking the module inventory and exporting diagrams/JSON from the model can run as structural tests without `@SpringBootTest`.

### Protecting Scope Before Exporting Data

Do not feed a two-module model into a dashboard when the design requires three. Write assertions checking the input:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Set;
import java.util.stream.Collectors;

@Test
void moduleInventoryMustBeComplete() {
    Set<String> actual = modules.stream()
            .map(module -> module.getIdentifier().toString())
            .collect(Collectors.toSet());

    assertEquals(Set.of("catalog", "orders", "notifications"), actual);
}
```

The snippet above is an additional test method inside `ModuleModelTests`. It uses the same `modules` field initialized earlier. Only lock down the entire identifier set when the team has agreed on a fixed module list; if the system frequently adds valid modules, checking a mandatory module set is more suitable.

**The recommended order is:** verify root and inventory → verify boundaries → generate documentation/export data. A polished output has no value if the model was built from the wrong root package or omitted business areas that needed checking.

## 4. Feeding `ApplicationModules` into `Documenter`

`org.springframework.modulith.docs.Documenter` is the Spring Modulith tool that consumes the model directly to generate architectural documentation. It is the clearest example of the **model as input** pattern:

```java
// src/test/java/com/example/shop/ModuleDocumentationTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentationTests {

    @Test
    void generateModuleDocumentation() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        modules.verify();

        new Documenter(modules)
                .writeModulesAsPlantUml()
                .writeIndividualModulesAsPlantUml()
                .writeModuleCanvases();
    }
}
```

Observe the three operations:

| `Documenter` Method | Output |
| --- | --- |
| `writeModulesAsPlantUml()` | Overview diagram and relationships between application modules |
| `writeIndividualModulesAsPlantUml()` | Individual diagram for each module with its relevant relationships |
| `writeModuleCanvases()` | *Application Module Canvas* tables: base package, Spring components, aggregate roots, events, configuration, etc., depending on detected metadata |

By default, documentation files are generated into the `spring-modulith-docs` folder inside the **build tool's output directory** (e.g., `target/spring-modulith-docs` for Maven). The exact location depends on the build tool and `Documenter` configuration.

`Documenter` is typically placed in **test scope** via the `spring-modulith-docs` artifact or an appropriate test starter; there is no need to include it in production just to generate diagrams in CI. Example Gradle declaration when the project already manages Spring Modulith versions via BOM:

```groovy
dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}
```

Spring Modulith's test starter includes test utilities and `spring-modulith-docs` in versions supporting that starter layout. If you only use `Documenter` standalone, the project can depend directly on `org.springframework.modulith:spring-modulith-docs` in test scope. Do not mix incompatible Spring Boot/Spring Modulith versions; select the BOM matching your project's version set.

### Choosing Diagram Style Options

If the team wants to export UML diagrams instead of relying on the version's default style:

```java
import org.springframework.modulith.docs.Documenter;
import org.springframework.modulith.docs.Documenter.DiagramOptions;
import org.springframework.modulith.docs.Documenter.DiagramOptions.DiagramStyle;

ApplicationModules modules =
        ApplicationModules.of(ShopApplication.class);

new Documenter(modules).writeModulesAsPlantUml(
        DiagramOptions.defaults().withStyle(DiagramStyle.UML));
```

For C4-style rendering, choose `DiagramStyle.C4`. Configure style **explicitly** if the team needs consistent documentation across Spring Modulith upgrades.

### Generating a Diagram for Only One Module

```java
ApplicationModules modules =
        ApplicationModules.of(ShopApplication.class);

var orders = modules.getModuleByName("orders").orElseThrow();

new Documenter(modules).writeModuleAsPlantUml(orders);
```

This method fits when the team needs a focused diagram to review changes in the `orders` module alone, instead of regenerating all documentation for manual reading.

### What Does the Generated Documentation Mean?

A diagram generated from the model shows readers **the dependencies detected by the analyzer**. It is not a trace of calls that occurred at runtime. Application Module Canvases are also built from framework annotations/metadata, so details like published events, aggregate roots, or configuration properties can depend on how code is annotated and how the project supplies metadata.

Do not claim "there are no events" merely because a canvas does not list an event type not recognized under the conventions supported by Documenter.

## 5. Exporting JSON Metadata with `ApplicationModulesExporter`

When the consumer is another program, JSON is usually easier to integrate than `toString()` text. Spring Modulith provides:

```java
org.springframework.modulith.core.util.ApplicationModulesExporter
```

To produce JSON from the model:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.util.ApplicationModulesExporter;

class ModuleJsonExportTests {

    @Test
    void exportModuleModelAsJson() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        ApplicationModulesExporter exporter =
                new ApplicationModulesExporter(modules);

        String json = exporter.toJson();
        String detailedJson = exporter.toFullJson();

        System.out.println(json);
        System.out.println("Detailed payload length: "
                + detailedJson.length());
    }
}
```

`toJson()` exports the module model as basic JSON; `toFullJson()` includes additional details such as named interfaces. These return **JSON strings** rather than automatically writing files to arbitrary destinations. If you need a file, test code or a build task must write the string to a configured path.

Example writing the full payload to an externally provided output path:

```java
import static java.nio.charset.StandardCharsets.UTF_8;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.util.ApplicationModulesExporter;

static void writeJsonReport(
        ApplicationModules modules, Path output) throws IOException {

    Path parent = output.toAbsolutePath().getParent();
    Files.createDirectories(parent);

    String payload = new ApplicationModulesExporter(modules)
            .toFullJson();

    Files.writeString(output, payload, UTF_8);
}
```

This is a **helper** to place in a test support class or report exporter tool, not a built-in Spring Modulith API named `writeJsonReport`. When running a build, pass a `Path` inside Gradle's or Maven's report/artifact directory.

### Why Not Use Raw JSON as a Golden Snapshot?

The exporter's JSON is a **library-versioned** contract, not necessarily a permanently stable schema for all internal tools. On each framework upgrade, field names or detail levels may change.

If you only need to guard architecture, prefer **direct assertions against the API** (module set, packages, dependency edges) over comparing raw JSON text. If external services must rely long-term on JSON, introduce an adapter layer, schema versioning, and contract tests for a **team-owned format**.

## 6. Writing a Custom Adapter: CSV Dependency Edge Report

Suppose the team wants to feed module edges into a dashboard or graph analysis system. Rather than parsing `toString()`, you can transform the model API directly into a `source,target` list.

```java
// src/test/java/com/example/shop/ModuleDependencyCsvTests.java
package com.example.shop;

import java.util.List;
import java.util.stream.Stream;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDependencyCsvTests {

    @Test
    void printDirectDependenciesAsCsv() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        List<String> rows = modules.stream()
                .flatMap(source -> source.getDirectDependencies(modules)
                        .uniqueModules()
                        .map(target -> source.getIdentifier() + ","
                                + target.getIdentifier()))
                .sorted()
                .toList();

        Stream.concat(Stream.of("source,target"), rows.stream())
                .forEach(System.out::println);
    }
}
```

With the example in section 2, expected report:

```csv
source,target
notifications,orders
orders,catalog
```

Explanation:

1. `modules.stream()` iterates over **source modules**.
2. `getDirectDependencies(modules)` retrieves **direct** relationships, without mixing in transitive paths.
3. `uniqueModules()` deduplicates target modules when multiple Java references share the same target.
4. `sorted()` creates a deterministic order for reporting or diffing.
5. `Stream.concat(...)` prepends the header row before printing.

This pattern uses module identifier names as CSV values; if exporting **display names** or free-form text containing commas, quotes, or newlines, use a proper CSV library that handles escaping according to standards. Do not extend the string concatenation above into a general-purpose CSV exporter without escaping rules.

### Reporting Modules Without Dependencies Too

An edge CSV does not show modules with no incoming or outgoing edges, such as `catalog` in a simpler scenario. If a tool needs to construct the **full graph**, export two separate datasets:

| Dataset | Columns | Meaning |
| --- | --- | --- |
| `modules.csv` | `id,basePackage` | Every node, including isolated nodes |
| `dependencies.csv` | `source,target` | Direct edges between nodes |

Example extracting nodes:

```java
ApplicationModules modules =
        ApplicationModules.of(ShopApplication.class);

modules.stream()
        .sorted(java.util.Comparator.comparing(
                module -> module.getIdentifier().toString()))
        .forEach(module -> System.out.printf(
                "%s,%s%n",
                module.getIdentifier(),
                module.getBasePackage().getName()));
```

For the Java identifiers and packages in this example, string formatting suffices for illustration. Data with arbitrary fields must be encoded/escaped according to the chosen output format.

### Do Not Infer Coupling Strength from Edge Count

A system with few edges is not automatically well architected, because:

- Multiple unrelated responsibilities may be lumped into a single module.
- One module-level edge can hide many different Java type references.
- Important parts of the codebase may have been excluded from analysis.

Graphs highlight static relationships, but do not replace examining cohesion, data ownership, and business flows.

## 7. Using the Model to Build a Quality Gate in JUnit/CI

Outputs for documentation, JSON, and CSV support **observation**. To prevent regressions, convert expectations into assertions that do not depend on exporter output formatting.

```java
// src/test/java/com/example/shop/ModuleArchitectureGateTests.java
package com.example.shop;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.util.Set;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureGateTests {

    private final ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

    @Test
    void inventoryIsComplete() {
        Set<String> discovered = modules.stream()
                .map(module -> module.getIdentifier().toString())
                .collect(Collectors.toSet());

        assertEquals(Set.of("catalog", "orders", "notifications"),
                discovered);
    }

    @Test
    void ordersOnlyDependsDirectlyOnCatalog() {
        var orders = modules.getModuleByName("orders").orElseThrow();

        Set<String> targets = orders.getDirectDependencies(modules)
                .uniqueModules()
                .map(module -> module.getIdentifier().toString())
                .collect(Collectors.toSet());

        assertEquals(Set.of("catalog"), targets);
        assertFalse(targets.contains("notifications"));
    }

    @Test
    void verifyArchitectureRules() {
        modules.verify();
    }
}
```

The test checks three layers of expectations:

| Assertion | Goal | Why It Is Needed |
| --- | --- | --- |
| Identifier set | Use **the right model** for exporting data | If scan scope is wrong, diagrams/JSON will also be wrong |
| `orders`'s own dependency list | Prevent unintended edges outside design | A dependency may be valid under default rules yet violate the team's contract |
| `verify()` | Violate no architectural boundaries checked by Spring Modulith | Catches cycles, unauthorized internal access, `allowedDependencies` |

In large projects, avoid locking down the entire graph with overly brittle assertions. Only restrict the modules and edges the team has agreed are **architectural contracts**, while using generated docs to discuss other valid changes.

### Pipeline Execution Order

```mermaid
flowchart TD
    A["Compile code and test classes"] --> B["Build ApplicationModules"]
    B --> C["Assert inventory + boundaries"]
    C --> D["verify()"]
    D --> E["Generate PlantUML / Canvas / JSON"]
    E --> F["Save artifacts or include in docs"]
    D --> G["Run module and integration tests as needed"]
    G --> H["Allow merge when quality gate passes"]
    F --> H
```

A JUnit example combining steps in one test:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentationGateTests {

    @Test
    void verifiedModelProducesDocumentation() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        modules.verify();

        new Documenter(modules)
                .writeModulesAsPlantUml()
                .writeModuleCanvases();
    }
}
```

Documentation generation runs **after** the verification step in this test. If `verify()` fails, the test stops before producing artifacts for that run. In projects with parallel test execution, also configure separate output directories or appropriate task ordering to avoid overwriting each other's artifacts.

### Running via the Build Tool

In a project configured with compatible dependencies and JUnit:

```bash
./gradlew test
```

Or:

```bash
./mvnw test
```

Then configure CI to archive `Documenter`'s **actual output directory** and custom reports as build artifacts. Generating files in the build directory **does not mean** the CI system automatically attaches them to build reports: that is the pipeline's responsibility.

Do not use filenames, arbitrary module order, or full JSON snapshots as the sole success signal. The primary quality signal must be the results of assertions and executed tests.

## 8. When Other Tools Need Module Structure at Runtime

The previous examples construct `ApplicationModules` in tests or at build time. For running systems, Spring Modulith also provides dedicated components to consume module information.

### Spring Boot Actuator: the `modulith` Endpoint

When the application includes `spring-modulith-actuator` and Spring Boot Actuator is configured, module metadata can be exposed via the endpoint:

```http
GET /actuator/modulith
```

The returned metadata represents modules, base packages, display names, and dependencies in a format suitable for management/observability tools, depending on version and configuration.

If the project manages versions via BOM, one way to declare it in Gradle is:

```groovy
dependencies {
    runtimeOnly 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'org.springframework.modulith:spring-modulith-actuator'
}
```

You can use `spring-modulith-starter-insight` to bring in compatible Actuator and observability components together when your project version supports that starter. Configure Spring Boot management endpoints, access permissions, and monitoring infrastructure according to deployment policies.

**Security:** Do not expose public endpoints describing internal packages, module names, and dependency graphs merely for debugging convenience. Architectural metadata can reveal system structure; when access is needed, protect it with internal networking, authentication, and proper authorization.

### Observability Is More Than a JSON Export

Spring Modulith observability can attach module information to **spans/traces and metrics** of real interactions. To see traces in tools like Zipkin or Grafana, you need runtime instrumentation and corresponding telemetry infrastructure.

Comparison:

| Option | Nature of Data | When to Use |
| --- | --- | --- |
| `Documenter` | **Static** architectural structure in code at build/test time | Design documentation, code review |
| `ApplicationModulesExporter` | **Static** model metadata as JSON | Feeding data to external tools |
| Actuator `/actuator/modulith` | Module metadata of the running application | Inspecting architecture in a secured runtime environment |
| Spring Modulith observability | Interactions **observed at runtime** | Tracing/metrics across modules, operational analysis |
| `@ApplicationModuleTest` and integration tests | Behavior executed in a test environment | Verifying beans, events, databases, transactions |

**Do not conflate them:** A dependency appearing in a static diagram does not prove that call was executed. Conversely, a module showing few calls in traces does not prove static dependencies are valid.

### Build-Time Generated Metadata vs. Runtime Metadata

In supporting Spring Modulith versions (such as **1.4+**), `Documenter.writeModuleMetadata()` can generate metadata to package/serve runtime features.

```java
ApplicationModules modules =
        ApplicationModules.of(ShopApplication.class);

new Documenter(modules).writeModuleMetadata();
```

This operation creates files in **the build's output area**, which does not automatically mean those files are included in the deployment artifact. If using precomputed metadata to reduce startup analysis overhead, ensure the build process packages the resources onto the classpath at a Spring Modulith-compatible location and verify consistency with deployed code.

For projects with no need to preload metadata at runtime, there is no need to add this metadata generation step just to complete documentation reports. Also do not confuse `writeModuleMetadata()` with `ApplicationModulesExporter.toFullJson()`: one targets build/runtime metadata files, while the other returns a JSON string for the caller to handle.

## 9. Four Common Integration Mistakes

### Mistake A — Tools Build Models from Two Different Roots

```java
// Documentation tool
ApplicationModules docsModel =
        ApplicationModules.of(ShopApplication.class);

// Custom statistics tool
ApplicationModules reportModel =
        ApplicationModules.of("com.example.shop.orders");
```

If the statistics tool starts from the `orders` package, the module count and edges can differ drastically from the whole-application model. **You cannot compare the two outputs directly** and conclude one of the tools has a bug.

Fix: define a single shared initialization source (e.g., always from `ShopApplication.class`) and run inventory tests across all critical pipelines.

### Mistake B — Comparing Only Module Counts

Two models both have three modules yet different identifiers:

```text
Model A: catalog, orders, notifications
Model B: catalog, orders, shared
```

Matching module counts does not guard against `notifications` disappearing. Compare **the identifier set** or the ID → base package mapping when that is an approved contract.

### Mistake C — Dashboard Reads Only Edges and Forgets Isolated Nodes

A module that references no other module and is used by no other module may have no row in `dependencies.csv`. If a dashboard only imports the edge CSV, that module may vanish from view.

Export the **module inventory** separately, then join edges with the discovered module set. This distinguishes a node with zero dependencies from a node that was never scanned.

### Mistake D — Assuming Docs/Metadata Are Behavioral Test Results

A diagram showing `orders` and `notifications`, even with an event arrow, does not prove the listener receives events inside a real transaction. Nor can the JSON exporter verify database state.

When event flows exist, add `@ApplicationModuleTest` and event assertions or integration tests; when repositories and transactions exist, use database tests with an appropriate environment.

### Quick Diagnostic Table

| Symptom | Possible Origin | Action to Take |
| --- | --- | --- |
| `Documenter` misses a module | Wrong root, classpath, detection strategy, or filter | Print inventory from the exact `ApplicationModules` |
| JSON and diagrams show different module counts | Two consumers build two different models | Share initialization configuration and assert inventory |
| Diagram shows an unexpected edge | Code introduced a new dependency | Inspect `getDirectDependencies(modules)` and run `verify()` |
| Files missing from CI artifacts | Pipeline does not collect the output directory | Configure artifact upload/publish per build tool |
| `/actuator/modulith` unavailable | Missing runtime dependencies or endpoint exposure/config | Check Actuator, security, and runtime configuration |
| Dashboard misses standalone modules | Only importing the edge list | Also export the node set from `modules.stream()` |
| Docs look right, yet Spring context fails | Static model does not initialize runtime | Use `@ApplicationModuleTest`/integration tests |
| JSON format changes after upgrade | Tool depends on internal framework schema | Maintain an adapter/schema version and separate contract tests |

## 10. Hands-On Exercise: Building a Documentation and Quality Gate Pipeline

**Context:** The development team needs to both verify the architecture of `catalog`, `orders`, and `notifications`, and supply diagrams and data for internal docs. CI engineers want deterministic outputs and protection against scope drift during package refactoring.

**Steps:**

1. Create the package tree and Java types from section 2, ensuring `ShopApplication` sits in `com.example.shop`.
2. Declare a field `ApplicationModules modules = ApplicationModules.of(ShopApplication.class)` in the architecture test class and print module IDs in ascending order.
3. Write assertions for the set `catalog`, `orders`, `notifications`; add `modules.verify()`.
4. Pass **the same model** into `Documenter`, generate the overview diagram and canvases, and inspect the generated sections.
5. Use `ApplicationModulesExporter(modules).toJson()` and `toFullJson()` to compare detail levels, avoiding hardcoding full JSON in assertions.
6. Build a two-part CSV exporter: node list (`id,basePackage`) and edge list (`source,target`), sorted before printing.
7. On a practice branch, move a package or introduce a new dependency; observe which outputs change, then let assertions/`verify()` catch the defined violation.
8. In the pipeline, collect the `spring-modulith-docs` directory and generated reports; verify artifacts are actually attached on successful builds.
9. When an `OrderPlaced` flow and real database handling exist, write `@ApplicationModuleTest` or integration tests proving event publishing/consumption and transaction state are correct; do not treat successful diagram generation as runtime proof.

**Completion Criteria:**

- Know how to create and share one `ApplicationModules` instance with at least two different consumers.
- Distinguish diagrams/JSON/CSV from JUnit assertions and `verify()`.
- Export deterministic data that preserves modules without dependencies.
- Point out what must be configured separately when exposing metadata to Actuator or observability systems.
- Have a CI quality gate preventing model scope regressions and invalid dependencies, alongside runtime tests where needed.

## 11. Self-Check Questions

1. Why should you check the module inventory before passing `ApplicationModules` to `Documenter` or `ApplicationModulesExporter`?
2. How do `Documenter.writeModuleCanvases()` and `Documenter.writeModulesAsPlantUml()` serve two different needs?
3. Why should `modules.toString()` not be used as a long-term integration format for an external tool?
4. How do `toJson()` and `toFullJson()` differ? Why is schema/adapter versioning needed if a dashboard depends long-term on the output?
5. Why can a CSV containing only `source,target` columns lose information about modules without edges?
6. Can a diagram showing `notifications → orders` be taken as proof that the `OrderPlaced` listener ran successfully?
7. What is the difference between `Documenter.writeModuleMetadata()`, the `/actuator/modulith` endpoint, and runtime observability?
8. If diagrams, JSON, and JUnit reports show only two modules instead of three, which **input component** should you investigate first?
9. Why does `verify()` still need to be paired with `@ApplicationModuleTest` and database/event tests for a real system?

## Summary

`ApplicationModules` is not just an object on which to call `verify()`: it is a **shared architectural data source** that can be passed directly into `Documenter`, `ApplicationModulesExporter`, custom report exporters, and JUnit tests. Build the model from the right root, **assert inventory first**, use structured APIs to generate diagrams, JSON/CSV, and quality gates, and manage generated artifacts in CI. When runtime observation is needed, use the appropriate Actuator/observability components and secure access properly. All outputs from the static model still need to be complemented by `@ApplicationModuleTest`, event testing, database testing, and integration testing to confirm system behavior.

### References

- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html)
- [Spring Modulith — ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith — Documenter API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/docs/Documenter.html)
- [Spring Modulith — ApplicationModulesExporter API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/util/ApplicationModulesExporter.html)
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html)
- [Spring Modulith — Verification](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
