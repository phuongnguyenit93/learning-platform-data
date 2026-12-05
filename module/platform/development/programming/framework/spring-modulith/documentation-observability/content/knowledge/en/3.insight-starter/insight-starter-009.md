# Version Management with the Spring Modulith BOM

When learning **Spring Modulith** on a Spring Boot application, you often need several components at once: the application module modeling library, boundary verification tools, module graph documentation generators, and support for Actuator, event metrics, or tracing. If you pick a separate version manually for each Spring Modulith library, the project can easily end up with an inconsistent set of dependencies.

**Spring Modulith BOM** (*Bill of Materials*) solves this problem: declare **a single BOM version** so the build tool knows the corresponding versions of the Spring Modulith artifacts managed by that BOM. You still must declare the dependencies you actually want to use; the BOM only supplies version management metadata.

Within the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` module, the BOM is the foundation ensuring architecture documentation and runtime observability components align on the same release line. This lesson focuses on **how to declare, select, verify, and upgrade versions**, while distinguishing the responsibility of the Spring Modulith BOM from Spring Boot dependency management.

## 1. Why Does a Modulith Application Need a BOM?

Suppose a project uses the following libraries:

```text
Spring Boot Application
├── spring-modulith-starter-core        → application module model
├── spring-modulith-starter-test        → module testing support
├── spring-modulith-docs                → documentation/module graph generation
└── Spring Modulith observability parts   → module interaction observation
```

These are **illustrative roles**, not a mandatory dependency list. An application may use only a subset of them. Artifact names providing observability features can depend on the Spring Modulith release line in use, so consult the release documentation before adding specific dependencies.

If each artifact uses a version chosen independently by whoever edits `pom.xml` or `build.gradle`, an upgrade can accidentally leave an old library behind. In the worst case, this causes class/method linkage errors at runtime, incompatible auto-configuration, or test behavior diverging from runtime.

With a BOM, the management diagram becomes clear:

```mermaid
flowchart TD
    B[Spring Modulith BOM - chosen version]
    B -.->|manages version| C[starter-core]
    B -.->|manages version| T[starter-test]
    B -.->|manages version| D[docs]
    B -.->|manages version| O[other Modulith artifacts in BOM]
    APP[Application] -->|declares needed dependency| C
    APP -->|declares needed dependency| T
    APP -->|declares needed dependency| D
```

The dashed arrows represent **version management**, not the BOM automatically pulling libraries onto the classpath. This is especially important when configuring observability: importing the BOM alone does not enable Actuator endpoints, generate traces, create event metrics, or export data to Jaeger/Tempo.

### BOM, Starters, and Module Graphs Have Different Jobs

| Component | Primary role | What it does not do automatically |
| --- | --- | --- |
| `spring-modulith-bom` | Manages versions of artifacts included in the BOM | Does not add runtime dependencies or verify modules |
| Spring Modulith starter/library | Provides APIs, auto-configuration, or specific features depending on artifact | Does not govern all versions across the Spring Boot ecosystem |
| Spring Boot BOM/parent | Manages versions for libraries in the Boot ecosystem | Does not replace choosing a compatible Spring Modulith release line |
| Module verification/documentation | Analyzes structure, checks dependencies, and can generate module graph docs | Does not resolve dependency conflicts by itself |
| Actuator/Micrometer/Tracing | Provides observation infrastructure when configured | Does not guarantee valid module architecture from runtime numbers alone |

## 2. How Does a BOM Work?

In Maven, a BOM is an artifact with `pom` packaging, typically containing declarations inside `dependencyManagement`. In Gradle, a BOM can be imported as a **platform** or via a dependency management plugin compatible with Maven BOMs.

Core mechanics:

1. You select a specific **Spring Modulith BOM version**.
2. You import the BOM into your build tool's dependency management mechanism.
3. When declaring an artifact managed by the BOM **without specifying an explicit version**, the build tool resolves its version from the applied management rules/constraints.
4. You verify the **resolved** dependencies before running or releasing the application.

Conceptual illustration, not actual release version names:

```text
spring-modulith-bom:VERSION_M
    ├── spring-modulith-starter-core → version managed by BOM M
    ├── spring-modulith-starter-test → version managed by BOM M
    └── spring-modulith-docs         → version managed by BOM M
```

**This does not mean** a BOM can automatically fix every conflict. Final resolved versions still depend on Maven/Gradle dependency resolution rules, directly declared versions, other BOMs, and the dependency graph. Therefore, "imported the BOM" and "libraries resolved as intended" are two separate things to verify.

## 3. Declaring the Spring Modulith BOM with Maven

In a Maven project using the Spring Boot parent, you can declare the Spring Modulith BOM inside `dependencyManagement`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>BOOT_VERSION</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>shop-modulith</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <properties>
        <java.version>17</java.version>
        <spring-modulith.version>MODULITH_VERSION</spring-modulith.version>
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
            <artifactId>spring-modulith-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.springframework.modulith</groupId>
            <artifactId>spring-modulith-docs</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

`BOOT_VERSION` and `MODULITH_VERSION` are **placeholders**: replace them with **real release version numbers** available in the artifact repository and documented as compatible before running the build. `java.version` must also meet the requirements of the chosen Spring Boot/Modulith line. The example illustrates version management structure only, without endorsing a specific version pair.

In this configuration:

- Spring Boot parent supplies dependency management for the Spring Boot ecosystem and related build configuration.
- Spring Modulith BOM supplies versions for the Spring Modulith artifacts listed in the BOM.
- `starter-core` is used by the application; `starter-test` and `docs` are placed in test scope in the example.
- Spring Modulith dependencies **have no `<version>` tag**, making centralized version management explicit right in the POM.

If you do not use `spring-boot-starter-parent`, you can import the Spring Boot BOM inside `dependencyManagement` and configure required plugins yourself. **Importing a BOM does not replace `pluginManagement` or Maven Compiler/Surefire configuration.**

### Why must the BOM be placed inside `dependencyManagement`?

The snippet below is **misused**:

```xml
<!-- Wrong: declaring the BOM as a regular dependency. -->
<dependencies>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-bom</artifactId>
        <version>MODULITH_VERSION</version>
        <type>pom</type>
    </dependency>
</dependencies>
```

Maven requires `dependencyManagement` with `type=pom` and `scope=import` to import the version declarations managed by the BOM. A BOM is not a Java library to put onto the application classpath like `starter-core`.

### When a Maven project has multiple build modules

For example, a project with `shop-app`, `shop-api`, and `shop-integration-test` (these are **Maven modules**, distinct from Spring Modulith's *application module* concept). You can place the Spring Modulith BOM in the **parent POM that the Maven modules actually inherit from**. Child POMs then only declare the Spring Modulith artifacts appropriate to each module's function.

If a POM acts solely as an *aggregator* via `<modules>` while child POMs do not declare it as their `<parent>`, do not assume the aggregator's `dependencyManagement` is inherited automatically.

## 4. Declaring the BOM with Gradle

Gradle can consume a Maven BOM via a **native platform**. With Gradle Groovy DSL, an example dependency configuration:

```groovy
// build.gradle (Groovy DSL)
def springModulithVersion = 'MODULITH_VERSION'

dependencies {
    implementation platform("org.springframework.modulith:spring-modulith-bom:${springModulithVersion}")
    implementation 'org.springframework.modulith:spring-modulith-starter-core'

    testImplementation platform("org.springframework.modulith:spring-modulith-bom:${springModulithVersion}")
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-docs'
}
```

This is an **illustrative configuration snippet**, assuming the project already has the necessary Java/Spring Boot plugins and repositories. Replace `MODULITH_VERSION` with an actual version. The platform in `implementation` provides constraints for application configurations; declaring it separately for `testImplementation` here makes version management of test dependencies explicit.

A Gradle project using the `io.spring.dependency-management` plugin can also import a Maven BOM in the familiar Spring ecosystem style:

```groovy
// Only use when the project already applies the io.spring.dependency-management plugin.
ext['springModulithVersion'] = 'MODULITH_VERSION'

dependencyManagement {
    imports {
        mavenBom "org.springframework.modulith:spring-modulith-bom:${springModulithVersion}"
    }
}

dependencies {
    implementation 'org.springframework.modulith:spring-modulith-starter-core'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}
```

The two snippets demonstrate **two different mechanisms**: Gradle's native `platform(...)` and the `io.spring.dependency-management` plugin. Choose the mechanism suited to your project and inspect its resolved versions; avoid importing the same BOM repeatedly without a clear reason. In Gradle, version constraint resolution can behave differently from Maven, especially when other platforms or explicit versions are present.

### Differences Between Maven BOM and Gradle Platform

| Aspect | Maven | Gradle native |
| --- | --- | --- |
| Importing BOM | `dependencyManagement` + `type=pom` + `scope=import` | `platform("group:artifact:version")` |
| Declaring used libraries | Inside `<dependencies>` | Inside `dependencies { ... }` |
| Omitting per-artifact versions | Maven takes versions from active dependency management | Gradle resolves via constraints/platforms and other requested versions |
| Inspecting results | `help:effective-pom`, `dependency:tree` | `dependencies`, `dependencyInsight` |
| Test scope | `<scope>test</scope>` | `testImplementation`, `testRuntimeOnly` depending on goal |

## 5. Choosing Versions: Spring Boot BOM and Spring Modulith BOM Must Work Together

A common misconception: **"I picked the Spring Modulith BOM, so Spring Boot, Actuator, Micrometer, and tracing versions are automatically right too."** That is not guaranteed by the Spring Modulith BOM alone.

Spring Boot and Spring Modulith have **different release lines and dependency management scopes**. In this documentation and observability module, libraries play these roles:

```mermaid
flowchart TB
    BOOT[Spring Boot version / BOM] --> FRAME[Spring Framework & Spring Boot stack]
    BOOT --> ACT[Actuator, Micrometer, tracing stack under Boot management]
    MOD[Spring Modulith BOM version] --> CORE[Modulith core, test, docs]
    MOD --> OBS[Modulith observability artifacts]
    FRAME -.-> APP[Spring Boot Application]
    ACT -.-> APP
    CORE -.-> APP
    OBS -.-> APP
```

The diagram describes **primary management scopes**, not an assertion that every artifact in a group is managed by its corresponding BOM across all version lines. Inspect the published BOM contents and your actual project's dependency graph.

Follow this sequence:

1. **Identify the Spring Boot line in use** and its corresponding Java requirement.
2. **Read the compatibility matrix/release notes** of the Spring Modulith line you plan to adopt to select a version supported with that Spring Boot version.
3. **Pin** a concrete Spring Modulith BOM version, avoiding dynamic versions or uncontrolled version ranges in release builds.
4. **Declare Spring Modulith artifacts without individual versions** when managed by the BOM, unless there is a documented and thoroughly tested reason.
5. **Verify resolved dependencies** across compile, test, and runtime environments, especially after changing Spring Boot or Modulith.

The Spring Modulith BOM helps **align Modulith's internal versions**, yet does not by itself prove the entire Spring Boot + Modulith + Micrometer + exporter combination is compatible. If you need a combination outside the official compatibility matrix, test proactively rather than assuming the BOM fixes it automatically.

### What happens when a version is overridden manually?

This Maven example introduces a point requiring control:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-core</artifactId>
    <version>ANOTHER_VERSION</version>
</dependency>
```

A direct dependency version can override the BOM's intended version. When one artifact is forced onto another version while related artifacts still follow the BOM, synchronization benefits diminish. If you must override to work around a known bug, document the reason, scope, and removal plan, then verify the actual resolved versions.

## 6. Inspecting Which Versions Are Actually Used

**Reading the build file is not enough.** Inspect the dependency graph after Maven/Gradle resolves constraints, inheritance, and transitive dependencies.

### Maven

Inside the Maven project directory, you can run:

```bash
./mvnw help:effective-pom
./mvnw dependency:tree -Dincludes=org.springframework.modulith
```

On Windows PowerShell, use `./mvnw.cmd` or `.\mvnw.cmd` instead of `./mvnw`. `effective-pom` shows combined declarations from parent and dependency management; `dependency:tree` shows the actual Modulith artifacts in the dependency tree along with their resolved versions. If plugins or artifact filters behave differently across Maven Dependency Plugin versions, run `dependency:tree` unfiltered and search for artifacts with `groupId` `org.springframework.modulith`.

### Gradle

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencies --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency spring-modulith --configuration runtimeClasspath
```

On Windows, use `gradlew.bat`. `dependencyInsight` shows why a version was selected, though if inspecting a specific artifact, pass the exact artifact name to `--dependency` instead of filtering too broadly. `runtimeClasspath` and `testRuntimeClasspath` can contain different sets of artifacts.

Check at least three things:

| Verification question | Why does it matter? |
| --- | --- |
| Did all Spring Modulith artifacts resolve to the expected version? | Detects direct versions or other constraints overriding the BOM |
| Do runtime and test dependencies belong to the same compatible Modulith line? | Prevents testing against one API while runtime uses a different version |
| What versions are Spring Boot and Actuator/tracing libraries on? | Assesses compatibility with the observability environment |

Once versions match, run module tests and appropriate integration tests. For example, a test calling `ApplicationModules.of(...).verify()` catches module dependency issues within Spring Modulith's scope; it **does not replace** checking the dependency graph.

## 7. Applying the BOM to Documentation and Observability

In a `shop` application with application modules `order`, `inventory`, and `payment`, you can use documentation/module graphs to view declared dependency relationships and runtime observability to inspect traces when placing an order across multiple modules.

A sensible setup roadmap is:

1. **Choose the version line.** Lock in compatible Spring Boot and Spring Modulith versions; declare the Spring Modulith BOM in shared dependency management.
2. **Add core and test.** Declare Spring Modulith artifacts needed for modeling and verifying modules, letting the BOM determine their versions.
3. **Add documentation tools if used.** For instance, `spring-modulith-docs` for tests generating documentation/module graphs; confirm its version is managed by the BOM.
4. **Add matching Actuator/observability/tracing components.** Distinguish Spring Modulith artifacts from Actuator, Micrometer, and exporters belonging to the Spring Boot ecosystem. Those components need their own dependencies and configuration.
5. **Cross-check at runtime.** Run a request through `order` → `inventory` → `payment`, observe collected spans/logs/metrics, and compare against module boundaries in the generated documentation.

Workflow diagram:

```mermaid
flowchart LR
    V[Choose compatible Boot/Modulith pair] --> BOM[Import Modulith BOM]
    BOM --> DEP[Add needed dependencies]
    DEP --> RES[Verify resolved versions]
    RES --> DOC[Generate module graph / verify]
    RES --> OBS[Run Actuator / metrics / tracing]
    DOC --> CMP[Cross-check architecture with runtime]
    OBS --> CMP
```

Important example: when traces do not appear in the backend, having the right BOM **is not enough** to conclude observability is working. You also need to check tracing/exporter configuration, sampling, the collector, async context propagation setup, and whether the target call path is actually instrumented.

Conversely, when the module graph shows an invalid dependency, upgrading the BOM version is not an architectural fix. Inspect the module's public API, package structure, and dependency directions in code.

## 8. Common Configuration Errors

| Symptom | Cause to check | How to fix |
| --- | --- | --- |
| Maven reports a Spring Modulith dependency has no version | BOM not imported or artifact not in the BOM in use | Check `dependencyManagement`, `scope=import`, artifact coordinates, and published BOM |
| Gradle cannot resolve a versionless dependency | No active platform/constraint in the relevant configuration | Check `implementation`/`testImplementation`, dependency management plugin, and dependency graph |
| BOM imported, yet one artifact still uses another version | Direct version or another rule/constraint participated in resolution | Inspect effective POM or `dependencyInsight`; remove unnecessary overrides |
| Tests run, yet app fails with `NoSuchMethodError`/`NoClassDefFoundError` | Possible incompatible versions or missing runtime artifact | Compare compile/test/runtime classpaths and compatibility matrix; do not assume a single cause |
| New BOM used, yet runtime tracing produces no data | Missing instrumentation, bridge/exporter/collector, or sampling | Check observability configuration and trace export path alongside dependencies |
| Multiple subprojects have different BOM versions | Version declared redundantly in multiple places | Centralize the version to a single intentional source; audit each subproject |
| Upgraded Spring Boot while leaving Modulith unchecked | Version pair may fall outside the supported range | Consult compatibility docs and test before upgrading |

### Do not confuse dependency management with plugin management

Maven/Gradle plugins handle compiling, testing, packaging, and running builds. Plugin versions are **not automatically** managed by the Spring Modulith BOM. For example, the Maven Compiler Plugin or Gradle's Spring Boot plugin must be configured per project build conventions; importing `spring-modulith-bom` does not govern their versions.

### Do not confuse a Maven module with a Spring Modulith application module

A multi-module Maven project can produce multiple JARs at build time; a Spring Modulith application module is an architectural unit inside a Spring Boot application. The BOM operates at the **build's dependency management layer**, whereas Spring Modulith boundary analysis operates at the **application architecture layer**. A project with a single `pom.xml` can still have many application modules; a project with many POMs does not automatically have well-designed application modules.

## 9. Controlled Upgrade Workflow

When upgrading Spring Modulith to adopt new documentation or observability features, follow this sequence:

```text
Check current version
    ↓
Read release notes and Spring Boot/Java compatibility
    ↓
Update the single BOM version in the centralized management location
    ↓
Re-resolve dependency graph (runtime + test)
    ↓
Run module tests and integration tests
    ↓
Test doc generation, Actuator, event metrics, tracing
    ↓
Compare before/after results and record changes
```

When versions are managed centrally, upgrade diffs are typically smaller and easier to review since you avoid scattered edits across many dependencies. Still, bumping a BOM can update multiple libraries at once; review release notes for API, configuration, auto-configuration changes, and Java/Spring Boot requirements before releasing.

For repeatable builds, prefer **pinning an exact release version**, check lockfiles/dependency locking if your project uses them, archive key test results, and ensure CI pipelines use the same dependency management setup. A BOM does not generate lockfiles or guarantee bit-for-bit reproducible builds by itself.

## 10. Self-Check Practice Exercise

**Scenario:** a Spring Boot application has modules `order`, `inventory`, and `notification`. You want to generate module graph documentation, run boundary verification tests, and enable tracing to observe order processing.

1. Pick a compatible Spring Boot/Spring Modulith pair from official documentation. State the exact intended version for each.
2. In Maven or Gradle, declare the Spring Modulith BOM in the right place, then add core and test without specifying per-dependency Modulith versions.
3. Add the dependency for generating module graph documentation, ensuring its scope matches where the application runs `Documenter`.
4. Use `dependency:tree` or `dependencyInsight` to inspect the actually resolved Spring Modulith artifacts; record their versions and spot any overrides.
5. Run application module verification, generate architectural documentation, and execute a traced order flow. Explain why **the BOM solves only part** of the requirements for these three activities.
6. Temporarily set a direct version differing from the BOM on one artifact in a test branch, observe the resolution result, then restore centralized management. Do not merge the experimental override into release branches.

**Completion criteria:** you can explain what a BOM manages, import it properly in Maven/Gradle, pick a Spring Modulith version compatible with Spring Boot, confirm resolved versions, and avoid equating version management with documentation generation or runtime observability.

## Reference Documentation for Project Application

- [Spring Modulith Reference Documentation](https://docs.spring.io/spring-modulith/reference/) — locate dependency setup, release compatibility, documentation, and observability for the **exact version you will use**.
- [Spring Boot Reference Documentation](https://docs.spring.io/spring-boot/reference/) — cross-check Java requirements, dependency management, Actuator, and Micrometer Tracing.
- [Maven Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html) — how Maven manages and prioritizes versions.
- [Gradle Platforms](https://docs.gradle.org/current/userguide/platforms.html) — importing BOMs as platforms and dependency constraints.

These links lead to general reference documentation; in real builds, select the **exact version branch** matching your project instead of assuming the latest documentation applies.
