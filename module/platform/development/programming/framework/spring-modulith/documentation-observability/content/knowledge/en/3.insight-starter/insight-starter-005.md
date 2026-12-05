# When to Use the Starter vs. Declaring Separate Artifacts

## Learning Objectives

After this lesson, you will be able to:

- Explain the role of **Spring Modulith Insight starter** in observing application modules of a Spring Boot application.
- Choose between **`spring-modulith-starter-insight`** and individual artifacts such as **`spring-modulith-actuator`**, **`spring-modulith-observability-core`**, and **`spring-modulith-observability-api`**.
- Distinguish runtime observation tools from tools that **generate module documentation** during build/test.
- Declare Maven or Gradle dependencies with the proper **scope**, avoiding duplicate starters, compile/runtime scope mistakes, or missing telemetry export components.
- Verify your choice using the dependency tree, Actuator endpoints, and real observability data.

## 1. Framing the Problem Right: What Do We Want to See in Application Modules?

Suppose a retail application has three application modules: `orders`, `inventory`, and `payments`. The development team has three needs:

1. **Inspect structure:** which modules exist and which module depends on which?
2. **Observe execution flow:** when `orders` calls `inventory`'s API, are spans/traces generated to find slow steps or errors?
3. **Generate long-lived documentation:** produce component diagrams and an Application Module Canvas for pull request reviews or architectural documentation.

All three needs relate to module architecture, yet they do not necessarily use the same dependency. Spring Modulith provides a **convenience starter for runtime insight**, while also publishing separate artifacts for individual capabilities.

In this lesson:

- A **Starter** is an artifact that bundles multiple commonly co-used dependencies, letting you quickly enable a set of capabilities.
- An **Individual artifact** is a specific library declared directly to use only the required feature.
- An **Application module** is a business-organization unit inside an application. It is not another name for a Maven artifact or a Gradle subproject/module.

Distinguishing these three concepts is vital: an application with 10 application modules may still need only **one** `spring-modulith-starter-insight` dependency at runtime.

## 2. What Does Insight Starter Actually Bring In?

According to the Spring Modulith documentation, `spring-modulith-starter-insight` bundles the following components (internal dependency details and scopes may vary across release lines):

| Bundled artifact | Responsibility |
| --- | --- |
| `spring-modulith-actuator` | Exposes application module structure information through Spring Boot Actuator. |
| `spring-modulith-observability-core` | Instruments interactions between modules to produce observability data, including Micrometer observations/spans. |
| `spring-modulith-observability-api` | Observability customization APIs, such as customizing event publication metrics or observation conventions. |
| `spring-boot-starter-actuator` | Spring Boot's general Actuator infrastructure for registering and managing endpoints and integrating operational observability. |

In the dependency table published by Spring Modulith 2.2, the starter carries `spring-modulith-observability-api` at compile scope **in the starter's own POM**, and the other components at runtime scope. However, if **your project declares the starter itself at runtime scope**, that API will not automatically be present on **your project's own compile classpath**. When writing code that uses customization classes from the API, you still need to declare the API at compile scope in your project. This is a practical reason to intentionally combine the starter with an individual artifact.

### 2.1. What the Starter Does Not Provide Automatically

Adding Insight starter **does not mean**:

- Immediately getting a Zipkin, Grafana, or Jaeger UI or a connected exporter;
- Automatically generating PlantUML/AsciiDoc diagrams as versioned docs in the repository;
- Automatically exposing all Actuator endpoints externally over HTTP;
- Automatically propagating trace context across every executor, message broker, or custom protocol;
- Automatically guaranteeing business correctness or exactly-once event processing;
- Automatically replacing dedicated artifacts for the event publication registry/persistence, testing, or documentation.

The starter activates **in-application Insight support**. To send traces to an external system, the application still needs a bridge/exporter and infrastructure configuration matching the Spring Boot version. To generate architectural documentation during build/test, use `spring-modulith-docs` or a test starter containing that artifact.

## 3. When Should You Use `spring-modulith-starter-insight`?

**Prefer the starter** if the team wants both of the following capabilities in a running environment:

- Exposing application module structure via Actuator.
- Observing calls passing through application module APIs and event publications using Spring Modulith's observability integration.

This is a good fit for:

- **New projects** building a modular monolith that want visibility into overall architecture alongside module interactions.
- **Staging environments** for checking the module graph and execution flows during order creation, payment, or fulfillment.
- **Production systems** needing investigation via Actuator/metrics/traces that already have proper authorization, exporter, sampling, and telemetry storage configured.
- **Teams wanting simple configuration**, adopting the standard feature bundle rather than managing individual runtime dependencies.

### 3.1. Maven: starting with the starter

Assuming the project already manages Spring Modulith versions via a BOM compatible with the Spring Boot version in use:

~~~xml
<dependencies>
    <!-- Bundles Spring Modulith Actuator and observability -->
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-insight</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

There is no need to re-declare `spring-modulith-actuator` and `spring-modulith-observability-core` when you only want the default features already pulled in by the starter.

### 3.2. Gradle: same goal, `runtimeOnly` equivalent

~~~groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
~~~

This example also assumes the project has already imported the BOM or an equivalent version management mechanism. Choose **runtime** because observation hooks and endpoints need to operate when the application runs, without necessarily being imported by business code at compile time.

### 3.3. Why "Quick Enablement" Still Requires Verification

After adding the dependency, the team should verify at least:

1. The application starts up and components/modules are detected as expected.
2. The `modulith` endpoint is registered; HTTP accessibility aligns with Actuator and security settings.
3. Micrometer observation/trace data exists for module interactions that are actually instrumented.
4. The telemetry export and collection pipeline works if the team wants to inspect traces in an external backend.

**Having the dependency on the classpath is the starting condition, not proof that the entire observability chain is working.**

## 4. When to Declare Individual Artifacts?

Choose individual artifacts when you **only need part** of the Insight bundle, or need the API at compile scope for custom configuration logic. The main goal is clarifying what capabilities the application must carry at runtime without adding unnecessary infrastructure.

| Practical need | Preferred choice | Mandatory notes |
| --- | --- | --- |
| Need **both module Actuator** and **module observability** | `spring-modulith-starter-insight` | Minimizes dependencies; still configure endpoints/exporters as needed. |
| **Only need `/actuator/modulith`**, no module traces yet | `spring-modulith-actuator` + `spring-boot-starter-actuator` | Configure appropriate HTTP exposure and security. |
| **Only want to instrument module interactions** | `spring-modulith-observability-core` | Add matching Micrometer/Actuator/exporter infrastructure; omit the module actuator endpoint if unused. |
| Want **Java code referencing customizers/conventions** | `spring-modulith-observability-api` at compile scope, plus core or starter at runtime | A runtime-only starter is not enough to compile code importing API types. |
| Want to **generate diagrams and canvases in test/build** | `spring-modulith-docs` in test scope, or `spring-modulith-starter-test` | This is a documentation need, distinct from runtime Insight. |
| Only need to **test module boundaries** | `spring-modulith-starter-test` or appropriate test artifacts | Insight starter is not needed just to run architecture tests. |
| Want to **persist and replay event publications** | Choose events/persistence artifacts per datastore | Insight starter does not replace the event publication registry. |

### 4.1. Case A: only needing to view the module graph via Actuator

An application deployed in an internal network wants to provide module metadata to an architectural monitoring tool, without temporarily instrumenting module method calls. You can select two dependencies:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-actuator</artifactId>
        <scope>runtime</scope>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
</dependencies>
~~~

Gradle equivalent:

~~~groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-actuator'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
}
~~~

Spring Boot Actuator and Spring Modulith actuator have two distinct responsibilities: Boot provides the endpoint mechanism; Modulith provides the specialized endpoint describing application modules. Adding `spring-modulith-actuator` alone without the appropriate Actuator infrastructure will not fully achieve the goal.

Example configuration **explicitly** exposing the `modulith` endpoint over HTTP alongside two selected endpoints:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,modulith
~~~

With the default port and base path, test:

~~~bash
curl -i http://localhost:8080/actuator/modulith
~~~

A typical response describes modules, base packages, and dependency relationships as **JSON**. It is **not** a PlantUML file or pre-rendered diagram image. In production, exposing the endpoint must go hand-in-hand with authentication, authorization, and network restrictions; do not widen the exposed endpoint set just for ad-hoc testing.

### 4.2. Case B: only needing observability, not the structure endpoint

A team already has tools tracking HTTP, database, and message processing; they want to add spans for **interactions at application module boundaries** without enabling `/actuator/modulith`.

They can use:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-observability-core</artifactId>
        <scope>runtime</scope>
    </dependency>

    <!-- Spring Boot observability infrastructure in this example -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
</dependencies>
~~~

Gradle:

~~~groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-observability-core'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
}
~~~

**Boundary of responsibilities:**

- `spring-modulith-observability-core` adds instrumentation related to application modules.
- Spring Boot/Micrometer creates the observation infrastructure and observability system integration.
- The specific bridge/exporter and backend are chosen separately according to your tracing/metrics strategy.

If you only want metrics/traces inside an existing observability system, adding the module graph endpoint is not strictly necessary. However, **do not infer that every method in every package becomes a span**: Spring Modulith's instrumentation scope focuses on components belonging to **application module APIs** and framework-supported behavior.

### 4.3. Case C: wanting to customize metrics or observations from application code

This is a very common scenario for scope errors. Suppose the team wants to add a **channel** tag (a bounded set such as WEB/STORE) to a specific event's metric, or alter span display conventions.

If the project already uses Insight starter at **runtime**:

~~~groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'

    // Allows application Java code to import customization interfaces
    implementation 'org.springframework.modulith:spring-modulith-observability-api'
}
~~~

Or when not wanting the starter:

~~~groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-observability-core'
    implementation 'org.springframework.modulith:spring-modulith-observability-api'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
}
~~~

Customization is supported by Spring Modulith via `ModulithEventMetricsCustomizer`. The snippet below illustrates the idea for a custom application event:

~~~java
@Configuration(proxyBeanMethods = false)
class ModulithObservabilityConfiguration {

    @Bean
    ModulithEventMetricsCustomizer eventMetricsCustomizer() {
        return metrics -> metrics.customize(
            OrderCompleted.class,
            (event, meter) -> meter.tags("channel", event.channel())
        );
    }
}
~~~

**Assumptions of the example:** `OrderCompleted` is an application-defined event type; `event.channel()` returns a **String** value from a small, stable set (e.g., `WEB` or `STORE`). Imports have been omitted; the code must be adapted to your project's actual event model.

Do not place `orderId`, customer ID, email, or request ID in **metric tags**, because the number of distinct values can grow uncontrollably (high cardinality). When you need to look up a specific order, use logs/traces with appropriate data policies; metric tags should favor aggregated dimensions.

Needing the API at compile scope **does not prove you must replace the starter altogether**. Simply add the appropriate API artifact for the custom code.

## 5. Generating Module Documentation Is Different from Enabling Insight

Because the module title includes both **documentation** and **observability**, it is easy to assume Insight starter alone is enough to generate PlantUML diagrams and Canvases. In reality:

- **Insight starter:** operates at **runtime**; helps observe module structure via Actuator and module interactions via telemetry.
- **`spring-modulith-docs`:** serves **test/build**; the `Documenter` API generates documentation (e.g., PlantUML and Application Module Canvases) from the module model.
- **`spring-modulith-starter-test`:** testing support bundle that may pull in `spring-modulith-docs`; when already using starter-test, declaring docs separately is usually unnecessary.

### 5.1. Adding the documentation artifact

~~~xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-docs</artifactId>
    <scope>test</scope>
</dependency>
~~~

Gradle:

~~~groovy
dependencies {
    testImplementation 'org.springframework.modulith:spring-modulith-docs'
}
~~~

Example documentation-generating test (replace `ShopApplication` with your actual application class):

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentationTest {

    @Test
    void generatesArchitectureDocumentation() {
        var modules = ApplicationModules.of(ShopApplication.class);

        new Documenter(modules)
            .writeModulesAsPlantUml()
            .writeIndividualModulesAsPlantUml()
            .writeModuleCanvases();
    }
}
~~~

Output files are written into the **`spring-modulith-docs`** directory under the build output directory (for instance `target/spring-modulith-docs` or `build/spring-modulith-docs`, depending on build tool and version). The library produces **documentation files**; it does not automatically deploy a documentation website and does not need to run in production just to generate these files.

### 5.2. Both Can Be Used Together

A project wanting to generate documentation in CI and observe at runtime can configure:

~~~groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
    testImplementation 'org.springframework.modulith:spring-modulith-docs'
}
~~~

The two dependencies serve two different stages in the application lifecycle. If the project already has `spring-modulith-starter-test`, inspect the dependency tree before declaring an extra `spring-modulith-docs`.

## 6. Decision Flowchart

~~~mermaid
flowchart TD
    A["Which capability is needed?"] --> B{"Need runtime insight?"}
    B -->|"No"| C{"Need diagrams/canvas generation or tests?"}
    C -->|"Yes"| D["spring-modulith-docs or starter-test in test scope"]
    C -->|"No"| E["Do not add Insight just because application modules are used"]
    B -->|"Yes"| F{"Need both module Actuator and observability?"}
    F -->|"Yes"| G["spring-modulith-starter-insight at runtime"]
    F -->|"Actuator only"| H["spring-modulith-actuator + Boot Actuator"]
    F -->|"Observability only"| I["spring-modulith-observability-core + telemetry infrastructure"]
    G --> J{"Does code import customization APIs?"}
    I --> J
    J -->|"Yes"| K["Add spring-modulith-observability-api at compile"]
    J -->|"No"| L["Verify runtime and data export path"]
    K --> L
    H --> L
~~~

**How to read the flowchart:** choose based on **required capabilities and lifecycle timing**. Do not try to eliminate the starter just because an application is large; conversely, do not add the starter to every service if only a structural endpoint is needed.

## 7. Decision Examples Based on Real Requirements

### Scenario 1 — Modular monolith demo project

**Requirement:** want to view `/actuator/modulith`, and also trace calls when `orders` invokes `inventory`.

**Choice:** `spring-modulith-starter-insight` at runtime.

**Follow-up work:** enable/restrict desired endpoints and configure telemetry export if traces need to be viewed in a backend.

**Reason:** this is the exact set of capabilities pre-bundled by the starter.

### Scenario 2 — Architecture team only needs the runtime module list

**Requirement:** an internal dashboard reads module-description JSON to compare against the approved architecture; module spans are not needed yet.

**Choice:** `spring-modulith-actuator` and Spring Boot Actuator.

**Reason:** scope deployment to only the needed feature; avoid bringing in module instrumentation before it is required.

### Scenario 3 — System already has distributed tracing but lacks module boundaries

**Requirement:** keep the existing telemetry pipeline and add spans at boundaries between application modules. The team does not want to expose the module graph endpoint.

**Choice:** `spring-modulith-observability-core` alongside the existing Micrometer infrastructure.

**Reason:** increase trace granularity by module without bundling all of Insight. Verify context propagation across asynchronous flows separately.

### Scenario 4 — CI needs architecture diagrams for reviewers

**Requirement:** generate component diagrams and module canvases on every test run; production must not include the `modulith` Actuator endpoint or module spans.

**Choice:** `spring-modulith-docs` in test scope (or `spring-modulith-starter-test` if module tests are also needed).

**Reason:** generated documentation is a **build artifact**; Insight starter is not a replacement for `Documenter`.

### Scenario 5 — Production uses Insight and needs custom metrics

**Requirement:** module spans and Actuator are already in place; need to add a bounded business tag to an event metric.

**Choice:** keep `spring-modulith-starter-insight` at runtime, and **add** `spring-modulith-observability-api` at compile scope.

**Reason:** configuration code must compile against public API types; runtime scope does not grant compile-time visibility to application sources.

## 8. Scope and Versions: Where Configuration Most Often Goes Wrong

### 8.1. Using dependencies in the right lifecycle phase

| Scope | Commonly used for | Why |
| --- | --- | --- |
| Maven `runtime` / Gradle `runtimeOnly` | Insight starter, Modulith actuator, observability core | Support is created and used when the application runs. |
| Maven `compile` / Gradle `implementation` | Directly imported observability APIs; Boot infrastructure used by app code/config | Needed at compile time or used directly by the project as an implementation dependency. |
| Maven `test` / Gradle `testImplementation` | `spring-modulith-docs`, module test support | No need to package doc-generation/testing tools into production runtime. |

Do not mechanically apply "every Modulith artifact is runtime": artifacts providing annotations or interfaces imported by application code must be on the **compile classpath**; test/documentation libraries usually only belong on the **test classpath**.

### 8.2. Managing versions with the BOM

Spring Modulith provides a BOM so artifacts from the same family use compatible versions. With Maven, you can declare (the example below uses an illustrative version; choose a version compatible with your project's Spring Boot):

~~~xml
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
~~~

Once the BOM is imported, the Spring Modulith dependencies in the examples above do not need individual `<version>` tags. With Gradle, one approach is:

~~~groovy
dependencies {
    implementation platform('org.springframework.modulith:spring-modulith-bom:2.2.0')
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
~~~

This example only illustrates BOM usage; actual dependency management may be supplied by a Spring Boot plugin or organization parent build. **Do not assume every Spring Boot project is compatible with Modulith 2.2.0**: check the compatibility matrix for your chosen version. Also, Spring Modulith documentation changes over time; verify exact artifact names or capabilities against your actual release.

### 8.3. Avoiding purpose-redundant dependencies

The two extra declarations below are usually unnecessary when not customizing:

~~~groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'

    // The starter already brings these supporting parts in:
    runtimeOnly 'org.springframework.modulith:spring-modulith-actuator'
    runtimeOnly 'org.springframework.modulith:spring-modulith-observability-core'
}
~~~

Gradle/Maven typically resolve the same artifact to a single version in the graph, so "duplicate declarations" do not necessarily mean two JARs get packaged. The main problem is that **configuration intent becomes unclear**, version overrides happen more easily, and maintainers struggle to tell which dependencies are truly needed.

If you are forced to exclude or replace a transitive dependency due to a conflict, carefully inspect the dependency tree and test the related feature before deciding. **Never exclude a component just because it looks unused** without understanding where the starter relies on it.

## 9. Verifying Configuration After Selection

A dependency choice is sound when it both **fits the goal** and **is verified at runtime/build**.

| Verification | How to check | Expected outcome |
| --- | --- | --- |
| **Classpath** | With Maven run `mvn dependency:tree`; with Gradle run `./gradlew dependencies --configuration runtimeClasspath`. | Exact required artifacts present, synchronized versions; no unexpected surprising dependencies. |
| **Modulith Actuator** | Check Actuator endpoints and try `GET /actuator/modulith` in an authorized environment. | JSON describing modules appears once dependencies and exposure are configured properly. |
| **Observability** | Trigger a business flow from `orders` to `inventory` via the module API and inspect spans/metrics in your configured tool. | Real signals appear from corresponding instrumentation; not merely confirming app startup. |
| **Context propagation** | Send an asynchronous event or route via executor/broker and observe relationships between spans. | Proper correlation appears if propagation configuration supports that path. |
| **Documentation** | Run the test invoking `Documenter` and inspect the output folder. | PlantUML/Canvas files are generated, matching the tested source code. |
| **Security and cost** | Review which endpoints are actually exposed, volume of spans/metrics, sampling, and cardinality. | Only necessary data is enabled/collected, with access controls in place. |

### 9.1. When "the starter is added, but no traces appear"

Walk through these questions in order:

1. **Is an instrumented call path executed?** Trace a call passing through an application module's API rather than calling a private internal method.
2. **Is a Micrometer observation/tracing bridge present?** Recording spans inside the app differs from having an exporter ship spans out.
3. **Are the exporter and backend working?** Address, authentication, protocol, and connectivity may be misconfigured.
4. **Did sampling drop the request?** Tracing may record only a fraction of requests.
5. **Does it cross an async boundary?** Verify context propagation appropriate to the actual execution mechanism.

Replacing `spring-modulith-starter-insight` with a list of individual artifacts is **not the default fix for exporter or sampling issues**. Classify the error by layer before changing dependencies.

### 9.2. When "Modulith is present, but no diagrams appear"

Ask clearly **where the diagrams are expected**:

- If you want **JSON module structure from the running application**, use Modulith Actuator.
- If you want **diagram/canvas files for documentation**, run `Documenter` with `spring-modulith-docs` during test/build.

These are two distinct outputs. Configuring one does not automatically produce the other's output.

## 10. Dependency Decision Exercises

**Exercise 1.** A Spring Boot project already has Actuator and only wants to add an endpoint describing modules, without adding module spans. Which artifact should be chosen? What additional configuration must be verified?

**Exercise 2.** A team adds `spring-modulith-starter-insight` via Gradle `runtimeOnly`. A configuration class imports `ModulithEventMetricsCustomizer` but fails to compile. Explain the cause and write the minimal dependency change.

**Exercise 3.** CI needs to generate PlantUML on every build, but production must not have the module Actuator endpoint. Is Insight starter needed? Which scope choice is appropriate?

**Exercise 4.** Production already has Insight starter and HTTP success metrics, yet no module-call traces appear in the backend. List hypotheses regarding instrumentation, tracing bridge, exporter, and sampling.

**Exercise 5.** A team wants to use a single dependency to both collect traces and guarantee event publications are never lost. Why does that expectation exceed Insight starter's scope? Which capability must be designed separately?

## 11. Takeaways and References

**Dependency selection rule:** When you need **both module Actuator and observability at runtime**, choose **`spring-modulith-starter-insight`** for clean configuration. When you only need **one capability** or must **import customization APIs at compile time**, declare the **corresponding artifact**. When the goal is **generating diagrams or Canvases**, use **`spring-modulith-docs` in test/build**. Always check version compatibility, scope, and actual observability behavior, including exporters, context propagation, and Actuator security.

Further reading (official Spring Modulith documentation; details may vary across releases):

- [Production-ready Features — Insight starter, Actuator, and Observability](https://docs.spring.io/spring-modulith/reference/production-ready.html).
- [Appendix — starter/artifact list and scopes](https://docs.spring.io/spring-modulith/reference/appendix.html).
- [Documenting Application Modules — Documenter and Application Module Canvas](https://docs.spring.io/spring-modulith/reference/documentation.html).
- [Spring Modulith Reference — versions, BOM, and general guide](https://docs.spring.io/spring-modulith/reference/).
