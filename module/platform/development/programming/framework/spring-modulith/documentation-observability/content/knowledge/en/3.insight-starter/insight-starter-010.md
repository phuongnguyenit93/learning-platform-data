# Inspecting the Dependency Graph After Adding the Starter

## 1. Why Inspect the Graph?

In a Spring Boot application using **Spring Modulith**, `spring-modulith-starter-insight` brings module observability features into the runtime environment, letting you inspect architectural metadata via Spring Boot Actuator and module instrumentation. Adding the starter is a small edit in Gradle/Maven, yet you must verify that the application resolved dependencies properly and that the business module model preserves its designed boundaries.

Consider a retail system with three application modules: `order`, `payment`, and `inventory`. After adding Insight starter, answer:

1. Is the starter present on the **runtime classpath**, and do accompanying libraries have compatible versions?
2. Does Spring Modulith still recognize the three modules and their expected dependency relationships?
3. Does Actuator data match the graph analyzed from source code?
4. If an unexpected edge or artifact appears, should you fix source code, build dependencies, or runtime configuration?

This lesson belongs to the **Insight starter** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. The overarching goal is using Spring Modulith to generate application module boundary documentation and observe interactions in Spring Boot. Inspecting the dependency graph is a prerequisite before using the module graph, Actuator, event metrics, tracing, and context propagation to compare architecture against actual behavior.

## 2. Two Different Types of Dependency Graphs

| Attribute | Build dependency graph | Application module dependency graph |
| --- | --- | --- |
| Nodes | Artifacts/libraries such as `spring-modulith-starter-insight` | Business modules such as `order` and `payment` |
| Edges | Artifact A directly/transitively depends on artifact B | Code in module A references types or APIs in module B |
| Source | Gradle/Maven dependency resolution mechanism | Package and class analysis by Spring Modulith |
| Tools | `dependencies`, `dependencyInsight`, `dependency:tree` | `ApplicationModules`, `verify()`, Documenter, Actuator |
| What to confirm | Starter is present, versions match, no conflicts | Valid dependency directions, no unexpected edges/cycles |

**After adding the starter, the library graph usually grows; the business module graph does not change on its own unless source code changes.** An observability library does not create a business call from `order` to `inventory` by itself.

There is another concept: **runtime traces**. A trace describes calls that were instrumented and executed within a single request; it does not list every static edge in code. This lesson uses the module graph as the architectural baseline, then connects Actuator and traces in the runtime verification step.

```mermaid
flowchart TB
    subgraph A["Build library tree"]
      App["Spring Boot Application"] --> Starter["spring-modulith-starter-insight"]
      Starter --> Libs["Resolved runtime dependencies"]
    end
    subgraph B["Application module graph"]
      Order["order"] --> Payment["payment"]
      Inventory["inventory"] -->|"imports OrderPlaced"| Order
    end
    subgraph C["When the application runs"]
      Endpoint["Actuator: module model"]
      Trace["Tracing: execution span chain"]
    end
    B -.-> Endpoint
    B -.-> Trace
```

This diagram is a conceptual model. **Do not infer an exact list of transitive artifacts from the diagram**: actual dependencies depend on versions, BOMs, and build configuration, so inspect your project's actual resolution output.

## 3. Establishing the Expected Graph Before Making Changes

Example package layout:

```text
com.example.shop
├── ShopApplication.java
├── order/
│   ├── OrderService.java
│   └── OrderPlaced.java
├── payment/
│   └── PaymentOperations.java
└── inventory/
    └── InventoryOnOrderPlaced.java
```

Assume `OrderService` in module `order` uses `payment`'s API to process payment, and a listener in `inventory` imports the `OrderPlaced` event type exposed by `order`:

| Source module | Target module | Meaning |
| --- | --- | --- |
| `order` | `payment` | Uses payment API: **expected** |
| `inventory` | `order` | Imports `OrderPlaced` event type: **expected** |
| `order` | `inventory` | **Unexpected** if communicating via events and source knows nothing of the listener |
| `payment` | `inventory` | **Unexpected** unless explicitly required by design |

Distinguish two easily confused directions:

- **Source-code dependency:** `inventory → order` because the listener imports `OrderPlaced`.
- **Runtime event flow:** `order` publishes `OrderPlaced`, then `inventory` may handle it. This does not require `order` code to import `inventory`'s listener class.

Ideally, save the pre-starter graph and analysis results as a baseline in CI artifacts or change notes. Without a baseline, write down a table of expected relationships to compare after running.

## 4. Inspecting the Build Dependency Graph with Gradle

### 4.1. Declaring Insight starter

In Gradle Groovy DSL, when the project uses a Spring Modulith BOM compatible with the current Spring Boot version:

```groovy
dependencies {
    implementation platform(
        "org.springframework.modulith:spring-modulith-bom:${springModulithVersion}"
    )

    implementation "org.springframework.modulith:spring-modulith-starter-core"
    runtimeOnly "org.springframework.modulith:spring-modulith-starter-insight"
}
```

`springModulithVersion` is a project configuration variable. **Do not pick a Spring Modulith version arbitrarily**: it must match your Spring Boot line and managed dependencies. If the project already imports the BOM differently, reuse that mechanism and avoid scattering version definitions.

Placing Insight starter in `runtimeOnly` is appropriate when only runtime observation features are needed. Therefore, inspect **`runtimeClasspath`**—do not conclude the starter is missing simply because it does not appear in `compileClasspath`.

### 4.2. Listing resolved libraries

In PowerShell from the project root directory:

```powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
```

On macOS/Linux, run `./gradlew dependencies --configuration runtimeClasspath`. Look for `org.springframework.modulith:spring-modulith-starter-insight` and its transitive dependency branches. Pay attention to Spring Modulith Actuator/observability components, Spring Boot/Micrometer artifacts, and version changes caused by resolution.

To find out *why* an artifact was selected:

```powershell
.\gradlew.bat dependencyInsight --dependency spring-modulith-starter-insight --configuration runtimeClasspath
```

If an unexpected Micrometer or Spring Boot library appears, run `dependencyInsight` again with that artifact's name. Analyze results by:

- Whether the dependency is declared directly or pulled in transitively.
- Requested version versus the version Gradle actually chose.
- Which BOMs, constraints, or dependency paths influenced the choice.
- Whether any dependency resolution errors or compatibility line mismatches exist.

Gradle uses `->` when a requested version is overridden and `(*)` for a previously displayed repeated branch; read according to Gradle's notation rather than treating every branch as a separate library copy.

**Build-layer PASS:** The starter is present on `runtimeClasspath`, artifacts resolve cleanly, and their versions are compatible. This confirms dependencies only; it **does not yet prove** Actuator endpoints or the tracing backend are running.

## 5. Inspecting the Build Dependency Graph with Maven

Example managing versions with a BOM and using Insight only at runtime:

```xml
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
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-core</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-insight</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

`spring-modulith.version` should be set in the existing Maven config to a compatible version. If the BOM is already imported in a parent POM, do not add it again.

View the entire dependency tree:

```powershell
.\mvnw.cmd dependency:tree
```

To quickly view only Spring Modulith artifacts:

```powershell
.\mvnw.cmd dependency:tree -Dincludes=org.springframework.modulith
```

On macOS/Linux, use `./mvnw`. When investigating deep conflicts, return to the **full dependency tree** and `dependencyManagement` config, since filters can hide dependency sources from other groups. An artifact appearing in the Maven tree confirms dependency resolution, but does not replace runtime checks.

## 6. Inspecting the Application Module Dependency Graph

### 6.1. Verifying architectural boundaries

The `ShopApplication` class must sit in the root package matching the analyzed modules. You can use JUnit 5:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void moduleDependenciesMustBeValid() {
        ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

        modules.verify();
    }
}
```

`ApplicationModules` analyzes application modules and `verify()` checks rules enforced by Spring Modulith, such as cycles or references to internals not exposed by the module model. A PASS confirms no violations were detected within the checked scope. It **does not automatically prove** the graph matches every business design expectation: a new dependency edge may be technically valid yet architecturally unintended. That is why you must still inspect and compare the graph.

### 6.2. Exporting diagrams with Documenter

To save the graph as documentation or compare it in pull requests, add the docs artifact to test scope (version managed by the BOM):

```groovy
dependencies {
    testImplementation "org.springframework.modulith:spring-modulith-docs"
}
```

JUnit example generating diagrams:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentationTests {

    @Test
    void generateModuleDiagrams() {
        ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

        new Documenter(modules)
            .writeModulesAsPlantUml()
            .writeIndividualModulesAsPlantUml();
    }
}
```

The output consists of **static** dependency diagrams. Check the output directory used by Documenter in your project version and archive the artifacts for review. When comparing before/after, look at:

1. Module list and module identifiers.
2. Direction of each edge (consuming module → providing module).
3. Dependency types or referenced APIs if provided by the diagram/details.
4. New modules, missing modules, new edges, or new cycles.

Expected example graph:

```mermaid
flowchart LR
    Order["order"] -->|"calls API"| Payment["payment"]
    Inventory["inventory"] -->|"imports OrderPlaced"| Order
```

If an `order → inventory` edge appears in the graph after adding the starter, first search for source references such as `OrderService` injecting `InventoryService`, importing a DTO owned by `inventory`, or calling an internal class. Adding the starter **does not** create new business references itself; if code was also edited in the same pull request, inspect the source diff to find the cause.

## 7. Cross-Checking the Graph via Actuator After Adding Insight

Once the application has the matching Actuator/Modulith components on the runtime classpath and the endpoint is enabled, you can fetch the module model from the running application. Development configuration example:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,modulith,metrics"
```

Start the application, then call from PowerShell:

```powershell
curl.exe -i http://localhost:8080/actuator
curl.exe -i http://localhost:8080/actuator/modulith
```

Adjust host, `server.port`, `management.server.port`, or `management.endpoints.web.base-path` if customized. With Spring Security, provide valid authentication/authorization. Avoid exposing internal architectural metadata on the public Internet.

Read the response data to verify the module list, names/identifiers, and dependency metadata, then compare against `ApplicationModules`/Documenter results. **Do not hard-code a JSON structure from an old example**: endpoint payload formatting can vary across Spring Modulith versions.

Next steps when output is unexpected:

| Symptom | What to check next |
| --- | --- |
| `404 Not Found` | Is the endpoint enabled and exposed; does runtime classpath have required components; are URL/port/path right? |
| `401/403` | Spring Security, permissions, tokens, or Actuator security configuration |
| `500` | Startup logs and endpoint exceptions, then check for library conflicts |
| Missing module in output | Root package, package layout, module detection rules, or running the wrong build/profile |
| Unexpected dependency edge | Imports, injections, type references, and related source code changes |

A successful endpoint response proves the running application can expose its **module model**. It does not mean every relationship in the graph executed during the last request, nor does it guarantee zero business errors.

## 8. Connecting the Dependency Graph with Metrics and Tracing

After verifying the graph, execute a real order-creation flow:

1. Call the API so the request enters `order` and invokes `payment`'s public API.
2. If `order` publishes the `OrderPlaced` domain event, inspect event meters at `/actuator/metrics` after the event has been published.
3. If Micrometer Tracing with a tracer/exporter/backend is configured, open a trace and locate instrumented module-entry spans.
4. Compare the calls visible in the trace against the static graph; explain any differences via runtime conditions, instrumentation, sampling, or context propagation.

| Signal | What it proves | What it does not prove on its own |
| --- | --- | --- |
| Starter on runtime classpath | Libraries resolved | Endpoints/tracing are working |
| `modules.verify()` PASS | No violations detected under checked rules | Every edge aligns with intended design |
| `/actuator/modulith` returns data | Application can expose its module model | All edges executed in a single transaction |
| Event counter increments | Event was published per corresponding observation point | Listener succeeded |
| Module span exists in trace | A call was instrumented and recorded/exported | Every call will produce a span |

**Insight starter does not mean a tracing backend is configured.** To export traces to Zipkin/Tempo/Jaeger or another platform, the application needs a compatible tracer, exporter, and backend connection. Sampling can leave some transactions without stored traces; context propagation determines whether span linkage survives across asynchronous flows. Similarly, making `/actuator/prometheus` work requires adding a Prometheus registry and configuring exposure appropriately.

## 9. Example Change Review

Suppose a pull request adds Insight starter without modifying business logic. Evaluation table:

| Aspect | Before | After | Expectation |
| --- | --- | --- | --- |
| Build dependency tree | No Insight | Insight and transitives added | Resolves cleanly, matching versions |
| Module list | `order`, `payment`, `inventory` | Unchanged | No unexpected modules introduced |
| Module edges | `order → payment`, `inventory → order` | Unchanged | No unexpected edges/cycles |
| Architecture check | `verify()` PASS | `verify()` PASS | No new violations |
| Actuator module model | Not checked/exposed | Module model readable | Returns graph matching running code |
| Observability | Absent or unclear | Capable of instrumenting modules | Data appears when matching flows run and config supports it |

**Scenario A:** The build includes Insight and Gradle/Maven resolves cleanly, yet `/actuator/modulith` returns 404. Do not rush to edit module source code: check runtime dependencies, endpoint enablement/exposure, Spring Security, and URL. If it still fails, check logs for auto-configuration and library compatibility.

**Scenario B:** A `payment → inventory` edge appears in the graph after a developer adds `import ...inventory.internal.StockGateway` inside `payment`. If it violates boundaries, `verify()` may fail; even if it does not fail, compare against design. Fixes include switching to a public API call, communicating via events, or intentionally adjusting module boundaries. **Changing Gradle/Maven dependencies cannot fix an invalid Java reference.**

## 10. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "A longer dependency tree means the module graph changed." | Library dependencies and business module dependencies are two separate graphs. |
| "Not seeing Insight in `compileClasspath` means it wasn't added." | `runtimeOnly` appears on `runtimeClasspath`. |
| "Having the Insight JAR guarantees traces will appear." | You also need a matching tracer/exporter/backend, sampling, and propagation. |
| "`verify()` PASS means every edge matches the intended design." | You still need to compare the graph against expected relationships. |
| "`order` sends an event to `inventory`, so the graph must show `order → inventory`." | When the listener imports `order`'s event type, the source dependency edge can be `inventory → order`. |
| "No span means no static dependency." | Traces only show calls that actually ran, were instrumented, and were stored/exported. |
| "A 404 endpoint means Spring Modulith detected no modules." | It can also result from endpoint settings, exposure, security, or URL. |

## 11. Practice Checklist

- [ ] Select compatible Spring Boot and Spring Modulith versions.
- [ ] Declare `spring-modulith-starter-insight` in the right scope and confirm it is on the runtime classpath.
- [ ] Use `dependencies/dependencyInsight` or `dependency:tree` to inspect actual libraries and version selection sources.
- [ ] Distinguish the artifact tree from the application module graph.
- [ ] Run `ApplicationModules.of(ShopApplication.class).verify()` to catch architectural violations.
- [ ] Inspect the graph from Documenter and compare the module list and edge directions against initial expectations.
- [ ] Verify `/actuator/modulith` using the right port, path, permissions, and exposure configuration.
- [ ] Test a real request/event when needed and cross-check Actuator/traces without confusing traces with the module graph.
- [ ] Record any before/after differences and identify whether the cause lies in the build, source code, or runtime environment.

## References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Insight starter, Actuator, and observability.
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): Application modules, APIs, and module dependencies.
- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html): Documenter and module diagrams.
- [Gradle — Viewing Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies` and `dependencyInsight`.
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): Maven dependency tree.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): Configuring and securing Actuator endpoints.
