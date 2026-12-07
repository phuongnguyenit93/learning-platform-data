# Locking Versions and Verifying the Compatibility Matrix for JDK, Spring Boot, Micrometer, and Registries

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, Micrometer's instrumentation API is used together with Spring Boot Actuator and a specific registry such as Prometheus, OTLP, Datadog, or StatsD. These components have version relationships: Spring Boot is tested against a curated set of dependencies; a Micrometer registry depends on Micrometer core and may pull in a backend client; and the JDK must satisfy the requirements of both Spring Boot and every library in the dependency graph.

Therefore, locking versions is not just entering version numbers into a build file. You need to select a compatible release train, let the BOM manage dependencies within the same ecosystem, verify the actually resolved versions, check the JDK used for building and running, and test the exporter against the target backend. The compatibility matrix must reflect the project's verified versions, not just the directly declared ones.

## 1. View the Entire Compatibility Chain

A Spring Boot application using Micrometer typically has the following layers:

```mermaid
flowchart TD
    A[JDK: compiler and runtime] --> B[Spring Boot release]
    B --> C[Spring Framework and Boot BOM]
    C --> D[Micrometer core / observation]
    D --> E[Micrometer registry module]
    E --> F[Backend client / protocol]
    F --> G[Monitoring backend]
```

Each layer has its own constraints:

- **JDK:** must fall within the Java range supported by the Spring Boot release; registry libraries or third-party clients may require a higher version.
- **Spring Boot:** determines the Spring Framework baseline, auto-configuration, and the set of managed dependencies.
- **Micrometer core/observation:** provides the `MeterRegistry`, `Counter`, `Timer`, `Observation` APIs, and binders.
- **Registry module:** maps meters to the backend protocol and may depend on its own client.
- **Backend:** must properly understand the exposition format, temporality, histograms, and authentication used by the exporter.

A successful build only confirms partial compatibility. The application can still fail at startup because auto-configuration does not recognize the registry, or run without errors while the backend fails to ingest the metric format properly.

## 2. Specify Build JDK and Runtime JDK Separately

A project may use a newer JDK to run Gradle/Maven while compiling bytecode for a lower release. At least three values should be recorded explicitly:

1. **Build JDK:** the JVM running Gradle or Maven.
2. **Compile release:** the Java API and bytecode version that the compiler is allowed to emit.
3. **Runtime JDK:** the JVM in the environment running the application, typically a container image or host machine.

Example Gradle Kotlin DSL using a Java 21 toolchain:

```kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 21
}
```

Maven example:

```xml
<properties>
    <java.version>21</java.version>
    <maven.compiler.release>21</maven.compiler.release>
</properties>
```

`--release` or `maven.compiler.release` controls the Java language level, bytecode, and APIs permitted during compilation. It does not install a JDK and does not guarantee that the production container is running the matching version. Check `java -version`, `./gradlew -version`, `mvn -version`, and the JDK inside the deployment image.

## 3. Read the JDK Range from the Exact Spring Boot Release Documentation

Do not take Java requirements from the `current` documentation page and apply them to every Boot branch. Each release train has its own system requirements page. Record both the minimum and maximum Java versions announced as supported by that release, along with Spring Framework and build tool requirements.

Example snapshot of releases published in Spring Boot documentation as of 23-11-2026:

| Spring Boot release | Supported JDK per system requirements | Spring Framework baseline | Micrometer core/registry managed by Boot |
| --- | --- | --- | --- |
| 3.5.16 | Java 17 to Java 25 | 6.2.19+ | 1.15.12 |
| 4.0.10 | Java 17 to Java 27 | 7.0.11+ | 1.16.9 |
| 4.2.0 | Java 17 to Java 27 | 7.1.0+ | 1.18.0 |

This is a reference version snapshot, not a guaranteed compatibility matrix for every registry/client. Patch releases and supported JDK ranges change over time; open the system requirements and dependency coordinates pages for the exact patch version being chosen before locking the build. Exporter libraries or backend clients may impose a higher Java requirement than Boot.

## 4. Use the Spring Boot BOM as the Source for Managing Micrometer

Spring Boot publishes the `spring-boot-dependencies` BOM containing a curated set of versions selected and tested with that release. When using Actuator and a registry, let the BOM manage Micrometer core, observation, and registry modules unless there is a verified technical reason to override.

Maven example with Spring Boot parent:

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>4.2.0</version>
    <relativePath/>
</parent>

<properties>
    <java.version>21</java.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

Do not declare separate versions for `micrometer-core` or `micrometer-registry-prometheus`; the Boot BOM selects the versions corresponding to the chosen release. If the project does not inherit from `spring-boot-starter-parent`, you can import the `spring-boot-dependencies` BOM inside `dependencyManagement`.

## 5. Using the BOM in Gradle

There are two common approaches. With the `io.spring.dependency-management` plugin, the Spring Boot plugin automatically imports the BOM for the matching Boot version:

```kotlin
plugins {
    id("org.springframework.boot") version "4.2.0"
    id("io.spring.dependency-management") version "1.1.7"
}

dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

Or use Gradle native BOM support:

```kotlin
plugins {
    id("org.springframework.boot") version "4.2.0"
}

dependencies {
    implementation(platform("org.springframework.boot:spring-boot-dependencies:4.2.0"))
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

`platform(...)` introduces version constraints from the BOM into dependency resolution. `enforcedPlatform(...)` is stronger and forces versions in the BOM to win over other constraints; use it only when you deliberately want that policy. Do not add multiple BOMs with different Micrometer versions without understanding precedence order and the resulting resolution.

## 6. Micrometer Applications Without Spring Boot

For plain Java applications, Micrometer does not have the Spring Boot BOM to select versions. You can import the Micrometer BOM and let it manage core and registry modules:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>io.micrometer</groupId>
            <artifactId>micrometer-bom</artifactId>
            <version>1.18.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-core</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>
</dependencies>
```

The example uses BOM version 1.18.0 to illustrate how to lock versions; it does not mean every application should use this version. Choose a Micrometer release suitable for your actual JDK, registry client, and framework. If the application uses Spring Boot, prefer the Boot BOM as the primary management source instead of importing another Micrometer BOM with a different version.

## 7. Keep Micrometer Modules on the Same Release Train

The following artifacts belong to the same Micrometer ecosystem:

| Group | Typical artifacts | Role |
| --- | --- | --- |
| Core | `micrometer-core` | Meter API, registry abstraction, binders |
| Observation | `micrometer-observation` | Observation API and context |
| Registry | `micrometer-registry-prometheus`, `micrometer-registry-otlp`, `micrometer-registry-datadog` | Export to backends |
| Test | `micrometer-test`, `micrometer-observation-test` | Support for testing instrumentation/observation |
| Context propagation | `context-propagation` | Propagating context across supported execution boundaries |

Micrometer core, observation, and registry modules should normally resolve to the same version via the BOM. Micrometer Tracing has its own release train and versioning; do not assume tracing version numbers must match core. Use Boot's dependency management or Micrometer Tracing documentation to choose a compatible bridge.

## 8. Verify the Registry and Backend Client

Registry modules typically depend on a backend client or SDK. For example:

| Registry | Components to verify |
| --- | --- |
| `micrometer-registry-prometheus` | Prometheus Java client, exposition format, histograms, and scrape endpoint |
| `micrometer-registry-otlp` | OTLP exporter, HTTP/gRPC protocol, endpoint, and temporality |
| `micrometer-registry-datadog` | Datadog client/agent, API endpoint, API key, and step interval |
| `micrometer-registry-statsd` | StatsD transport, agent, UDP/TCP, and metric type mapping |
| `micrometer-registry-influx` | Influx client, server/API version, authentication, and precision |

Do not just check whether `micrometer-registry-*` has the same version as `micrometer-core`. Inspect the dependency graph to see which version of the client is actually resolved and whether the backend supports that protocol/format. Avoid pinning a transitive client directly just to silence a version warning without verifying registry compatibility.

## 9. Note Changes to the Prometheus Client Across Micrometer Releases

Prometheus illustrates how a registry can change dependencies and behavior even when the application-facing Micrometer API changes very little. Starting with Micrometer 1.13, the default Prometheus registry switched to Prometheus Java client 1.x; the `micrometer-registry-prometheus-simpleclient` artifact is provided for cases where client 0.x is still needed.

This affects framework auto-configuration. Micrometer's migration guide notes a concrete example: Spring Boot 3.2 manages Micrometer 1.12.x; manually overriding the registry to 1.13.0 can prevent Boot 3.2's Prometheus auto-configuration from working as expected. If you need to keep client 0.x during that period, use the corresponding simpleclient registry rather than forcing a registry module that does not match the release train.

When upgrading the Prometheus registry, check:

- Whether the registry artifact in use is `micrometer-registry-prometheus` or `micrometer-registry-prometheus-simpleclient`.
- The resolved Prometheus Java client and its major version.
- Whether auto-configuration creates `PrometheusMeterRegistry` properly.
- Whether the exposition endpoint produces a format supported by the current Prometheus server.
- Whether histograms, exemplars, and naming preserve existing dashboard/alert behavior.

## 10. Create Your Project's Own Compatibility Matrix

The project matrix should include both declared and resolved versions. A minimal template:

| Component | Project version/value | Verification source | Status |
| --- | --- | --- | --- |
| Build JDK | Example: Temurin 21 | `./gradlew -version` or `mvn -version` | Unverified |
| Compile release | Example: 21 | Gradle toolchain or `maven.compiler.release` | Unverified |
| Runtime JDK | Example: JRE 21 image | `java -version` in image | Unverified |
| Spring Boot | Exact patch version | Plugin/parent and BOM | Unverified |
| Spring Framework | Version managed by Boot BOM | Dependency tree | Unverified |
| Micrometer core | Actually resolved version | Dependency insight/tree | Unverified |
| Micrometer observation | Actually resolved version | Dependency insight/tree | Unverified |
| Registry module | Exact artifact and version | Runtime dependency graph | Unverified |
| Backend client | Resolved artifact and version | Transitive dependency graph | Unverified |
| Monitoring backend | Server version/protocol | Operations infrastructure | Unverified |

Never write `latest` into the matrix. Record full versions, including patch numbers or qualifiers such as `-M`, `-RC`, or `-SNAPSHOT` if present. Each row should indicate the verification source so future upgrades can repeat the check.

## 11. Inspect the Actual Dependency Graph

The version declared in a build file is not necessarily the version used. Transitive dependencies, BOMs, constraints, resolution strategies, or dependency locks can alter the outcome.

With Gradle:

```powershell
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency micrometer-core --configuration runtimeClasspath
./gradlew dependencyInsight --dependency micrometer-registry-prometheus --configuration runtimeClasspath
./gradlew dependencyInsight --dependency prometheus-metrics-core --configuration runtimeClasspath
```

With Maven:

```powershell
mvn dependency:tree -Dincludes=io.micrometer,io.prometheus
mvn help:effective-pom
```

Read the output to identify which dependency pulls in each version, which BOM manages it, whether any conflict was mediated, and whether any Micrometer artifact diverges from the release train. With Gradle, `dependencyInsight` shows why a version was selected. With Maven, `effective-pom` shows dependency management after inheriting the parent/importing BOMs.

## 12. Lock Dependencies for Reproducible Builds

After choosing the matrix, use the locking mechanism suited to your build tool:

- Maven: manage dependencies via parent/BOM; consider Maven Enforcer to check the JDK, dependency convergence, and version rules.
- Gradle: use dependency locking to record resolved versions; optionally use a version catalog to centralize plugin and dependency coordinates.
- Container: pin the base image by a specific version tag, or even better, an approved digest.
- CI: use the same JDK toolchain and build command as local environments; record the resolved dependency report as a verification artifact.

Gradle dependency locking can be enabled as follows:

```kotlin
dependencyLocking {
    lockAllConfigurations()
}
```

Then resolve the required configurations and generate/update the lock state according to the project's build process. The lock file is the output of version decisions; during an intentional upgrade, update the lock file alongside the BOM change and review the diff.

## 13. Version Pinning Patterns Prone to Conflicts

Avoid the following patterns without compatibility evidence:

```kotlin
dependencies {
    implementation("io.micrometer:micrometer-core:1.18.0")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus:1.15.12")
}
```

Two Micrometer modules from different release trains can cause `NoSuchMethodError`, `ClassNotFoundException`, or runtime failures when the registry calls an API that does not exist in core. A similar failure occurs when overriding only the registry while leaving observation/test modules on an older version.

Do not use `resolutionStrategy.force("io.micrometer:micrometer-core:...")` to mask conflicts without knowing which dependency requires another API. Do not import both the Boot BOM and a Micrometer BOM of a different version assuming import order does not matter. Do not pin transitive Prometheus/OTLP clients individually when the registry module already manages a compatible version.

If an override is unavoidable for a security fix or required feature, document the reason, affected modules, compatibility evidence, required tests, and target date to remove the override.

## 14. Step-by-Step Upgrade Process

A safe upgrade should make controlled changes:

1. **Capture baseline:** record the current JDK, Boot, Spring Framework, Micrometer, registry/client, backend, and dependency tree.
2. **Read release notes:** review breaking changes in Spring Boot, Micrometer, and the registry/client, paying special attention to Java baseline, auto-configuration, and exporter protocol.
3. **Select JDK:** confirm the build JDK, compile release, and runtime JDK fall within the supported range of the new release.
4. **Upgrade Spring Boot patch/minor:** let the Boot BOM update managed dependencies without adding separate Micrometer overrides yet.
5. **Resolve dependency graph:** verify that Micrometer core, observation, registry, and backend client resolve to compatible versions.
6. **Run tests:** unit tests, application context tests, exporter smoke tests, and backend/staging integration tests.
7. **Compare data:** verify metric names, tags, units, histogram buckets, counter semantics, and dashboards/alerts.
8. **Deploy canary:** monitor scrape errors, ingest errors, cardinality, and application resource usage.
9. **Lock versions:** update dependency locks, image digests, and the project matrix after verification.

When possible, do not change the JDK, Boot major version, Micrometer major version, and registry client major version in a single change. Separating changes makes it easier to pinpoint the root cause when compilation, startup, or export fails.

## 15. Verify Compatibility at Build, Startup, and Export

A matrix is only considered verified when checked across different layers:

| Verification layer | How to verify | Expected outcome |
| --- | --- | --- |
| Build JDK | `java -version`, `./gradlew -version`, `mvn -version` | Tools run on a supported JDK |
| Compile | Clean build with locked toolchain/release | No APIs outside compile release used |
| Dependency | `dependencyInsight` or `dependency:tree` | Micrometer modules and registry client resolve properly |
| Application context | Spring context startup test | Auto-configuration creates the registry properly, no linkage errors |
| Instrumentation | Counter/Timer/Observation tests | Meters record expected names, tags, and units |
| Exporter | Call `/actuator/prometheus` or send OTLP test | Data is exported using the expected protocol |
| Backend | Scrape/ingest in staging | Backend receives metrics and queries succeed |
| Dashboard/alert | Compare before and after upgrade | Queries, histograms, and alert thresholds remain valid |

Do not check compilation alone. `NoSuchMethodError` often surfaces only at runtime when a module was compiled against a different API version. Endpoint errors or incorrect data may appear only after the backend scrapes or ingests the metrics.

## 16. Verify the Prometheus Exporter with a Smoke Test

With Spring Boot and the Prometheus registry, a smoke test should confirm that the registry is auto-configured and the endpoint returns metrics. The example below uses Spring Boot 3.5 test packages and MockMvc when the endpoint is exposed in tests:

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class PrometheusExportSmokeTest {
    @Autowired
    MockMvc mockMvc;

    @Autowired
    MeterRegistry registry;

    @Test
    void exportsApplicationMetric() throws Exception {
        registry.counter("upgrade.compatibility.check").increment();

        mockMvc.perform(get("/actuator/prometheus"))
            .andExpect(status().isOk())
            .andExpect(content().string(
                containsString("upgrade_compatibility_check_total")));
    }
}
```

The snippet assumes the `prometheus` endpoint is exposed and that `spring-boot-starter-test` plus the registry dependency are present. For Spring Boot 4.x, check the test starter and MockMvc auto-configuration package for that exact major version instead of copying Boot 3.5 imports verbatim. Exposed metric names can change depending on the naming convention or registry version; confirm the actual output of the version in use and adjust the assertion to the supported format.

A smoke test only verifies the local endpoint. Add integration tests or staging scrapes to confirm that the real Prometheus server accepts the format, histograms, and labels emitted by the application.

## 17. Acceptance Criteria for the Compatibility Matrix

Before accepting a version combination, gather evidence for these questions:

- Are the build JDK and runtime JDK within the supported range of the Spring Boot release?
- Do Spring Framework and the build tool meet system requirements?
- Are Micrometer core, observation, test, and registry managed on the same release train?
- Does the registry support the resolved client/backend version?
- Does the backend understand the exported protocol, histograms, temporality, and metric naming?
- Does Spring Boot auto-configuration create the expected registry and endpoint?
- Do success/error tests, application startup, and exporter smoke tests pass?
- Do existing dashboards and alerts continue reading data accurately after the upgrade?
- Do dependency locks and the runtime image reflect the verified matrix?

If any question lacks evidence, mark its status as unverified in the matrix. Never treat successful dependency resolution as sufficient proof that the entire stack is compatible.

## 18. Implementation Principles

Select the JDK and Spring Boot release first, then use the Spring Boot BOM to manage Micrometer core, observation, and registries. For applications not using Boot, use the corresponding Micrometer BOM. Keep Micrometer modules on the same release train; inspect the registry client, protocol, and backend separately. Do not override versions solely to reach a higher number without verifying auto-configuration and runtime compatibility.

Maintain a matrix covering build JDK, compile release, runtime JDK, Boot, Spring Framework, Micrometer, registry, backend client, and monitoring server. Verify actual versions via the dependency graph, lock dependencies and images, and run tests from compilation through exporter/backend. When upgrading, change one layer at a time in a controlled way, compare metric output, and update the matrix after the canary meets expectations.

## References

- [Spring Boot System Requirements](https://docs.spring.io/spring-boot/system-requirements.html)
- [Spring Boot 3.5 System Requirements](https://docs.spring.io/spring-boot/3.5/system-requirements.html)
- [Spring Boot 4.0 System Requirements](https://docs.spring.io/spring-boot/4.0/system-requirements.html)
- [Spring Boot Dependency Management for Gradle](https://docs.spring.io/spring-boot/gradle-plugin/managing-dependencies.html)
- [Spring Boot Managed Dependency Coordinates](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html)
- [Micrometer 1.13 Migration Guide](https://github.com/micrometer-metrics/micrometer/wiki/1.13-Migration-Guide)
