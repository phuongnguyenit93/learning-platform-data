# Managing BOMs and Module Versions

## 1. Context: Why Do Versions Affect Modularity?

In a Spring Boot application using **Spring Modulith**, we organize source code into *application modules*, describe module boundaries and dependencies, publish events to reduce coupling, and observe actual interactions through Spring Boot Actuator, Micrometer metrics, and tracing.

Some issues that look like architectural bugs actually stem from **library version mismatches**:

- The Spring Modulith observability library requires a Micrometer or Spring Framework API absent from the running Spring Boot baseline.
- Module graph tests pass at build time, yet production lacks the runtime dependency needed to expose the Modulith Actuator endpoint.
- The event publication registry queries an older table after an upgrade while the new implementation's schema differs.
- One module builds with the newer dependency set while another pulls in an older version via transitive dependencies.
- Traces do not appear due to a missing bridge/exporter or incompatible tracing and instrumentation versions.
- When upgrading Spring Modulith, the semantics of *event publication completion* may change, altering transaction behavior and how processing state is read.

The lesson **Managing BOMs and Module Versions** belongs to the **Versions** chapter within the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. It explains how to select compatible Spring Boot and Spring Modulith versions, manage libraries for the module graph, Actuator, event metrics, tracing, and context propagation, and then verify both architecture and runtime application behavior.

### Learning Outcomes

After this lesson, learners can:

1. Explain a **BOM (Bill of Materials)** and distinguish between versions of build artifacts, frameworks, dependencies, and application modules.
2. Choose the right **Spring Modulith release train** for the Spring Boot branch in use.
3. Declare the Spring Boot BOM and Spring Modulith BOM in **Maven** or **Gradle** without pinning individual versions on each Modulith artifact.
4. Separate compile/runtime/test/docs dependencies and distinguish module graph tooling from observability tooling.
5. Inspect the **actually resolved versions**, trace transitive dependencies, and manage changes in a controlled manner.
6. Design an upgrade workflow covering startup, module verification, documentation, Actuator, event publications, metrics, and tracing.

> Version examples in this lesson were verified against Spring documentation on **2026-11-27**: Spring Modulith **2.2.0** reached GA on 2026-11-19 and is built against Spring Boot **4.2** / Spring Framework **7.1**. The examples below use **Spring Boot 4.2.0 + Spring Modulith 2.2.0** as a consistent pair. For projects still on Spring Boot 3.5, check the corresponding Spring Modulith 1.4.x branch before selecting versions; do not mechanically copy 2.2 configuration into a Boot 3 application.

## 2. Distinguishing Four Meanings of "Version"

The term "module version" carries several meanings in the Java ecosystem:

| Concept | Example | Managed by | Impact |
| --- | --- | --- | --- |
| Spring Boot version | 4.2.0 | Parent POM / Boot Gradle plugin / Boot BOM | Spring Framework, Spring Data, Micrometer, Boot-tested libraries |
| Spring Modulith version | 2.2.0 | `spring-modulith-bom` | Modulith API/core/docs/actuator/events/observability |
| Application artifact version | `shop-app:1.8.0` | `project.version`, POM, CI/CD | Released artifact or container image |
| Module API/domain event version | `OrderPlacedV2`, `orders-api:2.0` if split into a JAR | Application contract controlled by the development team | Compatibility with listeners, persisted data, external integrations |

By default, a **Spring Modulith application module** is an architectural boundary detected via packages within the same application. It is **not required** to be a Maven/Gradle subproject and **does not automatically carry an independent version number** merely by being an application module.

Package example:

~~~text
com.example.shop
├── ShopApplication.java
├── orders                <-- application module
│   ├── OrderPlaced.java
│   └── internal/...
├── inventory             <-- application module
│   └── internal/...
└── shipping              <-- application module
    └── internal/...
~~~

All packages above can live inside the same `shop-app:1.8.0` artifact, sharing a single classpath and one Spring Modulith runtime. Splitting them into separate Gradle/Maven modules is a decision about **build organization and artifact distribution**, not a requirement of Spring Modulith.

## 3. What Does a BOM Do and Not Do?

A **BOM (Bill of Materials)** is a POM declaring a managed set of library versions. Once a project imports the BOM, managed dependencies can be declared **without specifying a version directly on each dependency**.

Conceptual illustration:

~~~text
Spring Boot dependency management
 ├── Spring Framework
 ├── Spring Data
 ├── Micrometer / Tracing
 ├── Jackson and other libraries
 └── Spring Boot starters

Spring Modulith BOM
 ├── spring-modulith-starter-core
 ├── spring-modulith-starter-insight
 ├── spring-modulith-actuator
 ├── spring-modulith-observability-api/core
 ├── spring-modulith-starter-jdbc / starter-jpa
 ├── spring-modulith-starter-test
 └── spring-modulith-docs
~~~

The two BOMs cover **two distinct scopes**: Boot manages the Spring/third-party platform, while Modulith keeps Modulith artifacts synchronized within a release train.

### A BOM Is Not a Runtime Dependency

Importing `spring-modulith-bom` **does not add** the Modulith Actuator, documentation generator, or event registry to the application. To use a feature, you must still declare the corresponding dependency artifact.

A BOM also **does not**:

- Force every dependency to the exact version in every tool and every scenario.
- Create database tables or migrations for the event publication registry.
- Guarantee backwards API compatibility across a major version upgrade.
- Prove that two Spring Boot / Spring Modulith release trains are compatible with each other.
- Automatically generate module graphs, expose Actuator endpoints, or configure an OTLP exporter.

After importing a BOM, always inspect **dependency resolution** to confirm the actual resolved versions. Specifically, Gradle native `platform(...)` creates version constraints that can still be adjusted by the dependency graph; `enforcedPlatform(...)` enforces stricter constraints and affects consumers if you publish a library.

## 4. Selecting the Spring Boot and Spring Modulith Pair

Before editing POM/Gradle files, identify your current Spring Boot version and the Modulith branch confirmed compatible by official documentation.

| Reference branch | Corresponding platform | When to consider |
| --- | --- | --- |
| Spring Modulith **1.4.x** | Compiled against **Spring Boot 3.5**; 1.4 docs also list testing across Boot 3.x lines | Projects maintaining Spring Boot 3.x |
| Spring Modulith **2.0.x** | Generation moving to **Spring Boot 4.0**, Spring Framework 7 | Projects on Boot 4.0 not yet upgrading higher |
| Spring Modulith **2.1.x** | Spring Boot 4 generation, released after 2.0; check matching release matrix | Projects tracking the 2.1 release train |
| Spring Modulith **2.2.0** | GA release 2026-11-19, built with **Spring Boot 4.2 / Framework 7.1** | New example in this lesson; evaluate migration before upgrading |

This guidance reflects the **date of writing**, not a mapping guaranteeing every patch version is compatible. For any specific version, read its compatibility matrix, release notes, and dependency tree.

**Version selection rules:**

1. Lock a supported Spring Boot release train and an appropriate runtime JDK.
2. Pick a compatible Spring Modulith release train.
3. Pin **one** Spring Modulith BOM version for the entire application.
4. Let Boot manage Boot-supported Spring Framework/Data/Micrometer libraries.
5. Avoid pinning separate versions on `spring-modulith-docs`, `spring-modulith-observability-core`, or `spring-modulith-starter-test` when a BOM is already imported.
6. Before bumping major/minor versions, review release notes, migration guides, events/observability changes, and persistence schemas.

> Do not mix Spring Modulith 1.x and 2.x directly on the same classpath. Upgrading from Boot 3/Modulith 1.x to Boot 4/Modulith 2.x is a platform transition that can affect APIs, auto-configuration, serialization, and integration tests.

## 5. Maven: Declaring One Modulith Version in One Place

### 5.1. Application Using the Spring Boot Parent POM

The `pom.xml` snippet below is a **sample configuration for Boot 4.2.0 / Modulith 2.2.0**, focused on version management:

~~~xml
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
    <version>1.8.0-SNAPSHOT</version>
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
            <groupId>org.springframework.modulith</groupId>
            <artifactId>spring-modulith-docs</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
~~~

If the application does not inherit from the Spring Boot parent, import the `org.springframework.boot:spring-boot-dependencies` BOM inside `dependencyManagement`, then import the matching Spring Modulith BOM. In that setup, you must manage required Maven plugins yourself because importing a BOM **does not** bring in the full plugin management behavior of the Boot parent.

In this example, `spring-modulith-starter-insight` integrates **Modulith Actuator + Modulith observability** alongside the base Actuator starter. Exporting traces to external systems (OTLP/Zipkin) still requires a tracing bridge/exporter and pipeline configuration compatible with the Spring Boot version.

### 5.2. Why Place the Version in Properties?

When bumping `spring-modulith.version` from `2.2.0` to a compatible patch, you only edit **one place** and run the verification suite. If each dependency specifies its own version, the configuration easily falls into this state:

~~~xml
<!-- WRONG example: Modulith artifacts from mismatched generations -->
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-core</artifactId>
    <version>2.2.0</version>
</dependency>
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-docs</artifactId>
    <version>1.4.14</version>
    <scope>test</scope>
</dependency>
~~~

The older `docs` artifact may invoke legacy APIs in the newer `core`, causing `NoSuchMethodError`, `ClassNotFoundException`, or plugin/test failures. This is **an illustration of the risk**, not a claim that this exact artifact pair always fails in the same way.

### 5.3. Multi-Module Maven

In a Maven reactor with multiple build modules:

~~~text
shop-parent/pom.xml
shop-parent/orders/pom.xml
shop-parent/shipping/pom.xml
shop-parent/application/pom.xml
~~~

Place Boot/Modulith versions and `dependencyManagement` in the **shared parent POM** that submodules actually inherit from. Submodules only declare the artifacts and scopes they need. If a submodule does not inherit from the parent, it **does not receive the BOM** merely by sitting next to other directories in the reactor.

The parent's Maven `dependencyManagement` keeps submodules aligned, whereas the version of the `orders` or `shipping` artifact itself remains an application/library release decision. If a public API module is published as a JAR consumed outside the application, manage semantic versioning for that API separately.

## 6. Gradle: Two Ways to Import a BOM—Pick One Strategy

Spring Boot Gradle supports two main approaches: the `io.spring.dependency-management` plugin or Gradle native BOM support via `platform(...)`. Choose **one** approach to manage dependencies clearly and consistently.

### 6.1. Approach A — Dependency-Management Plugin

Example `build.gradle` (Groovy DSL):

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.2.0'
    id 'io.spring.dependency-management' version '1.1.7'
}

group = 'com.example'
version = '1.8.0-SNAPSHOT'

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
    testImplementation 'org.springframework.modulith:spring-modulith-docs'
}
~~~

When applying the dependency management plugin alongside the Spring Boot plugin, the Boot BOM is automatically imported matching the Boot plugin version. `springModulithVersion` serves as the **single** control point for the Modulith BOM. The plugin versions shown reflect Spring Boot 4.2 documentation; in a real build, verify supported Gradle and plugin versions.

### 6.2. Approach B — Gradle Native `platform`

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.2.0'
}

group = 'com.example'
version = '1.8.0-SNAPSHOT'

def bootVersion = '4.2.0'
def modulithVersion = '2.2.0'

dependencies {
    implementation platform("org.springframework.boot:spring-boot-dependencies:${bootVersion}")
    implementation platform("org.springframework.modulith:spring-modulith-bom:${modulithVersion}")

    implementation 'org.springframework.modulith:spring-modulith-starter-core'
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'

    testImplementation platform("org.springframework.boot:spring-boot-dependencies:${bootVersion}")
    testImplementation platform("org.springframework.modulith:spring-modulith-bom:${modulithVersion}")
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-docs'
}
~~~

In this variant, the Boot version appears in both the plugin and the BOM, so **they must be bumped together** when upgrading. You can extract versions into `gradle.properties` or a version catalog to avoid typing them twice, while keeping in mind that the Gradle plugin version and the platform version are **two separate configuration mechanisms**.

`platform` creates **version constraints** rather than strictly locking versions across every dependency graph. When conflicts arise, run:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --configuration runtimeClasspath \
  --dependency org.springframework.modulith
~~~

to inspect the **selected version** and why it was chosen. Use `enforcedPlatform` only when you understand its impact: it applies stronger constraints and can affect downstream consumers of a published library.

### 6.3. Multi-Project Gradle

In a project with subprojects:

~~~text
settings.gradle
build.gradle
application/build.gradle
orders/build.gradle
shipping/build.gradle
~~~

Ensure **every subproject using the libraries** receives the appropriate dependency management (via a shared convention plugin or declaring `platform` in the relevant configurations). Declaring `platform` only on the root project does not automatically manage versions for subprojects that do not apply it.

If `orders` and `shipping` are solely *application modules* detected by package, there is **no need** to split them into Gradle subprojects for versioning reasons; structure the build around actual engineering needs.

## 7. Choosing Artifacts for the Right Purpose and Scope

Spring Modulith is organized into feature-based libraries; not every artifact belongs on the production classpath.

| Need | Typical artifact | Typical scope | Why |
| --- | --- | --- | --- |
| Core application module runtime infrastructure | `spring-modulith-starter-core` | `implementation` / compile | Core API and foundational infrastructure |
| Module graph and verification in tests | Core API + `spring-modulith-starter-test` | Test | Verifies package boundaries and module bootstrapping |
| Generating module graph / canvas documentation | `spring-modulith-docs` | Test | `Documenter` typically runs during test/build |
| Exposing module graph via Actuator + observability | `spring-modulith-starter-insight` | Runtime | Convenient bundle of Actuator and Modulith observation |
| Exposing module Actuator only | `spring-modulith-actuator` with Boot Actuator | Runtime | Used when the Insight starter is not desired |
| Instrumenting interactions only | `spring-modulith-observability-core` | Runtime | Instruments module boundaries; metric customization may need API at compile scope |
| Customizing event metrics/observability | `spring-modulith-observability-api` | Compile/implementation | Customization API when invoked directly by application code |
| Event publication registry using JDBC | `spring-modulith-starter-jdbc` | Compile/implementation | Registry + storage/serializer for the JDBC model |
| Event publication registry using JPA | `spring-modulith-starter-jpa` | Compile/implementation | Alternative for persistent publication |
| Out-of-process trace export | Micrometer tracing bridge + Boot-supported exporter | Runtime/implementation per API usage | Connects Observation to OTLP/Zipkin/collector |
| Prometheus | `micrometer-registry-prometheus` | Runtime | Provides Prometheus metric endpoint/export |

This table serves as a **dependency selection guide**. Artifact names, transitive dependencies pulled by starters, and scopes may vary across release trains; consult the "Spring Modulith modules" Appendix for your exact project version.

### 7.1. Common Scope Mistakes

**Mistake 1 — putting `docs` on runtime only:** generating the module graph is normally a build/test task. Shipping the documentation library in production does not generate diagrams automatically and bloats the classpath.

**Mistake 2 — putting `actuator` in test only:** tests may verify architecture, but production instances will lack the Modulith endpoint without the runtime dependency.

**Mistake 3 — adding Insight alongside redundant standalone artifacts:** the Insight starter already brings in Actuator and observability support per the official guide. Inspect the dependency graph before adding individual artifacts again to avoid duplicate configuration.

**Mistake 4 — forgetting the tracing bridge/exporter:** module observation can create internal spans without a collector ever receiving traces; you must configure Micrometer Tracing and the export pipeline for your Spring Boot version.

**Mistake 5 — assuming the BOM pre-installs the JDBC registry:** importing the BOM alone does not add storage implementations or registry schemas.

### 7.2. Artifact Differences Between Modulith 1.x and 2.x

In Spring Modulith 1.4 documentation, `spring-modulith-observability` is used for direct instrumentation. In the 2.2 line, the documentation describes `spring-modulith-observability-core` and `spring-modulith-observability-api`, or choosing `spring-modulith-starter-insight`.

This illustrates why you should not copy artifact coordinates from a tutorial targeting a different release train. When upgrading, **read versioned documentation** and inspect the starters in the new BOM before changing dependencies.

## 8. How Do BOMs and Versions Relate to the Module Graph?

The module graph captures relationships between **application modules**. Analysis tools typically run at **test/build time**, whereas the Modulith Actuator must be on the **runtime classpath** to inspect architecture on a running instance.

Example of architecture verification and documentation generation:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentationTests {

    @Test
    void verifyDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }

    @Test
    void generateModuleDiagram() {
        var modules = ApplicationModules.of(ShopApplication.class);
        new Documenter(modules).writeDocumentation();
    }
}
~~~

`ShopApplication` is an illustrative entrypoint class. The `spring-modulith-docs` dependency must be present on the test classpath when using `Documenter`; output is written to the build directory according to Spring Modulith configuration.

When upgrading Modulith, compare:

- Does `ApplicationModules.verify()` still run and report the expected structure?
- Which packages are detected as modules—did detection rules change?
- Did the module graph/canvas gain or lose any boundaries, dependencies, or event listeners?
- Do generated documentation files keep the format and path expected by your pipeline?
- Does runtime Actuator return a graph matching **the same commit artifact** verified by tests?

**The graph is an architectural check**, not a runtime trace. A version change can alter module detection or documenter output, so graph tests must be part of the upgrade process rather than checking application startup alone.

## 9. How BOMs and Versions Relate to Actuator, Metrics, and Tracing

Observability flow in a sample application:

~~~mermaid
flowchart LR
    M[Spring Modulith module boundaries] --> O[Modulith observability instrumentation]
    O --> R[Micrometer Observation]
    R --> S[Micrometer Tracing bridge]
    S --> E[Exporter OTLP / Zipkin]
    E --> B[Trace backend]
    R --> A[Micrometer metrics]
    A --> P[Actuator / Prometheus]
~~~

Components belong to different dependency groups:

1. **Spring Modulith BOM:** manages core artifacts, observability instrumentation, and Actuator extensions.
2. **Spring Boot dependency management:** manages Boot starters, Spring Framework, Micrometer, and supporting libraries tested together by Boot.
3. **Export channel dependencies:** bridge/exporter/registry for your chosen observability backend.
4. **Runtime configuration:** sampling, collector endpoints, Actuator security, and executors so context propagation works effectively.

Do not try to fix "missing traces" by forcing the latest version on individual Micrometer libraries. First verify: are spans created, is sampling enabled, are the tracing bridge/exporter on the runtime classpath, is the collector receiving data, and is the backend storing it?

### 9.1. Modulith Actuator

With Insight or Modulith Actuator, the application can expose `/actuator/modulith` when Actuator and the endpoint are enabled and exposed.

Example:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,modulith
~~~

Endpoints must be secured according to operational policy. Successful application startup alone does not prove an endpoint is exposed; invoke the actual endpoint and inspect the application module list.

### 9.2. Event Metrics

In the Modulith 2.2 line, official documentation describes metrics related to event publication, such as:

- `module.events.published`: counter of publications.
- `module.events.published.<moduleIdentifier>.<simpleEventTypeName>`: counter per event type and module.

Metric names are normalized when exported to Prometheus or other monitoring systems. These metrics are tied to specific versions/documentation pages; when upgrading, verify actual meter names and tags before modifying dashboards.

Never put `eventId`, `orderId`, or `traceId` in metric labels due to high cardinality. Store those in structured logs or span attributes under an appropriate data policy.

### 9.3. Context Propagation

Async listeners execute on another thread; changing Spring Framework, Micrometer, or executors can alter context propagation behavior. Tests should verify:

- Trace/span context on the request thread and listener thread.
- Propagation across `@Async`, executors, and optional task decorators.
- Whether `eventId` remains stable across retries/restarts.
- That transaction or security context is not inadvertently propagated beyond policy.

A trace span does not replace proof that a publication completed. Runtime observability versions matter, yet completion semantics still depend on Spring Modulith events and the transaction manager.

## 10. Upgrading the Event Publication Registry Must Account for Data

An application module can publish an event inside a transaction, with another module's listener handling it after commit. With a **persistent event publication registry**, pending publications may be persisted, so a library upgrade is more than bumping a dependency version.

~~~mermaid
sequenceDiagram
    participant O as orders
    participant R as Publication registry
    participant L as shipping listener
    O->>R: Record publication
    O->>O: Commit source transaction
    R-->>L: Listener receives event after commit
    L->>L: Execute side effect
    L-->>R: Mark completion on success
~~~

This diagram is a logical model; exact write order and transaction boundaries depend on the implementation.

### 10.1. A Version Change Worth Testing

In **Spring Modulith 2.2**, the official release announcement notes that **marking an event publication as completed participates in the listener's transaction by default**. As a result, the listener's business changes and the completion update commit or roll back together. This release also distinguishes **failed** publications from **abandoned** ones.

If an existing application has monitoring or retry workflows relying on prior publication statuses, read the migration notes, review queries, and test transaction rollback scenarios. Do not assume the event registry shares the exact same state model across every Spring Modulith release.

### 10.2. Registry Upgrade Checklist

- Confirm the registry implementation in use: JDBC, JPA, MongoDB, or another backend.
- Verify schema initialization or migrations for the target release. Do not copy SQL from another release.
- Verify that the event serializer is compatible with stored payloads; watch for record structure changes or Jackson version bumps.
- Check the status of incomplete publications from before the upgrade and review retry/resubmission mechanics.
- Run a test that fails a transaction during listener execution, then inspect both side effects and completion state.
- Ensure listeners are **idempotent**; persistent completion alone does not provide exactly-once delivery guarantees.
- During rolling upgrades with instances running different versions, assess whether both can safely read/write the same registry schema and event format.

**Incident example:** a listener wrote a shipping request, but the process terminated before completion was persisted, and the publication was later replayed. An idempotent listener paired with a unique constraint on the event/business key prevents duplicate shipping requests. This handling must be verified with tests against the target release.

## 11. Inspecting Actually Resolved Versions

POM/Gradle declarations express **intent**, whereas the dependency tree shows the **result** after applying BOMs, transitive dependencies, and version constraints.

### 11.1. With Maven

Run inside a Maven-configured project:

~~~bash
./mvnw help:effective-pom
./mvnw dependency:tree -Dincludes=org.springframework.modulith
./mvnw dependency:tree -Dincludes=io.micrometer
./mvnw dependency:tree -Dincludes=org.springframework
~~~

`effective-pom` shows inherited dependency management and plugin configurations; `dependency:tree` reveals resolved dependencies and their current scopes. If the project has no Maven Wrapper, run `mvn` with a supported Maven version.

Note that `dependency:tree -Dincludes=org.springframework.modulith` filters by group; inspect the full tree as well when tracking down libraries pulling unexpected transitive dependencies.

### 11.2. With Gradle

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --configuration runtimeClasspath \
    --dependency spring-modulith-observability-core
./gradlew dependencyInsight --configuration runtimeClasspath \
    --dependency micrometer-tracing
~~~

On Windows, use `gradlew.bat` or the wrapper invocation appropriate for your shell. `dependencyInsight` explains why a version was selected—for example, due to a transitive dependency, platform constraint, or explicit declaration.

### 11.3. Drift Signals to Catch

| Symptom | Likely cause | Where to inspect |
| --- | --- | --- |
| `NoSuchMethodError` / `NoClassDefFoundError` | Build and runtime libraries from different generations | Check `runtimeClasspath`, transitive dependencies, and resolved versions |
| `Documenter` fails to load | Missing `docs` in test scope or mismatched docs/core API | Check `testRuntimeClasspath`, BOM, and imports |
| Modulith Actuator missing | Missing Insight/Actuator at runtime or unexposed endpoint | Dependency tree and Actuator configuration |
| Trace spans missing in backend | Missing bridge/exporter or exporter configuration | Check classpath, sampling, and collector |
| Registry cannot read publications | Schema/serializer no longer compatible | Migration notes and fixture data from previous version |
| One build module uses new version, another uses old | BOM declared only in one project | Inspect effective POM or individual Gradle subprojects |
| Tests pass but production fails | Dependency present in test scope but missing from runtime scope | Compare `testRuntimeClasspath` with `runtimeClasspath` |

**Practical rule:** diagnose against the actual classpath or deployed artifact. An IDE displaying one version does not guarantee the production JAR or Docker image runs that same version.

## 12. Version Management in Multi-Module Codebases

When an application spans multiple teams, version consistency should be enforced via build conventions rather than written guidelines alone.

### Maven Reactor

~~~text
shop-parent (dependencyManagement)
├── orders (parent = shop-parent)
├── inventory (parent = shop-parent)
├── shipping (parent = shop-parent)
└── application (parent = shop-parent)
~~~

The parent manages Boot/Modulith versions. Modules should not upgrade Modulith on independent schedules if they are ultimately packaged into **one** application. If another library uses Spring Modulith APIs and is published separately, clearly document its supported versions.

### Gradle Multi-Project

~~~text
settings.gradle
build-logic/                 # convention plugins
orders/
inventory/
shipping/
application/
~~~

Use a convention plugin in `build-logic` or deliberate shared configuration to apply the same BOM to all subprojects that need it. A Gradle version catalog (`libs.versions.toml`) can store the Boot plugin and Modulith BOM versions, but **a version catalog does not apply a platform automatically**; each project must still declare the appropriate dependencies/conventions.

### Domain Event Versions

An event name like `OrderPlaced` represents a business data type, not a library version. With in-JVM Spring application events, producer and consumer are usually deployed in the same artifact. With a persistent registry or broker, however, **payloads can outlive multiple deployments**; changing fields or serializers can break deserialization of older events.

Recommended practices:

1. Keep event IDs and contracts stable within a compatibility window.
2. For breaking changes, introduce `OrderPlacedV2` or an explicit schema version.
3. Test deserialization of outstanding publications from the previous version.
4. Remove old consumers/serializers only after legacy data has been processed or migrated.
5. Never use the Spring Modulith library version as your domain event version.

## 13. Controlled Upgrade Workflow

Suppose an application currently runs Spring Boot 3.5 and Spring Modulith 1.4 and needs to evaluate upgrading to Boot 4.2 and Modulith 2.2.

~~~mermaid
flowchart TD
    A[Inventory Boot/Modulith/JDK and dependencies] --> B[Read compatibility + release notes]
    B --> C[Select target release train and BOM]
    C --> D[Update BOM / plugin versions]
    D --> E[Resolve dependency tree]
    E --> F[Compile + tests + ApplicationModules.verify]
    F --> G[Compare module docs/graph]
    G --> H[Test events/registry/serialization]
    H --> I[Deploy staging with real backend]
    I --> J[Actuator + metrics + tracing + listener tests]
    J --> K{Meets acceptance criteria?}
    K -- Yes --> L[Release per standard process]
    K -- No --> M[Investigate, fix, re-verify]
~~~

### Recommended Sequence

**Step 1 — Inventory current state.** Record the running JDK, Boot, Modulith, Gradle/Maven, Micrometer, event registry implementation, database schema, and release versions. Save the dependency tree and artifact/image digest as a baseline.

**Step 2 — Assess compatibility.** Read release notes for intermediate versions and versioned documentation. For a Boot major upgrade, check Spring Framework, Jakarta APIs, Jackson, and auto-configuration changes. For Modulith, pay attention to module detection, docs, events, metrics, and transaction completion.

**Step 3 — Make controlled changes.** Update only the Boot + Modulith version pair and required API migrations, minimizing library overrides. Avoid mixing unrelated business refactors into the same change when unnecessary.

**Step 4 — Inspect the build graph.** Check Maven effective POM / Gradle dependencyInsight. Every Modulith artifact on runtime/test classpaths must align, with no 1.x artifacts mixed alongside 2.x.

**Step 5 — Run architecture checks.** Run `ApplicationModules.verify()`, module tests, and documentation generation. Diff the module graph/canvas to catch unexpected dependencies caused by refactors or detection changes.

**Step 6 — Test events.** Test publishing events inside transactions, rollbacks, async handling, retries, and restarts with outstanding publications. Verify schema, serializer, completion, and idempotency.

**Step 7 — Verify observability.** Inspect `/actuator/modulith`, check event metrics, trace module interactions, test context propagation across executors, and confirm real data reaches OTLP/Prometheus backends.

**Step 8 — Release.** Deploy the exact artifact tested on staging; retain the release report, rollback plan, and note whether any irreversible data migrations are involved.

## 14. A Verification Test Suite from the Modulith Perspective

A minimal verification suite covers three facets:

### Architecture

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {

    @Test
    void moduleBoundariesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

### Documentation

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class DocumentationTests {

    @Test
    void generateModuleDocs() {
        new Documenter(ApplicationModules.of(ShopApplication.class))
            .writeDocumentation();
    }
}
~~~

### Operations

- Start the application with the selected versions on staging.
- Confirm `/actuator/modulith` displays modules and dependencies matching the generated documentation, if the endpoint is enabled.
- Send a request that publishes `OrderPlaced`, correlating `eventId` between publisher and listener.
- Confirm logs, event metrics, and the trace backend receive signals, noting that async contexts may produce separate traces.
- If using a registry, verify publications are marked completed after processing, listener errors are not marked successful, and retries do not duplicate side effects.

The two Java tests above use an illustrative `ShopApplication`; they require a real project, JUnit, and matching dependencies. They are examples to add to your project, not a standalone runnable Java project.

## 15. Hands-On BOM Selection Exercise

**Scenario:** a development team owns an order application with `orders`, `payments`, and `shipping` modules. The application must generate module graph documentation in CI, expose the Modulith Actuator in staging, record event metrics, and export traces via OTLP.

### Part A — Configuration

Create **two independent configurations** to compare on an experimental branch:

- A Maven setup with the Spring Boot parent and imported Modulith BOM.
- A Gradle setup using native platforms or the dependency-management plugin.

Declare the core starter, Insight runtime, test starter, and docs test dependency. If using an event registry, choose JDBC or JPA as appropriate and add the dependency. Run the dependency tree to verify selected versions.

### Part B — Intentional Version Mismatch

Simulate a build configuring `spring-modulith-docs` from a different release train than core. Inspect `dependencyInsight`/tree before running tests, then fix it with a unified BOM. The goal is to learn **how to detect and explain** version drift without waiting for a runtime failure.

### Part C — Capability Verification

Generate the graph, run module verification, and inspect the Modulith Actuator. Emit an asynchronous event, inspect publication metrics, and check traces after the listener runs. Test with and without context propagation to understand why one event can appear across multiple traces.

### Part D — Upgrade Assessment

Read the Spring Modulith 2.2 release notes and describe the impact of default completion inside the listener transaction, failed/abandoned statuses, schema/serializer versions, and retry policies. Propose a test matrix before promoting the artifact to production.

### Completion Checklist

- [ ] Clearly identified compatible Spring Boot and Spring Modulith release trains.
- [ ] Single source of truth for the Modulith BOM version across the entire application.
- [ ] Compile/runtime/test/docs dependencies declared with appropriate scopes.
- [ ] Runtime and test dependency trees show unified Modulith versions.
- [ ] No manual overrides of Micrometer/Spring Framework versions without justification and compatibility tests.
- [ ] `ApplicationModules.verify()` passes, and module documentation is generated and diffable.
- [ ] Actuator/module graph verified on a deployed instance.
- [ ] Metrics and traces verified in an actual observability backend.
- [ ] If using a registry, transaction completion/retry/serialization verified against the target release.
- [ ] Test results, artifact digest, versions, and rollback plan documented.

## 16. References and Ongoing Version Verification

The official resources below should be checked **again at upgrade time**, as release trains and artifacts evolve:

1. [Spring Modulith – Reference Documentation](https://docs.spring.io/spring-modulith/reference/): BOM, artifact catalog, and official versions.
2. [Spring Modulith – Spring Boot Compatibility & Appendix](https://docs.spring.io/spring-modulith/reference/appendix.html): compatibility matrix and versioned configuration properties.
3. [Spring Modulith – Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Insight starter, Actuator, module spans, and event metrics.
4. [Spring Modulith – Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html): Documenter, module graph, and Application Module Canvas.
5. [Spring Boot – Dependency Management](https://docs.spring.io/spring-boot/gradle-plugin/managing-dependencies.html): dependency-management plugin and Gradle native BOM.
6. [Spring Modulith 2.2 GA – Release announcement (2026-11-19)](https://spring.io/blog/2026/11/19/spring-modulith-2-2-ga-2-1-3-and-2-0-10-released/): completion changes, publication statuses, and platform baseline.

**Expected outcome:** the development team manages Spring Boot, Spring Modulith, and observability libraries as one compatible suite; the module graph, Actuator, event metrics, tracing, and publication registry continue functioning properly after upgrades, with every change backed by dependency trees and real-environment testing.
