# Reading the Spring Boot and Spring Modulith Compatibility Matrix

> **Chapter:** Versions  
> **Learning scope:** `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` — using Spring Modulith to describe application module boundaries, generate module graphs/Application Module Canvas, and observe interactions between modules in a Spring Boot application via Actuator, event metrics, tracing, and context propagation.  
> **Objective:** Correctly interpret each column of the compatibility matrix, select a matching version pair and BOM, and **empirically verify** architecture documentation and observability features after upgrading.

A project may compile successfully yet fail to generate module documentation, lack the `/actuator/modulith` endpoint, or lose trace context when processing asynchronous events. The root cause is often not a single API, but the resolved combination of Spring Boot, Spring Modulith, Spring Framework, Micrometer, ArchUnit, and supporting dependencies. Reading the compatibility matrix helps avoid combining framework generations without a verified baseline.

**Reference date for this lesson:** 2026-11-27. At this time, Spring Modulith **2.2.0** was released as GA on **2026-11-19**, targeting Spring Boot **4.2**. Specific version numbers are used to teach how to read the matrix; when applying to a real project, consult the version-locked reference documentation and the latest changelog before upgrading.

## 1. What Is the Compatibility Matrix and What Decisions Does It Inform?

The compatibility matrix is not merely a lookup table saying "Boot X always uses Modulith Y." It indicates the **level of verification published by the maintainers** and serves as a starting point for selecting a dependency combination.

| Common concept | Correct interpretation | What cannot be inferred |
|---|---|---|
| **Spring Modulith version** | The release line/version of the Modulith library, e.g. `1.4` or `2.2` | Does not uniquely determine the version of every JAR in the application |
| **Spring Boot version — compiled against** | The Boot line used when building Modulith at the time that documentation/branch was released | Does not mean only that exact version can run |
| **Spring Boot version — examples tested against** | The Boot lines on which example/test suites were executed within the published scope | Not a guarantee that every real-world application is compatible |
| **jMolecules compiled/tested** | The jMolecules version set used in Modulith's build/tests | Does not mean any arbitrarily chosen jMolecules version will fit |
| **GA / stable** | An official release of a release line | Does not automatically share the same support lifecycle as Boot |
| **M/RC/SNAPSHOT** | Milestone, release candidate, or development build | Should not be treated as GA simply because it is published to a repository |
| **BOM** | Bill of Materials managing aligned versions for a group of artifacts | Does not mean the BOM verifies integration across your entire application |

It is also important to distinguish **technical compatibility**, **tested combinations**, **support under product policy**, and **continued security patches**. These four concepts are related but not identical. A combination may pass specific tests in the matrix even after a Boot line has reached end of community support.

### Reading in the Right Order

```mermaid
flowchart TD
    A[Lock current Spring Boot line] --> B[Read compatibility matrix for matching Modulith line]
    B --> C{Matching stable release exists?}
    C -- No --> D[Adjust upgrade path / check release notes]
    C -- Yes --> E[Select release line and patch]
    E --> F[Import Spring Modulith BOM]
    F --> G[Inspect dependency tree]
    G --> H[Verify module graph and documentation]
    H --> I[Verify Actuator, metrics, and tracing]
    I --> J[Accept verified combination]
```

For example, suppose an application is on Boot **3.5** and only needs stable module documentation, metrics, and tracing. Start with the **Modulith 1.4** line (built against Boot 3.5), rather than picking the "latest Modulith" 2.2 and forcing it onto Boot 3.5. If you want Modulith 2.2, first plan a platform upgrade to Boot 4.2 and assess the impact of the major upgrade.

## 2. Reading the Official Matrix for Modulith 1.x Lines

The Spring Modulith appendix publishes two distinct Boot columns: **compiled against** and **examples tested against**. The table below restates the stable 1.1–1.4 lines from the appendix, keeping only the columns needed for this lesson.

| Spring Modulith | Spring Boot compiled against | Spring Boot in examples tested list | Assessment when choosing a new version |
|---|---|---|---|
| **1.1** | **3.2** | 3.1, 3.2, 3.3, 3.4 | Older line; prefer upgrading if building a new project |
| **1.2** | **3.3** | 3.1, 3.2, 3.3, 3.4 | Useful for reading historical system context on Boot 3.3 |
| **1.3** | **3.4** | 3.1, 3.2, 3.3, 3.4, 3.5 | Older line; being tested on Boot 3.5 does not make 1.3 the default choice for Boot 3.5 |
| **1.4** | **3.5** | 3.1, 3.2, 3.3, 3.4, 3.5 | Reasonable target line when remaining on the Boot 3.5 generation |

**How to read two examples:**

- **1.4** line: Modulith is compiled against Boot 3.5, while the documentation lists examples tested on Boot 3.1–3.5. Boot 3.2 users may consider 1.4 if project conditions permit, but must run their own tests and verify Java/dependencies. The "tested" list is not a license to skip verification.
- **1.3** line: compiled against Boot 3.4 yet includes Boot 3.5 in the tested set. This indicates an extended level of verification; it does **not** mean every observability update from 1.4 exists in 1.3.

Source: [Appendix A — Spring Modulith 1.4, Spring Boot Compatibility](https://docs.spring.io/spring-modulith/reference/1.4/appendix.html). The documentation also lists jMolecules: 1.1–1.3 compile against the **2023.1** line, while 1.4 compiles against **2023.2**. When a project uses jMolecules annotations to model modules, aggregates, or value objects, check this library line as an additional compatibility axis.

**Important note on dynamic documentation:** Some versions of the `/reference/appendix.html` page still display a `2.0 (snapshot)` row alongside the 1.x matrix. Once release announcements have published 2.2 GA, do not read that old snapshot row as the current status of 2.0/2.2. Cross-reference the **release line** documentation page and GA announcements instead of assuming the aggregate appendix has been updated uniformly across all lines.

## 3. Mapping Modulith 2.x Lines to Spring Boot 4.x

Official release announcements show the platform progression:

- **Spring Modulith 2.0 GA** released on **2025-11-21**, moving the baseline to **Spring Boot 4.0** and **Spring Framework 7**.
- **Spring Modulith 2.1 GA** released on **2026-06-11**; the 2.1 branch aligned with **Boot 4.1** starting from its early milestones.
- **Spring Modulith 2.2 GA** released on **2026-11-19**, announced as built against **Boot 4.2**, **Spring Framework 7.1**, and **Micrometer Tracing 1.8**.

| If the application tracks Boot line | Modulith line to evaluate first | Reference basis | Inference to avoid |
|---|---|---|---|
| **3.5.x** | **1.4.x** | Matrix 1.x: compiled against Boot 3.5 | Do not pair Modulith 2.x with Boot 3.5 |
| **4.0.x** | **2.0.x** | 2.0 GA announcement: Boot 4 baseline | Do not assume 2.2 is guaranteed fully compatible with 4.0 |
| **4.1.x** | **2.1.x** | 2.1 release train tracks Boot 4.1 | Do not assume every 2.0/2.2 release was tested against every 4.1 patch |
| **4.2.x** | **2.2.x** | 2.2 GA announced as built with Boot 4.2 | Do not treat "latest" as sufficient reason to upgrade production |

The table above is a **guide for choosing a release train by platform**, not a substitute for the full verification matrix published by the project. Specifically, **2.2.0** is the stable release at the time of writing; `2.3-SNAPSHOT` on the documentation site is the active development branch.

Confirming announcements:

1. [Spring Modulith 2.0 GA](https://spring.io/blog/2025/11/21/spring-modulith-2-0-ga-1-4-5-and-1-3-11-released/) — Boot 4 / Framework 7 baseline.
2. [Spring Modulith 2.1 M1](https://spring.io/blog/2026/01/23/spring-modulith-2-1-m-1-2-0-2-and-1-4-7-released/) and [2.1 GA](https://spring.io/blog/2026/06/11/spring-modulith-2-1-ga-2-0-7-and-1-4-12-released/) — Boot 4.1 branch progression.
3. [Spring Modulith 2.2 GA](https://spring.io/blog/2026/11/19/spring-modulith-2-2-ga-2-1-3-and-2-0-10-released/) — built against Boot 4.2 and Framework 7.1.

This also answers the question "Modulith 1.4 is a lower version number than Modulith 2.0, so why not use 2.0 with Boot 3.5?": the **major** version indicates a shift in the **underlying framework generation**. On a major upgrade, you must check APIs, starter modularization, serialization libraries, the event registry, and tracing infrastructure; select according to platform constraints first, then compare features.

## 4. Choosing GA, Patch, Milestone, and Snapshot Releases

Spring Modulith may maintain multiple stable branches concurrently for bug fixes. On **2026-11-19**, the project released **2.2 GA**, **2.1.3**, and **2.0.10**; during the same period, the **1.4** branch continued receiving patches. This is normal: "latest release of each line" and "latest release of the entire product" are two different concepts.

| Version notation | Example | When to use |
|---|---|---|
| `2.2.0` | GA release | Project adopts the 2.2/Boot 4.2 line and has verified the ecosystem |
| `2.1.3` | Stable patch of 2.1 | Application is on the Boot 4.1 line and needs bug fixes in the same release train |
| `2.0.10` | Stable patch of 2.0 | Application is on Boot 4.0 and plans a step-by-step upgrade |
| `2.2.0-M1` | Milestone | Feature evaluation and integration trials; do not treat as GA |
| `2.2.0-RC1` | Release candidate | Pre-GA testing with the possibility of further changes |
| `2.3.0-SNAPSHOT` | Development snapshot | Dedicated research/experimental CI, requires snapshot repository |

**Do not compare versions solely by the largest number.** When an organization prioritizes stability, favor the latest patch **of the appropriate release train**, while monitoring the support status of Boot and other components. An older line may still build and pass tests while no longer receiving expected security updates.

## 5. Using Two BOMs for Two Distinct Responsibilities

The **Spring Boot** BOM manages foundational dependencies (Spring Framework, Micrometer, Jackson, and many other libraries). The **Spring Modulith** BOM manages consistent versions across `org.springframework.modulith` artifacts. Choose a **compatible BOM pair**, rather than forcing different versions onto individual Modulith dependencies.

### 5.1. Maven Example for Boot 4.2 + Modulith 2.2

The following example focuses on version management; an application still needs HTTP/data execution starters as required.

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
    <artifactId>shop-modulith</artifactId>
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
            <groupId>org.springframework.modulith</groupId>
            <artifactId>spring-modulith-starter-core</artifactId>
        </dependency>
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
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

Key points in the example:

- `spring-boot-starter-parent` sets the Boot line; a project can replace this with the Boot BOM if not using the Spring Boot parent.
- `spring-modulith-bom` pins **2.2.0** so Modulith artifacts share the same generation and patch.
- Omit `<version>` on each `spring-modulith-starter-*` because the BOM supplies it.
- `spring-modulith-starter-insight` provides the Modulith Actuator/observability infrastructure; exporting traces to a specific backend still requires adding the appropriate bridge/exporter.
- `spring-modulith-starter-test` supports `@ApplicationModuleTest` and `Documenter`; `spring-boot-starter-test` provides the Spring Boot/JUnit testing stack. Test/runtime scopes are explicitly declared.

**If still on Boot 3.5:** use the matching Boot **3.5.x** parent/BOM, change `spring-modulith.version` to a **1.4.x** patch such as **1.4.14** per the October 2026 release, and align artifacts/test starters with the 1.4 line. Do not keep Modulith 2.2 while merely downgrading the parent to Boot 3.5.

### 5.2. Gradle Example Using the Spring Dependency-Management Plugin

If the build uses the `io.spring.dependency-management` plugin:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.2.0'
    id 'io.spring.dependency-management' version '1.1.7'
}

group = 'com.example'
version = '0.1.0-SNAPSHOT'

ext['springModulithVersion'] = '2.2.0'

dependencyManagement {
    imports {
        mavenBom "org.springframework.modulith:spring-modulith-bom:${springModulithVersion}"
    }
}

dependencies {
    implementation 'org.springframework.modulith:spring-modulith-starter-core'
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

The snippet above uses the **Groovy DSL**. If using Gradle Kotlin DSL, a version catalog, or Gradle native `platform(...)`, the syntax differs. With Gradle native BOM support, you can use `implementation(platform("org.springframework.modulith:spring-modulith-bom:2.2.0"))` and add the appropriate platform to test configurations; pick one clear dependency management mechanism and avoid multiple BOMs or opaque constraint overrides.

**Main takeaway from both examples:** Boot and Modulith have separate lifecycles but are governed by **a locked version pair**, keeping Modulith artifacts synchronized via the BOM.

## 6. Difference Between "The Build Runs" and "Module Documentation Remains Accurate"

Within the scope of `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY`, the version matrix directly affects architecture documentation quality. An application serving HTTP APIs does not imply that the application module model matches what existed before the upgrade.

### 6.1. Verifying Module Boundaries

Example check using Modulith in a test class:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void architectureStillMatchesModuleRules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is the project's `@SpringBootApplication` class. This test verifies dependency relationships and module rules in the current model. When upgrading versions, run this test **before and after** to distinguish whether a change comes from application structure or from detection algorithms/analysis tools.

### 6.2. Generating Module Graphs and the Application Module Canvas

Example using Spring Modulith `Documenter`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ArchitectureDocumentationTests {

    @Test
    void generateModuleDocumentation() {
        var modules = ApplicationModules.of(ShopApplication.class);
        new Documenter(modules).writeDocumentation();
    }
}
```

`Documenter` can generate module-level diagrams, C4/UML component diagrams, and the **Application Module Canvas** showing each module's key components: Spring beans, published/listened domain events, configuration, and integration points. Documentation is written to the build output directory (typically `target/spring-modulith-docs` in Maven). The method runs **when this test executes**; it does not run automatically just by adding the dependency.

Example of a cross-version difference scenario:

1. Before upgrading, the `orders` module depends only on `inventory`; the graph matches expectations.
2. After upgrading, the output shows an additional `shared` module or a previously unseen dependency.
3. This could be caused by new code, detection strategy/`@ApplicationModule` configuration, or detection behavior in the newer Modulith version. Compare the model and release notes rather than immediately assuming a framework "bug."
4. If the change is intentional, update the architecture baseline; if unintended, use `verify()` and inspect package boundaries to investigate.

A diagram change can affect documentation readers even while the application still functions; therefore, generated files are **artifacts that must be diffed** during an upgrade workflow.

## 7. Compatibility of Actuator, Event Metrics, and Tracing

Spring Modulith Insight provides the observability layer per application module. A compatible Boot/Actuator/Micrometer foundation is a necessary condition; the actual exporter and configuration are additional conditions.

| Component | Related dependency/component | How to verify after selecting the version pair |
|---|---|---|
| Runtime module graph | `spring-modulith-starter-insight` or Modulith Actuator + Boot Actuator | `GET /actuator/modulith` returns the expected module structure |
| Module entry observation/span | Modulith observability, Micrometer Observation/Tracing | Span appears at the module boundary carrying the correct `module.identifier` |
| Event metrics | Modulith observability + meter registry | Base metric `module.events.published` increments after publishing an event |
| Prometheus endpoint | Micrometer Prometheus registry | `/actuator/prometheus` exports series after traffic occurs |
| Distributed tracing backend | Micrometer Tracing bridge, exporter/collector | Traces/spans appear in backend; verify parent-child links across async boundaries |
| Context propagation | Spring Framework/Boot, Micrometer Context Propagation along the actual execution path | Listener spans running on another thread remain linked according to tracing policy |

A sample configuration for testing:

```yaml
spring:
  application:
    name: shop-app

management:
  endpoints:
    web:
      exposure:
        include: health,info,modulith,metrics,prometheus
  tracing:
    sampling:
      probability: 1.0
```

`1.0` is **sampling for test environments**, not a default production recommendation. `include: prometheus` is insufficient without `micrometer-registry-prometheus`; tracing likewise will not function without a bridge/exporter or collection infrastructure. Actuator endpoints must be protected with appropriate access controls.

Illustrative commands (run in an authorized environment):

```bash
curl -s http://localhost:8080/actuator
curl -s http://localhost:8080/actuator/modulith
curl -s http://localhost:8080/actuator/metrics/module.events.published
curl -s http://localhost:8080/actuator/prometheus
```

If `module.events.published` has not been created yet, **publish a valid domain event** through the application and try again. The metrics endpoint may not list a meter until the measured event occurs. For the Prometheus exporter, actual series/label names may be normalized relative to the base meter name; do not mechanically derive PromQL names simply by replacing dots.

### What Else to Watch When Upgrading from 2.1 to 2.2?

The **2.2 GA** announcement highlights a major change to **event publication completion**: marking completion is now performed within the listener's transaction by default. Alongside this are distinct statuses for failed/abandoned publications, dependency management expansions, and a Micrometer Tracing upgrade. These can alter the behavior of the **event publication registry, retries, transactions, and event observability metrics**, even when the application's event-publishing API remains unchanged.

Therefore, when upgrading from **2.1/Boot 4.1** to **2.2/Boot 4.2**, re-run tests for event listeners, transaction rollbacks, retries, incomplete events, and cross-thread tracing. Do not rely solely on `ApplicationModules.verify()`: that test checks architectural boundaries, not the correctness of delivery semantics.

## 8. Analyzing the Dependency Tree Before Diagnosing Errors

Use the dependency tree to inspect the versions actually resolved, especially in mono-repos with multiple starters managed by different teams.

### Maven

```bash
mvn dependency:tree -Dincludes=org.springframework.modulith
mvn dependency:tree -Dincludes=org.springframework.boot
mvn dependency:tree -Dincludes=io.micrometer
mvn help:effective-pom
```

The goal is to detect multiple unwanted versions within the `org.springframework.modulith` group, an overridden BOM, or Boot/Micrometer drifting away from the locked baseline. Seeing `2.2.0` on one artifact in `pom.xml` does not guarantee every other artifact on the classpath shares the same version when dependency resolution introduces overrides.

### Gradle

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-modulith-core --configuration runtimeClasspath
./gradlew dependencyInsight --dependency micrometer-tracing --configuration runtimeClasspath
./gradlew dependencies --configuration testRuntimeClasspath
```

These are **sample commands to run in a project**, not commands executed for this lesson. On Windows, use `gradlew.bat` if your shell does not support `./gradlew`.

### Common Errors and How to Interpret Evidence

| Symptom | Signal to verify | Action |
|---|---|---|
| `NoSuchMethodError` / `ClassNotFoundException` at startup | Multiple Spring Framework/Boot/Modulith generations on classpath | Check BOM, dependency tree, and version overrides |
| `@ApplicationModuleTest` fails after major upgrade | Test starter or Spring Boot test infrastructure on different lines | Check `spring-modulith-starter-test`, Boot starter test, and changed imports |
| `Documenter` fails to compile | Docs artifact missing from test classpath, API or import change | Check test starter and exact Javadoc for the line in use |
| App starts but `/actuator/modulith` is missing | Insight/Actuator missing or endpoint not exposed | Check starter and `management.endpoints.web.exposure.include` |
| Metric `module.events.published` does not increase | No events emitted, missing meter registry, or missing instrumentation | Trigger a test event, inspect `/actuator/metrics` and registries |
| Spans appear in dev, missing in production | Different sampling/exporter/context propagation | Check sampling, bridge/exporter, trace backend, and listener execution path |
| Metric/span names change after upgrade | Convention or event/module ID format changed | Compare telemetry schemas before/after; evaluate if intentional |
| Graph shows unexpected new module | Package boundary, annotation, or detection strategy changed | Compare `@ApplicationModule`, generated model, and release notes |

`ClassNotFoundException` errors can result from incompatible dependencies, though the framework is not always the cause: Spring AOT/native-image reflection configuration, container runtime, or mispackaged artifacts should also be checked.

## 9. Examples of Choosing a Version Pair Across Three Scenarios

### Scenario A: Boot 3.5, Maintaining a Stable System

The `shop-app` application runs Boot 3.5 with `orders` and `payments`, and needs module graph generation and tracing through `@ApplicationModuleListener`. The team wants the "latest Modulith" to add features.

Starting choice: **Modulith 1.4.x**. This pair is explicitly listed in the 1.x matrix as compiled against Boot 3.5. If features exclusive to Modulith 2.x are required, the task becomes a **Boot/Framework platform upgrade**, involving Java, dependency, test, and observability transitions. It cannot be solved by changing a single version property.

Artifacts to record: the Boot–Modulith pair in use, architecture verification results, before/after diagrams, metrics/span readings, and event listener test results.

### Scenario B: Boot 4.1, Wanting the Latest Patch in the Same Line

The application uses Boot 4.1 and Modulith 2.1.0. On 2026-11-19, the project released Modulith 2.1.3 alongside 2.2.0. If the goal is solely to pick up bug fixes within the same line, **evaluate 2.1.3** first. Moving to 2.2 means the project is performing a **release train upgrade** to Boot 4.2.

Question to answer: "Do I want lower risk and the 2.1 patch, or do I need 2.2 capabilities enough to accept a platform upgrade?" The answer leads to two distinct plans.

### Scenario C: Boot 4.2, Deploying New Modulith Documentation + Observability

For a new system targeting Boot 4.2, **Modulith 2.2.0** is the starting point based on the 2.2 GA release notes. Lock the BOM and starters as in section 5, then thoroughly verify:

1. `ApplicationModules.verify()` to validate module boundaries.
2. `Documenter.writeDocumentation()` to generate graphs/canvas and diff them.
3. `GET /actuator/modulith` to verify identifiers and the runtime dependency graph.
4. The `module.events.published` meter after emitting a domain event.
5. Tracing when an API invokes a module directly and when an event listener executes asynchronously.
6. Failure/retry/transaction completion scenarios aligned with 2.2.

Only when all checks pass should this version pair be considered **verified in the application**, because the published matrix does not specifically test your organization's event broker, database, and exporter stack.

## 10. Scope Considerations When Reading "Compatibility"

There are four compatibility layers that a Boot–Modulith table alone cannot fully capture:

**Layer A — JDK and Spring Framework.** Boot 3 is built on Spring Framework 6; Boot 4 moves to Spring Framework 7. Before upgrading, check the minimum Java version, source/target compatibility, and build tools for the exact Boot line in use. Do not pull Spring Framework 7 down into a Boot 3 application just because a dependency reports a newer version.

**Layer B — Architecture Libraries.** Spring Modulith relies on libraries for module analysis (such as ArchUnit) and integrates with jMolecules. Version changes can affect module detection or verification rules; review changelogs and retain baseline diagrams.

**Layer C — Event Infrastructure.** The publication registry has multiple implementations (JDBC, JPA, MongoDB, Neo4j, etc.) and may involve schemas, transactions, or serializers. On a major upgrade, read migration/schema notes and test failed events, republishing, retries, and idempotency.

**Layer D — Observability Stack.** The Insight starter is only one piece. The meter registry, Micrometer Tracing, OpenTelemetry/Brave bridge, exporter, collector, dashboard, async environment, and sampling configuration determine whether spans/metrics appear in the backend. Compatible Boot/Modulith lines **do not guarantee** that a custom exporter works out of the box.

For example, Modulith 2.2 announced an upgrade to **Micrometer Tracing 1.8**. If the application attempts to keep a bridge or exporter from an older generation, trace failures can originate in this layer even though `ApplicationModules.verify()` still passes.

## 11. Practical Compatibility Verification Checklist

In labs or CI pipelines, a combination should only be marked as evaluated when minimum evidence is captured.

| Verification gate | What to check | Evidence to retain |
|---|---|---|
| **Version selection** | Boot–Modulith pair matches release train, both are GA and within policy | Link to matrix/release notes, exact version pair |
| **Dependency management** | Uniform patch across Modulith artifacts; no overrides breaking Boot BOM | Maven dependency tree / Gradle dependencyInsight |
| **Architecture** | Module relationships valid, no illegal internal dependencies introduced | `ApplicationModules.verify()` passing |
| **Documentation** | Graph and Application Module Canvas generated; changes explained | Before/after documentation artifact diff |
| **Runtime module view** | Actuator Modulith returns accurate module IDs/dependencies | `/actuator/modulith` response from test environment |
| **Event metrics** | Counter has expected name/tags and reflects test events | `/actuator/metrics` and registry/exporter output |
| **Tracing** | Spans at module boundaries; related spans properly linked | Sample trace showing designed parent-child or links |
| **Event semantics** | Retries, failed/uncompleted publications, and transaction rollbacks behave properly | Integration tests with DB/test broker |
| **Security/operations** | Actuator is secured; sample rate and exporter config are appropriate | Deployment configuration and smoke test results |

Testing should run in at least two environments: a production-like test profile and an integration environment with a real or realistic exporter/database. Keep the same **metric/span/module identifier names** across environments and represent environment differences via tags/resource attributes, avoiding separate observability schemas for dev and prod.

### A Matrix Reading Exercise

A team maintains three projects:

| Project | Spring Boot | Requirement | Modulith line to evaluate first |
|---|---|---|---|
| `billing-legacy` | 3.5.x | Keep running stably, add module graph | **1.4.x** |
| `shop-events` | 4.1.x | Patch upgrade for bug fixes, preserve integrations | **2.1.x**, e.g. 2.1.3 |
| `partner-platform` | 4.2.x | New project needing event observability | **2.2.x**, starting from 2.2.0 |

**Discussion question:** If `shop-events` needs 2.2's default per-transaction event completion behavior, is changing only `spring-modulith.version` sufficient? **No.** That is a behavioral change coupled with a release train upgrade; you must evaluate Boot 4.2, transactions, event publication registry schema, integration tests, and telemetry. If the goal is simply a minor bug fix, evaluate a 2.1.x patch first.

**Learning criteria met when:** the learner can explain the difference between `compiled against`, `examples tested against`, and `GA/support lifecycle`; select a justified version pair; manage dependencies with BOMs; and verify the module graph, Actuator, metrics, traces, and event semantics in their own application.

## 12. Reference Sources and Update Rules

1. [Spring Modulith — Spring Boot Compatibility, Appendix](https://docs.spring.io/spring-modulith/reference/1.4/appendix.html): source for the detailed **1.1–1.4** table.
2. [Spring Modulith Reference — Overview and BOM](https://docs.spring.io/spring-modulith/reference/): stable documentation and `spring-modulith-bom` import instructions.
3. [Spring Modulith 2.0 GA — 2025-11-21](https://spring.io/blog/2025/11/21/spring-modulith-2-0-ga-1-4-5-and-1-3-11-released/): Boot 4 and Framework 7 baseline.
4. [Spring Modulith 2.1 M1 — 2026-01-23](https://spring.io/blog/2026/01/23/spring-modulith-2-1-m-1-2-0-2-and-1-4-7-released/): aligned with Boot 4.1; see also [2.1 GA — 2026-06-11](https://spring.io/blog/2026/06/11/spring-modulith-2-1-ga-2-0-7-and-1-4-12-released/).
5. [Spring Modulith 2.2 GA — 2026-11-19](https://spring.io/blog/2026/11/19/spring-modulith-2-2-ga-2-1-3-and-2-0-10-released/): Boot 4.2, Framework 7.1, Micrometer Tracing 1.8, and event publication changes.
6. [Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html): `Documenter`, module graph, Application Module Canvas.
7. [Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Insight starter, `/actuator/modulith`, module observability, and event metrics.
8. [Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `spring-modulith-starter-test` and `@ApplicationModuleTest`.
9. [Spring Boot Reference](https://docs.spring.io/spring-boot/reference/): Boot runtime requirements, Actuator, Micrometer, tracing, and dependency management.

**Application rule:** record the reference date and **lock documentation URLs by release line** (`/1.4/`, `/2.0/`, `/2.1/`, `/2.2/`) when checking API or migration details. A dynamic `/reference/` page may redirect to a newer version, or an older table may not yet be updated. When encountering discrepancies, consult the GA announcement, the specific release changelog/tag, and verify using the dependency tree and project tests.

Choosing the right Boot–Modulith pair is the **first step**; evaluation is complete only when the module graph, architecture documentation, event metrics, tracing, and context propagation across modules continue to satisfy your application's observability contract.
