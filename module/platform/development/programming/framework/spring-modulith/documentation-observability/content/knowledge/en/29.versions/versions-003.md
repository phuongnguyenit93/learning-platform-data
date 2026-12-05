# Checking Insight Starter Artifact Changes

## Objectives and Scope

The **Spring Modulith Insight starter** is a convenient integration point for observing the structure and runtime behavior of application modules in a Spring Boot application. The starter combines **Actuator** support for exposing module structure with **observability** support for recording inter-module interactions via Micrometer. When upgrading Spring Modulith, the starter name may remain the same, while **its transitive artifacts, scopes, and compile-time APIs** can change.

This lesson belongs to the **Versions** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module: using Spring Modulith to generate documentation of application module boundaries, inspect the module graph via Actuator, and check event metrics, tracing, and context propagation at runtime.

After this lesson, you can:

1. Identify the exact Maven coordinates of the Insight starter by version, distinguishing the starter name from its transitive dependencies.
2. Compare the Insight starter's dependency structure between Spring Modulith **1.4.x** and **2.x**, especially the observability artifacts.
3. Pin and align versions using the Spring Modulith BOM in Maven or Gradle.
4. Inspect dependency trees on both the **compile classpath** and **runtime classpath**, detecting legacy, duplicate, and conflicting versions.
5. Verify on a running application that the Modulith Actuator, event metrics, and module spans continue working after an upgrade.
6. Build a migration and rollback checklist to avoid mistaking a green build for observability compatibility.

> **Documentation baseline:** examples compare Spring Modulith **1.4.x** and **2.2.0**. Per the **2026-11-19** release announcement, Spring Modulith 2.2.0 is GA and built against Spring Boot 4.2 / Spring Framework 7.1. If your project targets another line, review the BOM, compatibility matrix, and POM for that exact version. Deployment configurations shown are illustrative examples; no assumption is made about the learner's active project version.

## 1. What Problem Does the Insight Starter Solve?

An e-commerce application contains the **orders**, **payments**, and **shipping** application modules. Static analysis tools can generate module graph documentation describing relationships between packages, public APIs, and listeners. At runtime, operations teams also need to know:

- Which modules does Spring Modulith recognize?
- Does `orders` invoke the `payments` module API during an actual transaction?
- How frequently are application events emitted?
- Do synchronous and asynchronous execution paths show up in distributed traces?
- After updating Spring Modulith, do the module boundaries exposed by Actuator and runtime metrics match prior baselines?

The **Insight starter** bundles the pieces needed to surface that information in a runtime environment. However, it does not provide a complete observability stack by itself: viewing traces in Zipkin, Grafana, or an OTLP backend still requires an appropriate tracing bridge, exporter/collector, and configuration.

Different components carry distinct responsibilities:

| Component | Responsibility |
|---|---|
| **spring-modulith-starter-insight** | Convenience starter bundling Actuator and observability dependencies |
| **spring-modulith-actuator** | Registers the Modulith endpoint exposing the module model at runtime |
| **spring-modulith-observability** in 1.4 | Module interaction observation infrastructure in the older artifact layout |
| **spring-modulith-observability-api** in 2.x | Separated observability extension/customization APIs |
| **spring-modulith-observability-core** in 2.x | Instrumentation implementation and runtime observability components |
| **spring-boot-starter-actuator** | Spring Boot's shared Actuator and Micrometer infrastructure |
| **Micrometer Tracing bridge + exporter** | Converts observations/spans into trace data sent to a backend |

**Do not confuse:** the **spring-modulith-docs** dependency generates architecture documentation via `Documenter`, typically in test scope. The Insight starter targets runtime Actuator and observability; it does not replace the documentation artifact or module-boundary verification tests.

## 2. Key Change: Starter Name Preserved, Observability Artifacts Changed

According to the starter POM listings in the official documentation:

| Criterion | Spring Modulith 1.4.x | Spring Modulith 2.2.0 |
|---|---|---|
| Maven group | `org.springframework.modulith` | `org.springframework.modulith` |
| Starter artifact | `spring-modulith-starter-insight` | **Still** `spring-modulith-starter-insight` |
| Typical starter scope | `runtime` | `runtime` |
| Module Actuator | `spring-modulith-actuator` | `spring-modulith-actuator` |
| Observability implementation | `spring-modulith-observability` | **`spring-modulith-observability-core`** |
| Separate observation API | No corresponding standalone artifact | **`spring-modulith-observability-api`** |
| Spring Boot Actuator | `spring-boot-starter-actuator` | `spring-boot-starter-actuator` |

Reference sources are the **Spring Modulith modules / starter POMs** tables in the [1.4](https://docs.spring.io/spring-modulith/reference/1.4/appendix.html) and [2.2](https://docs.spring.io/spring-modulith/reference/2.2/appendix.html) documentation. Dependency names in the table reflect what is published in the docs; to confirm the exact **resolved versions**, inspect the POM or dependency tree of an actual build.

Change diagram:

~~~mermaid
flowchart TB
    subgraph OLD["Spring Modulith 1.4.x"]
        S1["spring-modulith-starter-insight"]
        S1 --> A1["spring-modulith-actuator"]
        S1 --> O1["spring-modulith-observability"]
        S1 --> B1["spring-boot-starter-actuator"]
    end
    subgraph NEW["Spring Modulith 2.2.x"]
        S2["spring-modulith-starter-insight"]
        S2 --> A2["spring-modulith-actuator"]
        S2 --> OAPI["spring-modulith-observability-api"]
        S2 --> OCORE["spring-modulith-observability-core"]
        S2 --> B2["spring-boot-starter-actuator"]
    end
~~~

The key lesson here is the distinction between **direct dependency coordinates** and the **transitive dependency graph**:

- If the application only declares `spring-modulith-starter-insight`, the direct dependency name remains valid in the newer version, while the transitive dependency layout has changed.
- If the application explicitly declared the legacy `spring-modulith-observability` artifact, review and migrate it to the corresponding new artifact when moving from 1.4 to 2.x.
- If your source code uses observability customization APIs directly, inspect package names, Java APIs, signatures, and the **compile classpath**; a runtime-only artifact is not necessarily available for compile-time imports.

**Do not conclude the starter was removed or renamed** simply because `spring-modulith-observability` no longer appears in the newer version's dependency tree.

## 3. Why Do Artifact Changes Affect a Project?

Consider three applications that all include the Insight starter, used in different ways.

### Case A: Using Only Actuator and Module Spans

The application declares only the starter and does not import observability classes in Java. When upgrading, the main work is updating the **BOM**, verifying that the corresponding artifacts resolve, and testing runtime behavior. Transitive artifact changes may require zero business code edits.

### Case B: Importing Metrics/Observation Customization APIs

The application defines beans customizing conventions or event metrics using APIs provided by Spring Modulith. If the starter is declared `runtimeOnly`, the compile classpath **does not automatically expose** those classes. In 2.x, declaring `spring-modulith-observability-api` at compile scope is the explicit choice when source code imports those APIs.

Conceptual Gradle example:

~~~groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'

    // Add only if application code uses observability APIs.
    implementation 'org.springframework.modulith:spring-modulith-observability-api'
}
~~~

Which artifact to declare at compile scope must match the actual imported classes and the API of the version in use. If an old tutorial imports a class that was removed or moved to another package, adding a dependency alone may not fix it; update the code to the new API.

### Case C: Adding Observability Standalone Without the Insight Starter

An application that only wants module spans—without `/actuator/modulith`—can declare **`spring-modulith-observability-core`** directly in 2.x. In 1.4.x, the corresponding artifact name is **`spring-modulith-observability`**. Declaring the umbrella starter and then unconditionally re-declaring all equivalent runtime artifacts makes configuration confusing and increases version conflict risk.

## 4. Synchronizing Versions with the Spring Modulith BOM

A **BOM (Bill of Materials)** manages the versions of a related artifact set. It prevents scenarios where the starter resolves to the new version while observability/actuator resolves to a different branch due to direct declarations, plugins, or transitive overrides.

Examples use **Spring Modulith 2.2.0** as an illustrative baseline. Before applying, confirm that your current Spring Boot version is compatible with the target Modulith line and companion libraries, especially when moving from Boot 3 to Boot 4.

### 4.1. Maven

Add the BOM inside `dependencyManagement`:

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

Add the starter without repeating the version on each dependency:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-insight</artifactId>
    <scope>runtime</scope>
  </dependency>
</dependencies>
~~~

If your code explicitly imports observability customization APIs in 2.x, additionally declare:

~~~xml
<dependency>
  <groupId>org.springframework.modulith</groupId>
  <artifactId>spring-modulith-observability-api</artifactId>
</dependency>
~~~

Maven's default scope is `compile`. Do not arbitrarily replace `spring-modulith-observability-api` with `spring-modulith-observability-core` at compile scope; the two artifacts serve different roles.

### 4.2. Gradle

**Gradle Groovy DSL** example using the BOM as a `platform`:

~~~groovy
dependencies {
    implementation platform('org.springframework.modulith:spring-modulith-bom:2.2.0')
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'

    // Use when source code calls customization APIs directly:
    implementation 'org.springframework.modulith:spring-modulith-observability-api'
}
~~~

Projects using the `io.spring.dependency-management` plugin can also import the BOM via a `dependencyManagement` block. Choose **one dependency management strategy used consistently by the project**, and inspect effective dependencies since the Spring Boot plugin, other platforms, and version constraints can influence resolution.

**Do not mix pinned versions:**

~~~groovy
// Example prone to branch skew; avoid during upgrades:
runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight:2.2.0'
runtimeOnly 'org.springframework.modulith:spring-modulith-observability:1.4.14'
~~~

When an old artifact remains on the runtime classpath, the build may fail resolution or exhibit incompatible runtime behavior. Identify the source from the dependency tree and remove legacy declarations after updating to the BOM; do not apply blind exclusions to mask conflicts.

### 4.3. Checking Spring Boot Compatibility

Spring Modulith 1.4.x is documented for the Spring Boot 3.x ecosystem; the 2.2.0 release moves its build baseline to Spring Boot 4.2 / Spring Framework 7.1. This entails changes beyond the starter itself, such as Java baseline, Micrometer, Spring Framework, and Jakarta/Jackson dependencies in your application.

Therefore:

1. Identify the active Spring Boot version and Modulith line.
2. Identify an upgrade target supporting the corresponding Boot version via the **official compatibility matrix**.
3. Update the BOM and dependencies together, then inspect the classpath.
4. Run architecture, Actuator, and tracing verification tests before considering the upgrade complete.

A successful `mvn package` only proves the modules compiled and packaged under that build configuration; it does not prove observability auto-configurations are active or spans actually reach the tracing backend.

## 5. Inspecting Exactly Which Artifacts Are Resolved

Before changing dependencies, save the dependency tree output as a **baseline**. Re-run the following commands after updating the BOM and compare. The commands below are for learners to execute at the root of a Maven or Gradle project, not outputs captured in this lesson.

### 5.1. Maven Dependency Tree

~~~bash
mvn dependency:tree -Dincludes=org.springframework.modulith
~~~

To save the full inspection report:

~~~bash
mvn dependency:tree -DoutputFile=target/modulith-dependency-tree.txt
~~~

The second command writes the application report into the `target` directory when executed. If you only see part of the expected dependencies, remove the filter to inspect Spring Boot Actuator, Micrometer, and your exporter as well.

When an imported class cannot be found, in addition to the dependency tree you can run:

~~~bash
mvn help:effective-pom
~~~

This checks the BOM and effective versions inherited from the parent or `dependencyManagement`, rather than reading only the child POM.

### 5.2. Gradle: runtimeClasspath and compileClasspath

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencies --configuration compileClasspath
~~~

Look up a specific artifact:

~~~bash
./gradlew dependencyInsight \
  --configuration runtimeClasspath \
  --dependency spring-modulith-starter-insight

./gradlew dependencyInsight \
  --configuration runtimeClasspath \
  --dependency spring-modulith-observability-core
~~~

On Windows PowerShell, put the command on a single line and use `.\gradlew.bat` instead of `./gradlew`.

**Why inspect both classpaths?** Because a `runtimeOnly` starter normally appears on the runtime classpath, not the compile classpath. If source code directly uses an observability API, that API must appear on the compile classpath via a dependency in an appropriate scope.

### 5.3. Expectations Across Both Lines

A **conceptually simplified** dependency tree (not literal verbatim output) looks like:

~~~text
Spring Modulith 1.4.x
  spring-modulith-starter-insight
    spring-modulith-actuator
    spring-modulith-observability
    spring-boot-starter-actuator

Spring Modulith 2.2.0
  spring-modulith-starter-insight
    spring-modulith-actuator
    spring-modulith-observability-api
    spring-modulith-observability-core
    spring-boot-starter-actuator
~~~

The outline above illustrates components only; version numbers, transitive branches, and how Maven/Gradle render the tree may vary. When reading actual output, verify these items:

| Question | Evidence |
|---|---|
| Which starter is in use? | Group, artifact, resolved version of `spring-modulith-starter-insight` |
| Was the BOM applied? | Effective POM or Gradle dependency constraints |
| Is Actuator present? | `spring-modulith-actuator` and `spring-boot-starter-actuator` at runtime |
| Does observability use old or new artifacts? | `spring-modulith-observability` vs. `-observability-api`/`-core` |
| Are 1.4.x and 2.x mixed? | Actual resolved versions across all `org.springframework.modulith` artifacts |
| Does code using customization APIs compile? | API present on `compileClasspath`, imports compile |
| Are tracer/exporter present? | Micrometer tracing bridge, backend exporter, and configuration |
| What forced a version? | "Selection reason" in Gradle `dependencyInsight`, Maven effective POM/tree |

**A red flag to investigate:** the starter is 2.2.0, yet `spring-modulith-observability:1.4.x` is still present. Even if the classpath does not fail immediately, this layout is not aligned with the target BOM; locate whatever dependency is still pulling the old artifact before deploying.

## 6. Verifying Runtime Functionality After Updating Artifacts

The dependency tree is necessary but insufficient. The Insight starter directly governs **what the application exposes and observes at runtime**, so minimal functional verification is required.

### 6.1. Verifying Modulith Actuator

Once support is present and HTTP exposure is properly permitted, you can test:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,modulith
~~~

In an authorized test environment:

~~~bash
curl -i http://localhost:8080/actuator
curl -i http://localhost:8080/actuator/modulith
~~~

The `/actuator/modulith` endpoint reflects the application module model detected at runtime, including display name, base package, and dependencies. Condensed example:

~~~json
{
  "orders": {
    "displayName": "Orders",
    "basePackage": "com.example.shop.orders",
    "dependencies": []
  },
  "billing": {
    "displayName": "Billing",
    "basePackage": "com.example.shop.billing",
    "dependencies": [
      { "target": "orders", "types": ["EVENT_LISTENER"] }
    ]
  }
}
~~~

This is **illustrative JSON**, not output captured from a live application. If a module is missing or dependencies diverge from your baseline, check application module detection, package structure, and customizations in runtime source code.

If the endpoint returns **404**, check Actuator registration, dependencies/auto-configuration, exposure settings, and management base path. If it returns **401/403**, Spring Security may be blocking access; this alone does not indicate a missing starter. In production, do not expose architectural metadata endpoints merely for quick checks without proper security controls.

### 6.2. Verifying Event Metrics

Spring Modulith observability provides metrics for application event publications, such as:

- **module.events.published**: total count of published events.
- **module.events.published.<moduleIdentifier>.<simpleEventTypeName>**: per-event-type/module metric depending on registry naming.
  
Trigger a business action (such as completing an order) to emit an event and inspect:

~~~bash
curl -i http://localhost:8080/actuator/metrics/module.events.published
~~~

If the metric has not appeared, confirm the event was actually published, Micrometer/Actuator are present, the registry is configured, and the metric name matches your version. These metrics report **events published inside the application**; they do not by themselves prove an externalized event reached Kafka or finished processing in a consumer.

When customizing event metrics via the newer version's API, verify the imports and method signatures of `ModulithEventMetricsCustomizer` for that API version. Low-cardinality tags like module/type suit metrics; avoid `orderId`, `eventId`, or `traceId` as metric tags due to extreme time-series cardinality.

### 6.3. Verifying Module Traces/Spans

With observability infrastructure active, Spring Modulith can record **module entry spans** when entering an application module's public API component. A span can carry attributes such as:

| Attribute | Meaning |
|---|---|
| `module.identifier` | Technical identifier of the module |
| `module.name` | Module name |
| `module.method` | Observed method |
| `module.invocation-type` | Invocation type, such as bean call or event listener |

Send a request flowing from `orders` into `billing`'s API. In your tracing backend, compare before and after the upgrade:

1. Is there a module span/observation matching the instrumented flow?
2. Do module attributes retain accurate values?
3. Do parent/child relationships or span links reflect the instrumented call flow?
4. Are spans actually exported to the backend, or only created in-process because an exporter is unconfigured?

The Insight starter supplies module instrumentation; **it does not configure a tracing backend automatically**. In Spring Boot, you need a tracing bridge (OpenTelemetry or Brave), an appropriate exporter, sampling, and a telemetry export path. If traces are missing, distinguish dependency issues from sampling, exporter, network, and propagation issues.

### 6.4. Context Propagation Across Asynchronous Events

If `orders` publishes `OrderCompleted` and `billing` handles it via `@ApplicationModuleListener`, execution may switch to a different thread and transaction. In that case, thread-local observation context does not automatically cross into a new executor.

After upgrading artifacts, separately verify executor/context propagation and tracing instrumentation; seeing the starter in the dependency tree **does not guarantee** trace context survives across threads, brokers, or a retry after restart. When events go to Kafka/AMQP, consumers need appropriate instrumentation to inject/extract trace headers. Use `eventId`/`correlationId` for business correlation across redeliveries; do not substitute `traceId` for them.

## 7. Tests and Migration Evidence

A dependency change typically impacts three levels: **resolution**, **bootstrap**, and **live observation**. Design at least three test groups accordingly.

### 7.1. Testing the Graph and Module Boundaries

Keep an architecture verification test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleStructureTest {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This example must be adapted to your project's package and main application class. This test verifies module structure; **it does not prove the Insight starter is emitting metrics or spans**.

### 7.2. Testing Actuator

In an integration test with Actuator on the runtime classpath, boot the application on a random port, enable the `modulith` endpoint in the test profile, and send an HTTP request to the endpoint. Check:

- Valid HTTP response.
- JSON contains the expected modules and known dependencies.
- Test security policy reflects test configuration without leaking endpoints in production.

If tests run with a classpath missing `runtimeOnly` dependencies or excluding auto-configurations, interpret test results accordingly. In Gradle, the test runtime classpath normally includes `main` runtime dependencies, though custom build configurations should still be verified.

### 7.3. Testing Metrics and Traces

Run a deterministic workload consisting of requests or events emitted from `orders` to `billing`, then collect:

- `/actuator/metrics/module.events.published` or equivalent data from `MeterRegistry`.
- A module entry span carrying appropriate module attributes.
- Logs and trace backend entries showing the execution flow.
- If asynchronous, confirm valid context propagation or span links.
- If externalization is used, verify publication/broker behavior separately from the module event metric.

**Avoid rigid assertions counting the exact number of internal spans** if instrumentation internals change between two versions; tests should verify business conditions and core observability without coupling to unguaranteed trace shapes.

### 7.4. Acceptance Matrix

| ID | Check | Acceptance criterion |
|---|---|---|
| A1 | Starter resolved | Correct group/artifact and BOM-aligned version |
| A2 | Target branch observability artifacts | `-api` and `-core` present for 2.x; no unintended 1.4.x dependencies |
| A3 | Compile classpath for custom API | Code importing API has appropriate compile dependency and compiles |
| A4 | Runtime classpath | Actuator, observability core, Boot Actuator present; no version conflicts |
| A5 | Boot compatibility | Spring Boot/Framework version matches Modulith line |
| A6 | `/actuator/modulith` endpoint | Returns valid module structure in authorized test environment |
| A7 | Application event metric | Metric increments when test event is published |
| A8 | Tracing instrumentation | Module span with accurate attributes appears when tracer/exporter are active |
| A9 | Context propagation | No unexpected context loss across executors/brokers |
| A10 | Rollback | Can revert to previous BOM/artifacts with saved deployment config |

If a row has not been verified, mark its status **untested** with a reason. Avoid declaring an entire migration successful merely because the dependency tree shows the right starter name.

## 8. Troubleshooting Common Errors

| Symptom | Possible cause | How to investigate |
|---|---|---|
| Gradle/Maven cannot find `spring-modulith-observability` in 2.x | Using artifact name from 1.4 branch | Switch to `-observability-core` or starter; verify target version POM |
| Build missing customization classes | Starter is `runtimeOnly`, API not on compile classpath | Add `spring-modulith-observability-api` at compile scope if code uses it |
| Class/method missing after update | API changed or imported from legacy JAR | Check API docs and update code; do not pin old version |
| `/actuator/modulith` returns 404 | Module Actuator not registered, not exposed, or base path changed | Check dependencies, auto-config, exposure, and path |
| `/actuator/modulith` returns 401/403 | Security or network restrictions | Check access permissions in test environment |
| Endpoint exists but no spans appear | Missing observability core, tracer, exporter, or traffic bypasses instrumented module API | Check runtime tree, instrumentation, and backend |
| Metric `module.events.published` missing | No events emitted, incomplete metrics integration, or meter not created yet | Publish a test event and inspect `MeterRegistry`/Actuator |
| Trace splits after `@ApplicationModuleListener` | Missing context propagation across executor | Inspect actual executor and tracing context |
| Dependency tree has both 1.4.x and 2.x | Conflicting BOM or direct dependency | Use `dependencyInsight`/effective POM to locate the version-forcing source |
| Module graph tests pass but runtime instrumentation fails | Static tests do not exercise Actuator/Micrometer | Add runtime integration tests and trace verification |

### 8.1. Why Blind Exclusions Are Discouraged

When seeing two artifacts with different versions, many developers add:

~~~groovy
configurations.all {
    exclude group: 'org.springframework.modulith',
            module: 'spring-modulith-observability'
}
~~~

This is an example of **what to avoid as a first resort**. An exclusion does not prove the starter pulled all replacement artifacts and can mask the root cause: an un-updated direct dependency, a wrong BOM, or another starter pulling in the old library. Find the source first, fix the corresponding dependency declaration/constraint, and re-run both the dependency tree and integration tests.

## 9. An Auditable Version Upgrade Process

Follow this process when changing Insight starter artifacts in a live system:

1. **Record baseline:** save Spring Boot/Modulith versions, Maven/Gradle dependency trees (compile/runtime), `/actuator/modulith` output, metric names, sample traces, and module boundary test results.
2. **Review release notes and BOM:** select the target version from the compatibility matrix. When moving from 1.4 to 2.x, note the split of `spring-modulith-observability` into `-api` and `-core`.
3. **Update dependency declarations:** update the BOM, keep `spring-modulith-starter-insight`, remove obsolete legacy artifact declarations, and add compile-scope API only if code actually imports it.
4. **Verify resolution:** save the new dependency tree, ensuring all Spring Modulith artifacts belong to the same line and framework dependencies are not unexpectedly overridden.
5. **Run tests:** unit/architecture tests, Actuator endpoint, event metrics, module spans, and event flows with context propagation.
6. **Compare in staging:** verify tracing exporter, management endpoint exposure, Spring Security, and metric volume/cost. Inspect real differences against the baseline.
7. **Manage rollback:** retain the previous BOM/config branch and deployment artifacts; define rollback triggers if endpoints/tracing/metrics are not preserved.

A change passes only when both **dependency resolution** and **runtime observability behavior** satisfy agreed criteria. POM comparisons prove artifact structure, while Actuator/metrics/traces prove functional behavior.

## 10. Hands-On Exercise

You inherit a Spring Boot application on Spring Modulith 1.4.x with these dependencies:

~~~groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
    runtimeOnly 'org.springframework.modulith:spring-modulith-observability'
}
~~~

The task is to evaluate upgrading to Spring Modulith 2.2.0 and verify module observability. Perform these steps in order:

1. Capture the **old dependency tree**, identifying which artifacts were pulled transitively by the starter and which were redundantly declared directly.
2. Import the 2.2.0 BOM on an experimental branch matching the target Spring Boot version.
3. Remove the 1.4 `spring-modulith-observability` declaration; keep `spring-modulith-starter-insight`; if code uses customization APIs, add `spring-modulith-observability-api` at compile scope.
4. Use Maven/Gradle to confirm runtime contains `spring-modulith-observability-core`, `spring-modulith-observability-api`, `spring-modulith-actuator`, and Boot Actuator per the target POM.
5. Start the test application; compare `/actuator/modulith`, `module.events.published`, and module spans against the baseline.
6. Emit an event through an asynchronous listener. Identify where trace context could be lost and how to verify propagation independently of starter layout.
7. Complete acceptance matrix A1–A10, capture redacted logs/screenshots, and decide whether to proceed or roll back based on evidence.

**Deliverables:** before/after table by artifact and scope, resolved versions, a module graph, an Actuator snapshot, and a sample trace with module attributes. Clearly separate three conclusions: *artifact is on the classpath*, *feature is initialized*, and *feature emits accurate observability data*.

## Official References

- [Spring Modulith 1.4 — Appendix: Spring Modulith modules](https://docs.spring.io/spring-modulith/reference/1.4/appendix.html): starter and observability artifact list for the 1.4 line.
- [Spring Modulith 2.2 — Appendix: Spring Modulith modules](https://docs.spring.io/spring-modulith/reference/2.2/appendix.html): `spring-modulith-starter-insight` and `observability-api`/`observability-core` breakdown.
- [Spring Modulith 2.2 — Production-ready Features](https://docs.spring.io/spring-modulith/reference/2.2/production-ready.html): using the starter, module Actuator, spans, and event metrics.
- [Spring Modulith — Main reference](https://docs.spring.io/spring-modulith/reference/): Spring Modulith BOM and release lines.
- [Spring — Release 2.2 GA (2026-11-19)](https://spring.io/blog/2026/11/19/spring-modulith-2-2-ga-2-1-3-and-2-0-10-released/): GA release context and Spring Boot/Framework baseline.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): endpoint exposure and security.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): integrating metrics, tracing bridges, exporters, and context propagation.
