# Dependency Management with Spring Boot and Gradle

> **Goal:** set up a reproducible Spring Data Cassandra project, use the right library versions aligned with Spring Boot, understand the difference between plugins, starters, BOMs, and the Cassandra driver, and know how to verify and upgrade dependencies safely.

## 1. The Problem: Connecting to Cassandra Requires Multiple Libraries, but Versions Should Not Be Managed Manually One by One

An application using Spring Data Cassandra typically needs at the same time:

- **Spring Boot** for application configuration and bean lifecycle.
- **Spring Data Cassandra** for entity mapping, `CassandraRepository`, `CassandraTemplate`, and query abstractions.
- **Java driver for Apache Cassandra** to connect to the cluster, send CQL, manage sessions, retries, and paging state.
- **Gradle** to download libraries, compile, run tests, package, and create a reproducible build structure.

These components depend on one another. For example, the Spring Data Cassandra version must be compatible with the chosen Spring Framework generation and Java driver. If you manually hardcode individual library versions without a unified rule, the project can easily hit `NoSuchMethodError`, `ClassNotFoundException`, bean initialization failures, or behavioral differences between developer machines and CI.

Spring Boot solves most of **choosing compatible versions** through *dependency management*. Gradle is responsible for **declaring, resolving, and reproducing** those dependencies. Apache Cassandra server is an independent infrastructure component: server version compatibility with the driver must also be checked, but **it is not installed as a Java library of the application**.

In this guide, we build a service that reads device event history:

~~~text
Spring Boot Application
  ├── Spring Data Cassandra
  │     ├── Entity mapping
  │     ├── CassandraRepository
  │     └── CassandraTemplate
  └── Cassandra Java driver
        └── connects over CQL protocol
                ↓
          Apache Cassandra Cluster
~~~

The ultimate goal is a project with clean, consistent, and verifiable dependency declarations: the application knows how to look up partition keys to read events by device/day, while Gradle ensures the Java components are resolved at the right versions.

## 2. Distinguishing Plugin, Starter, BOM, Driver, and Server

| Component | Role | How It Is Managed |
| --- | --- | --- |
| Gradle Wrapper | Pins how to launch a chosen Gradle version for the project | Files `gradlew`, `gradlew.bat`, `gradle/wrapper/*` managed alongside source code |
| `org.springframework.boot` plugin | Integrates Boot builds, `bootRun`, and executable jar packaging | Pin the **plugin** version in `plugins` |
| `io.spring.dependency-management` plugin | Applies dependency version management rules from a BOM | Pin the plugin version, working alongside the Boot plugin |
| Spring Boot BOM | Curated list of library versions managed by a Boot release | Imported via the plugin or Gradle's `platform(...)` |
| `spring-boot-starter-data-cassandra` | Dependency bundle for Spring Data Cassandra apps | Declare the starter **without specifying a version** when using the Boot BOM |
| `spring-data-cassandra` | Entity mapping, repositories, `CassandraTemplate` | Typically pulled in by the starter; avoid pinning a separate version |
| Cassandra Java driver | `CqlSession`, CQL statements, pooling, paging, topology | Typically a transitive dependency managed by the BOM |
| Cassandra server | Storage, replication, partitions, consistency | Runs separately in a container, VM, or managed service; configured via `spring.cassandra.*` |

A very important point: **having the Spring Boot Gradle plugin does not automatically mean every Java dependency receives a managed version**. In the model below, we explicitly use the `io.spring.dependency-management` plugin. Another option is using Gradle's native BOM support (`platform`); both approaches are presented separately in section 5.

### The Nature of a Starter

The declaration:

~~~groovy
implementation 'org.springframework.boot:spring-boot-starter-data-cassandra'
~~~

pulls in the suite of libraries serving Spring Data Cassandra, including the necessary Spring Data and driver components according to the chosen Boot version's dependency graph. You do not need to manually add `spring-data-cassandra` and `java-driver-core` just to use repositories or templates.

What does **not** happen when adding the starter: Gradle does not install Cassandra server; Cassandra does not automatically create a production keyspace; Gradle does not determine partition keys for queries. Those are responsibilities of infrastructure and data modeling.

## 3. Prerequisites Before Creating the Project

For the example using **Spring Boot 3.5.0** and **Java 17**, you need:

1. JDK 17 (or a JDK within the range supported by the Boot version in use).
2. A Gradle Wrapper compatible with the chosen Spring Boot and JDK versions.
3. Access to a Maven repository containing the dependencies, typically Maven Central.
4. A compatible Cassandra instance for testing connections, running separately at `127.0.0.1:9042` or in a development environment.

**The version `3.5.0` is pinned solely to keep the examples below consistent, and should not be taken as the latest version at the time you read this.** Real projects should check release notes and Spring Boot/Gradle/JDK compatibility tables, choose an organizationally supported version, and pin and test it. Do not use `+` or `latest.release` for the Boot version on a release branch.

Verify the environment using the project wrapper:

~~~bash
java -version
./gradlew --version
~~~

On Windows PowerShell:

~~~powershell
java -version
.\gradlew.bat --version
~~~

`JAVA_HOME` and the Gradle JVM must point to a compatible JDK. The Gradle Java toolchain in the next section controls the JDK used to compile the application, but **cannot make an incompatible Gradle/JDK pair run itself**. Check JDK requirements to run Gradle separately from toolchain requirements to compile.

## 4. Setting Up a Project with Gradle Groovy DSL

Create the project with `settings.gradle`:

~~~groovy
rootProject.name = 'cassandra-device-events'
~~~

Define a minimal `build.gradle`, using Maven Central, a pinned Boot version, the Cassandra starter, and JUnit:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.5.0'
    id 'io.spring.dependency-management' version '1.1.7'
}

group = 'com.example'
version = '0.0.1-SNAPSHOT'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-cassandra'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test') {
    useJUnitPlatform()
}
~~~

This is a sufficient baseline example for developing a Spring Boot application using Cassandra; no version needs to be placed on the two starter lines. The plugin version `1.1.7` is also a concrete **example** value and must be checked for compatibility with the project's chosen Boot version during upgrades.

Meaning of each block:

- `plugins` defines Java build capabilities, Boot integration, and BOM-based version management.
- `java.toolchain` specifies Java 17 for compilation and corresponding tasks, reducing differences between developer machines and CI.
- `repositories` defines the source for downloading Maven artifacts. An enterprise system may use an internal artifact proxy; in that case, the organization configures the appropriate repository in build/settings.
- `implementation` holds libraries used when running the application; `testImplementation` is only for compiling/running tests; `testRuntimeOnly` is only needed when executing tests.
- `tasks.named('test')` enables JUnit Platform for JUnit 5 tests.

### Illustrative Project Directory Structure

~~~text
cassandra-device-events/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
└── src/
    ├── main/
    │   ├── java/com/example/telemetry/...
    │   └── resources/application.yml
    └── test/java/com/example/telemetry/...
~~~

The Gradle Wrapper ensures team members and CI run the same Gradle version without requiring every machine to pick its own version. You should commit wrapper scripts, the wrapper JAR, and `gradle-wrapper.properties` from a verified origin, while controlling how wrapper upgrades happen.

## 5. Kotlin DSL and Importing the BOM with Native Gradle

If using Kotlin DSL, the same configuration can be written in `build.gradle.kts`:

~~~kotlin
plugins {
    java
    id("org.springframework.boot") version "3.5.0"
    id("io.spring.dependency-management") version "1.1.7"
}

group = "com.example"
version = "0.0.1-SNAPSHOT"

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-cassandra")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test> {
    useJUnitPlatform()
}
~~~

Groovy DSL and Kotlin DSL express the same idea: a single Boot version manages the related dependency set. Choose one consistent DSL style for the project for easier maintenance.

### Alternative Option: Not Using the dependency-management Plugin

Gradle has native BOM support via `platform(...)`. The following example is **an independent alternative** to the `build.gradle` above:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.5.0'
}

group = 'com.example'
version = '0.0.1-SNAPSHOT'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation platform('org.springframework.boot:spring-boot-dependencies:3.5.0')
    testImplementation platform('org.springframework.boot:spring-boot-dependencies:3.5.0')

    implementation 'org.springframework.boot:spring-boot-starter-data-cassandra'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test') {
    useJUnitPlatform()
}
~~~

Here you need to import the BOM into the configurations that use it; the BOM version must **match** the Boot plugin version. This is a transparent way to use Gradle platforms, though when using multiple custom configurations you must explicitly apply the appropriate version rules to them.

**Choose one dependency version management strategy** per project: either through `io.spring.dependency-management` or intentionally using Gradle BOM/`platform`. Avoid accidentally importing overlapping BOMs or specifying arbitrary versions for the same library group.

## 6. Why Not Pin Spring Data and Driver Versions Separately?

Suppose a developer adds to `build.gradle`:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-cassandra'

    // Illustrates a configuration that requires evaluation, do not copy into your project:
    implementation 'org.springframework.data:spring-data-cassandra:4.0.0'
    implementation 'com.datastax.oss:java-driver-core:4.13.0'
}
~~~

This snippet can break the compatibility matrix chosen by Boot: transitive dependencies may pull in different versions, while some Spring Data or driver APIs have changed. Gradle has version conflict resolution rules; the final result **does not necessarily match the assumptions of the person who just added the dependency lines**.

Common reasons beginners manually add the driver:

- Wanting to use `CqlSession` to run CQL.
- Wanting to configure paging or consistency.
- Seeing the driver in code without seeing a direct dependency declaration.

With the Cassandra starter, the Java driver is already in the dependency graph; inspect the concrete setup with `dependencyInsight` before adding any direct dependency.

If you genuinely need a feature only available in a newer driver version, clarify:

1. What feature is needed, and does the version currently managed by Boot already support it?
2. Is Spring Data Cassandra compatible with that driver version?
3. Can **Spring Boot** be upgraded to a version that supports it instead of overriding a single artifact?
4. If an override is unavoidable, which APIs/integration tests must verify it, and when can the override be removed?

An intentional override requires documenting the decision and testing real Cassandra connectivity. Do not alter a version just to silence a dependency scanner alert without checking the entire compatibility chain and security risks.

## 7. Runtime Application Configuration vs. Build Dependencies

After declaring dependencies, the application needs **cluster connection points** configured, not a new dependency added. Example `src/main/resources/application.yml` for local Cassandra:

~~~yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: datacenter1
    keyspace-name: telemetry
    schema-action: none
~~~

`local-datacenter` must match the datacenter name reported by the cluster; this example only uses `datacenter1` when the actual Cassandra environment has that datacenter. `schema-action: none` means the application will not automatically modify the schema at startup; create keyspaces and tables through the system's CQL/migration workflow.

With the starter and proper configuration in place, Spring Boot auto-configures `CqlSession` and supporting components like `CassandraTemplate`, and scans for repositories within the package scan scope. An example repository:

~~~java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface DeviceEventRepository
        extends CassandraRepository<DeviceEvent, DeviceEventKey> {
}
~~~

Here `DeviceEvent` is an entity annotated with `@Table`, and `DeviceEventKey` is a composite key mapped using `@PrimaryKeyClass` and `@PrimaryKeyColumn`. For time-series event tables, the partition key typically consists of device and date bucket, and the clustering key contains time; how keys are chosen is determined by **query patterns**, not by Gradle.

You can inject the template directly:

~~~java
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.stereotype.Service;

@Service
public class EventReader {
    private final CassandraTemplate template;

    public EventReader(CassandraTemplate template) {
        this.template = template;
    }
}
~~~

Both repositories and templates use the corresponding connection configuration and driver. If you want to write CQL directly, you can inject the `CqlSession` provided by the starter; use bound parameters/prepared statements for dynamic values and only read/write appropriate partition keys.

### Identifying Build Errors vs. Runtime Errors

A project that compiles successfully is not guaranteed to connect to Cassandra. Distinguish between them:

| Error | Layer Where It Occurs | Where to Check |
| --- | --- | --- |
| `Could not resolve ...` | Gradle dependency resolution | Repository, network/proxy, artifact/version, cache |
| `package ... does not exist` | Compile classpath | Whether the starter was added to the right module/configuration |
| `NoSuchMethodError` on startup | Runtime classpath | Library conflicts, version overrides, multiple BOMs |
| `AllNodesFailedException` or unable to connect | Driver/runtime | Host, port, cluster readiness, datacenter, TLS/auth, routing |
| `InvalidQueryException: Keyspace ... does not exist` | Cassandra schema | Create the keyspace and configure the right keyspace name |
| Query timeout despite building cleanly | Data/query design and operations | Partition key, number of partitions scanned, consistency, paging, load and network |

Adding the `spring-data-cassandra` dependency again will not resolve port, datacenter, or missing keyspace errors. Similarly, editing connection YAML configuration will not fix a classpath with wrong versions.

## 8. Inspecting the Dependency Graph with Gradle

After modifying `build.gradle`, use the Wrapper to see the actual resolved versions:

**Linux/macOS:**

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-data-cassandra --configuration runtimeClasspath
./gradlew dependencyInsight --dependency java-driver-core --configuration runtimeClasspath
./gradlew compileJava
./gradlew test
~~~

**Windows PowerShell:**

~~~powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency spring-data-cassandra --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency java-driver-core --configuration runtimeClasspath
.\gradlew.bat compileJava
.\gradlew.bat test
~~~

These are **reference commands for learners to practice on their own**; no running Cassandra server is needed just to inspect the dependency graph and compile sources that do not require a connection. However, integration tests may need a running cluster or Testcontainers.

In the `dependencies` output, pay attention to:

- Is `spring-boot-starter-data-cassandra` actually present in `runtimeClasspath`?
- Do Spring Data Cassandra and the driver appear because the starter pulled them in or because of a directly added dependency?
- Is any version line upgraded/selected differently from the originally requested version?
- Does another dependency bring in an incompatible driver or Spring Framework version?
- Is there a case where a dependency was added, yet the actual artifact was excluded by an `exclude` or dependency constraint?

`dependencyInsight` explains **why** an artifact is present and which rule selected its version. If you see two competing requested versions, examine the *resolved* result and dependency paths instead of only reading individual `implementation` lines.

### Example of Reading a Version Conflict

Suppose the design expects driver A, but `runtimeClasspath` picks version B because another library requires it. Do not conclude "Gradle is broken" just because B differs from A: Gradle selects versions based on constraints and metadata. Trace the path pulling B in, verify whether it falls within the supported range of Boot/Spring Data, and then fix the root dependency or upgrade the entire managed set.

The `--refresh-dependencies` flag can ask Gradle to re-verify cached metadata/artifacts when cache corruption is genuinely suspected. It does **not** fix version conflicts or project architecture, and should not be the default reaction every time a build fails.

## 9. Testing Dependencies: Mocks vs. Real Cassandra

There are two types of tests with different goals:

**Unit tests/service tests** verify business logic, mapping data into repository requests, or UTC bucket calculation logic. They can usually use mock repositories and `spring-boot-starter-test` without a Cassandra server.

**Integration tests** verify the Spring context, entity mapping, primary keys, CQL, consistency/paging, and real driver interactions. This type requires a real Cassandra instance or a Cassandra container; mocks cannot verify schemas and distributed characteristics.

When using Testcontainers, you can add separately to `dependencies`:

~~~groovy
dependencies {
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:cassandra'
}
~~~

The lines above assume a Spring Boot/Testcontainers set **with compatible versions managed by the BOM**; inspect the dependency graph to confirm the artifacts and APIs of the version in use. Containers require Docker or a supported container runtime in the test environment. Define the schema with an appropriate init script/migration before querying; merely starting the container does not prove tables have been created.

If you choose `@ServiceConnection`, Spring Boot Testcontainers can automatically obtain connection details from a supported container, helping avoid hardcoding host and mapped port. However, container/JUnit declarations and Testcontainers modules vary across major generations, so follow documentation specific to your Boot version. Do not copy examples from a different Testcontainers generation while ignoring the dependency graph.

A useful integration test for a Spring Data Cassandra module should verify:

1. Writing an entity to a table with `PRIMARY KEY ((device_id, event_day), event_time, event_id)` and reading back the exact row.
2. Querying the repository within a partition in descending timestamp order.
3. Paginating further using `CassandraPageRequest`/paging state, avoiding offsets.
4. Handling two events with the same millisecond but different `event_id` values.
5. Write failures or incomplete reads under the chosen consistency configuration, if the test cluster allows simulating that scenario.

These tests verify that dependencies, mapping, and infrastructure work together properly in reality, not just that the Spring context starts up.

## 10. Adding Optional Dependencies Based on Actual Needs

Do not add every starter "just to be complete." Each dependency increases classpath size, build time, upgrade surface area, and may activate new auto-configuration.

| Need | Common Dependency | When to Add |
| --- | --- | --- |
| Synchronous Spring Data Cassandra | `spring-boot-starter-data-cassandra` | App uses standard repository/template |
| Reactive Spring Data Cassandra | `spring-boot-starter-data-cassandra-reactive` | Reactive flows and Reactive Cassandra APIs are intentionally chosen |
| Servlet/MVC REST API | `spring-boot-starter-web` | App genuinely needs an MVC-style HTTP API |
| Reactive REST API | `spring-boot-starter-webflux` | App follows a reactive web architecture |
| Metrics and health endpoints | `spring-boot-starter-actuator` | Need to observe service and connection health |
| Container-based testing | `spring-boot-testcontainers` and Testcontainers Cassandra module | Need integration tests with real Cassandra |

Reactive Cassandra does not automatically turn a synchronous `CassandraRepository` into a non-blocking one. If switching to reactive, look at `ReactiveCassandraRepository`/`ReactiveCassandraTemplate` and end-to-end data flows. Including both synchronous and reactive starters simultaneously can be valid in certain architectures, but document the clear reason and test how beans are configured.

For multi-subproject Gradle builds, establish a unified version/repository policy at the build root, and let each subproject declare only the starters it actually uses. Avoid having each module specify a different Spring Data version.

## 11. Connections, Configuration, and Dependencies Across Environments

Projects typically have **local, test, staging, and production**. Java build dependencies should stay stable; environment differences are handled mainly through configuration and secret management.

Example:

~~~yaml
# application-local.yml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: datacenter1
    keyspace-name: telemetry
    schema-action: none
~~~

~~~yaml
# application-prod.yml (skeleton only, do not store real secrets)
spring:
  cassandra:
    contact-points: cassandra-node.internal
    port: 9042
    local-datacenter: dc-production
    keyspace-name: telemetry
    schema-action: none
~~~

Use a secret management system or environment variables for usernames/passwords, TLS trust material, and sensitive information. Do not commit passwords into `application-prod.yml`. Driver configuration property names can change across Boot versions; when upgrading Boot, cross-check *configuration metadata* and release notes rather than guessing property names.

Two easily confused points:

- Changing `contact-points` or `keyspace-name` does **not** require a different Gradle dependency version.
- Upgrading Cassandra server **may** require checking the driver/protocol, yet should still be evaluated via compatibility matrices and integration tests before changing dependencies.

If Cassandra uses multi-datacenter replication, consistency levels such as `LOCAL_ONE` and `LOCAL_QUORUM` must be set intentionally per query. The BOM does not decide consistency for the application. The library only provides the API to configure that choice; the right answer depends on SLAs, replication factor, and tolerance for stale reads.

## 12. Reproducible Builds and Controlling Transitive Dependencies

The BOM pins many versions, but **reproducible builds** also involve repositories, the wrapper, dependency overrides, artifact publishing, and dependency locking.

Useful practices:

**Pin the wrapper and toolchain.** Commit Wrapper files generated from a trusted source; have CI use the wrapper with a pinned JDK instead of a global Gradle installation on the build agent.

**Avoid dynamic versions.** Syntax such as `1.+`, `latest.integration`, or unintended `SNAPSHOT` dependencies causes build results to vary over time. `0.0.1-SNAPSHOT` in the example is the **application's own version**, not a production dependency to resolve.

**Control repositories.** Use only repositories that are necessary and approved by the organization. With internal artifact proxies, clearly define upstream sources and retention policies to prevent silently swapping artifacts when another repo takes precedence.

**Consider dependency locking when needed.** Gradle supports writing version resolution results into lockfiles to reduce surprises when the dependency graph shifts. Groovy DSL example:

~~~groovy
dependencyLocking {
    lockAllConfigurations()
}
~~~

Dependency locks should be generated/updated through a reviewed process during upgrades. A lockfile does not replace a BOM: the BOM provides managed versions, while the lockfile records the **resolved** versions in locked configurations. Do not enable locking and then forget to update lockfiles when adjusting dependencies.

**Supply chain security.** Verify plugin and library sources, track CVEs/security advisories, use dependency verification/checksums when organizational policy requires it, and distinguish vulnerabilities in build tools, runtime libraries, and Cassandra server. Remediate with verified changes rather than force-upgrading only the driver and skewing the entire library stack.

## 13. Upgrading Spring Boot Without Breaking Spring Data Cassandra

A controlled upgrade process should follow this order:

1. **Read the scope of changes.** Select a supported target Boot version; review release notes, Spring Data changes, Gradle/JDK requirements, Java driver changes, and property deprecations.
2. **Record the baseline.** Note the Boot plugin version, Gradle Wrapper, JDK, `runtimeClasspath`, Cassandra server version, and current test results.
3. **Bump versions at the single source of truth.** If using `io.spring.dependency-management`, update the Boot plugin and inspect the new BOM; if using Gradle `platform`, update both the Boot plugin and the BOM coordinates to the same version.
4. **Review overrides.** Remove overrides that are no longer needed; inspect excluded artifacts or manually set version constraints.
5. **Re-resolve the graph.** Run `dependencies` and `dependencyInsight` to verify Spring Data Cassandra, the driver, and test libraries.
6. **Build and test.** Run compilation, unit tests, and integration tests against the Cassandra server version actually used in operations. Verify queries, paging state, consistency, and driver connection settings.
7. **Canary/rollout.** Monitor error rates, p95/p99 latency, connection counts, timeouts, and resources. If issues arise, roll back both artifacts and related config.

Avoid upgrading Cassandra server, Boot, driver overrides, and the Gradle Wrapper all at once unless strictly necessary: it makes root-causing failures difficult. Under urgent security demands, the team may move faster, but must still check the classpath and a critical set of smoke/integration tests.

### Common Post-Upgrade Symptoms Table

| Symptom | Common Root Cause | How to Address |
| --- | --- | --- |
| Gradle will not run with current JDK | Gradle/JDK incompatibility | Check wrapper requirements and runtime JDK |
| Missing method in Spring library | Spring Framework/Spring Data version overridden | Clean up manual versions, inspect `dependencyInsight` |
| Old driver import code fails to compile | Java driver API/package changes | Check API of the driver currently managed by Boot |
| Connection fails after upgrade | Driver settings, TLS, protocol, datacenter | Check config/migration guides and real connectivity |
| Repository returns wrong page type | Paging/repository API differences | Review release notes, test pagination, use appropriate `CassandraPageRequest` |
| Build passes locally but fails on CI | Different Gradle/JDK, repository, or lockfile | Use wrapper/toolchain, verify CI dependency resolution |

## 14. Hands-On Practice: Adding and Verifying Dependencies from Scratch

Suppose the team is building a screen for the "50 latest events by device and UTC day." Follow this hands-on checklist:

### Step 1: Initialize the Build

Create `settings.gradle` and `build.gradle` as in section 4; pick a supported version set; do not add separate versions for Spring Data Cassandra or the Java driver.

### Step 2: Inspect the Dependency Graph Before Writing Entities

~~~bash
./gradlew dependencyInsight --dependency spring-data-cassandra --configuration runtimeClasspath
./gradlew dependencyInsight --dependency java-driver-core --configuration runtimeClasspath
~~~

Record the artifacts and resolved versions. If the expected dependencies do not appear, check the starter and `runtimeClasspath` configuration instead of adding random libraries.

### Step 3: Create the Cassandra Schema Driven by Queries

For a local demo, a simplified example:

~~~sql
CREATE KEYSPACE IF NOT EXISTS telemetry
WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};

CREATE TABLE IF NOT EXISTS telemetry.device_events (
    device_id  uuid,
    event_day  date,
    event_time timestamp,
    event_id   uuid,
    kind       text,
    payload    text,
    PRIMARY KEY ((device_id, event_day), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id ASC);
~~~

`SimpleStrategy` and RF=1 are only suitable for a single-node learning environment; production typically requires `NetworkTopologyStrategy` with an RF based on topology and fault-tolerance targets. A UTC day serves as a bucket to avoid unbounded partitions. Timeline queries must supply both `device_id` and `event_day`, for example:

~~~sql
SELECT event_time, event_id, kind, payload
FROM telemetry.device_events
WHERE device_id = 22222222-2222-4222-8222-222222222222
  AND event_day = '2026-11-25'
LIMIT 50;
~~~

The BOM has nothing to do with how fast or slow Cassandra executes this CQL; performance depends on partitioning, clustering, data distribution, and actual workload.

### Step 4: Configure Connection, Build, and Smoke Test

Place `application.yml` from section 7, verify the datacenter/keyspace name, then run:

~~~bash
./gradlew compileJava
./gradlew test
./gradlew bootRun
~~~

The application might start even when Cassandra is not yet ready depending on configuration and initialized beans, but actual connection/query operations will fail if the cluster is unreachable. For a meaningful smoke test, execute a repository or `CassandraTemplate` query on a sample partition and inspect the result rather than just seeing a "Started" log line.

### Step 5: Test a Dependency Change and Explain Its Impact

Suppose someone proposes adding `com.datastax.oss:java-driver-core` with a pinned version. Before accepting, answer: has the starter already pulled in the driver, what version is resolved, why is an override needed, and which tests prove Spring Data Cassandra is compatible? From there, propose upgrading Boot or keeping the default BOM when there is no valid requirement.

## 15. Self-Assessment Exercises

**Exercise A — Version Diagnosis.** A project uses Boot plugin 3.5.0, an unversioned Cassandra starter, and `spring-data-cassandra` pinned separately to an older version. Explain why this is risky, which command finds the actual resolved version, and the minimal fix.

**Exercise B — Reading the Classpath.** `compileJava` succeeds, but `bootRun` throws a `NoSuchMethodError` related to the Java driver. Show how to use `dependencyInsight --configuration runtimeClasspath` to trace the dependency path and why you should not randomly change `spring.cassandra.contact-points`.

**Exercise C — Reproducible Builds.** The dev team uses a global Gradle install on each machine, one dependency uses `1.+`, and local tests behave differently from CI. Write a minimal proposal covering the Gradle Wrapper, Java toolchain, version pinning/BOM, and how to control dynamic dependencies.

**Exercise D — Testing Cassandra.** Write a test plan distinguishing unit tests from integration tests. Explain why a mock repository can verify UTC day-bucketing logic but cannot prove that the CQL partition key, Cassandra sorting, or paging state work properly.

**Exercise E — Safe Upgrades.** When needing to upgrade Spring Boot, list all components that must be cross-checked: Gradle Wrapper, JDK, Spring Data Cassandra, Java driver, Cassandra server, Testcontainers, and configuration. Choose at least three checks to run before rollout.

**You pass when** you can write a standard build configuration with one clear source of version management, explain dependency paths, read resolved versions using Gradle, distinguish build errors from Cassandra connection errors, and put together a reproducible test/upgrade plan.

## References

- [Spring Boot — Gradle Plugin](https://docs.spring.io/spring-boot/gradle-plugin/index.html): plugin configuration, packaging, and using dependency management.
- [Spring Boot — Dependency Versions](https://docs.spring.io/spring-boot/appendix/dependency-versions/index.html): library versions managed by Spring Boot.
- [Spring Boot — Cassandra](https://docs.spring.io/spring-boot/reference/data/nosql.html): starter and Cassandra connection properties.
- [Spring Data Cassandra — Reference](https://docs.spring.io/spring-data/cassandra/reference/): repositories, `CassandraTemplate`, mapping, and queries.
- [Gradle — Dependency Management](https://docs.gradle.org/current/userguide/dependency_management.html): BOM/platform, dependency resolution, and constraints.
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): workflow for generating and updating lockfiles.
- [Gradle — Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): running builds with a chosen Gradle version.
- [Testcontainers — Cassandra Module](https://java.testcontainers.org/modules/databases/cassandra/): integration testing with Cassandra containers.
