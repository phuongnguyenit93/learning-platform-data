# Declaring Dependencies with Gradle or Maven

To use Micrometer in a Java application, you need to choose the right libraries based on how the application is built and where metrics will be sent. For a Spring Boot application, dependencies typically include Spring Boot Actuator and a registry matching the monitoring backend. For a standalone Java application, you can declare Micrometer Core along with the required registry.

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, these dependencies form the foundation for recording counters, gauges, timers, distribution summaries, and exporting metrics. Dependency selection should follow two decisions: whether the application uses Spring Boot, and which registry the monitoring system uses.

## 1. Distinguishing the Components to Declare

Micrometer is separated into common APIs and registry adapters. Each component has its own role:

| Component | Representative Artifact | Role |
| --- | --- | --- |
| Micrometer Core | `io.micrometer:micrometer-core` | Provides `MeterRegistry`, counter, gauge, timer, distribution summary, and meter APIs |
| Spring Boot Actuator | `org.springframework.boot:spring-boot-starter-actuator` | Integrates observability with Spring Boot, registry auto-configuration, and management endpoints |
| Registry adapter | `io.micrometer:micrometer-registry-prometheus` | Translates meters into the format and export mechanism of a specific backend |
| Micrometer BOM | `io.micrometer:micrometer-bom` | Manages a compatible set of Micrometer versions when no Spring Boot BOM is present |

Micrometer Core does not send data to a monitoring system by itself. The application needs a registry matching its backend. For instance, Prometheus requires the Prometheus registry; another backend requires its corresponding adapter. There is no need to add every registry to the classpath.

With Spring Boot, Actuator provides the integration and management layer. When a registry adapter is declared, Spring Boot can detect the adapter on the classpath and configure the corresponding registry. Business code receives `MeterRegistry` via dependency injection without manually instantiating a specific registry.

## 2. Spring Boot with Gradle

The following example uses Gradle Groovy DSL. The Spring Boot version is declared on the plugin or managed per project conventions; do not specify separate versions for the Actuator and Prometheus registry dependencies when already using Spring Boot dependency management.

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '<spring-boot-version>'
    id 'io.spring.dependency-management' version '<dependency-management-plugin-version>'
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

If the project uses Gradle Kotlin DSL, the equivalent declaration is:

```kotlin
plugins {
    java
    id("org.springframework.boot") version "<spring-boot-version>"
    id("io.spring.dependency-management") version "<dependency-management-plugin-version>"
}

dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

`implementation` puts Actuator on both the compile and runtime classpaths. `runtimeOnly` puts the Prometheus registry on the runtime classpath so Spring Boot can detect and configure the adapter. If application source code directly references classes specific to the Prometheus registry, use `implementation` instead of `runtimeOnly`.

Spring Boot dependency management manages Micrometer versions compatible with the Spring Boot version in use. Therefore, do not manually add another Micrometer version to the registry adapter unless there is a verified compatibility reason. Projects may use the dependency management plugin as shown, or Gradle's native BOM management mechanism per repository standards.

## 3. Spring Boot with Maven

When a project uses `spring-boot-starter-parent`, the parent POM manages versions for Spring Boot and Micrometer dependencies. You only need to declare the artifacts:

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>&lt;spring-boot-version&gt;</version>
    <relativePath/>
</parent>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>
</dependencies>
```

If your organization or project already has its own parent POM and cannot inherit from `spring-boot-starter-parent`, you can import the `spring-boot-dependencies` BOM in `dependencyManagement`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>&lt;spring-boot-version&gt;</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Then declare the Actuator and registry dependencies as in the previous example without setting a separate `<version>` for them. This keeps Spring Boot and Micrometer modules on a single BOM-managed version set.

## 4. Standalone Java Without Spring Boot

If the application does not use Spring Boot, declare Micrometer Core and the needed registry adapter directly. Example with Gradle Groovy DSL:

```groovy
dependencies {
    implementation platform('io.micrometer:micrometer-bom:<micrometer-version>')
    implementation 'io.micrometer:micrometer-core'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

With Maven, import the Micrometer BOM to manage Core and registry versions consistently:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>io.micrometer</groupId>
            <artifactId>micrometer-bom</artifactId>
            <version>&lt;micrometer-version&gt;</version>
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

In the standalone example, the BOM must be chosen according to the Micrometer version the project wants to use. Do not mix arbitrary Core and registry versions; modules in the same release train should be managed as a set. If the application uses another registry, replace the Prometheus artifact with the corresponding registry artifact and keep Core in the same version set.

Without Spring Boot, the application is also responsible for creating and managing the registry lifecycle, configuring the adapter, and wiring it into the collection or export flow. Simply adding dependencies to a build file does not create an Actuator endpoint or configure Prometheus scraping.

## 5. Configuring the Prometheus Endpoint in Spring Boot

After declaring Actuator and the Prometheus registry, you can expose the Prometheus endpoint via application configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
```

With Actuator's default configuration, the endpoint usually lives at `/actuator/prometheus`. Prometheus can scrape this endpoint according to its scrape target configuration. If the application changes the management base path, port, or endpoint path, the scrape configuration must match the actual address.

Only expose necessary endpoints and protect management endpoints according to your environment's network, authentication, and security policies. Adding a dependency does not mean the endpoint will automatically be exposed over HTTP; check Actuator's exposure configuration.

## 6. Choosing a Registry by Backend

A registry adapter is a dependency tied to the system receiving metrics. Some common choices:

| Need | Artifact |
| --- | --- |
| Prometheus scrapes metrics | `micrometer-registry-prometheus` |
| Send metrics over OTLP | `micrometer-registry-otlp` |
| Send metrics to Datadog | `micrometer-registry-datadog` |
| Send metrics over StatsD | `micrometer-registry-statsd` |
| Expose metrics over JMX | `micrometer-registry-jmx` |

The artifact name is only a starting point for selecting an adapter. Before adding a dependency, verify the backend, export protocol, Spring Boot/Micrometer version, and connectivity policy in your deployment environment. Do not add multiple registries just to experiment; each registry can introduce additional export paths, configuration, and operational load.

In a Spring Boot application, you normally only need to add the corresponding registry adapter. Spring Boot auto-configuration detects the registry on the classpath and supplies the appropriate registry bean. If multiple registries are present simultaneously, composite behavior and export behavior depend on configuration and which registries are present; declare only the backends the application actually uses.

## 7. Inspecting Dependencies After Declaration

After editing the build file, inspect the dependency tree to confirm the libraries resolve and the active versions match expectations.

With Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

You can query a single dependency to see the selected version and why it was chosen:

```bash
./gradlew dependencyInsight \
  --dependency micrometer-registry-prometheus \
  --configuration runtimeClasspath
```

With Maven:

```bash
./mvnw dependency:tree
```

Or filter for Micrometer dependencies:

```bash
./mvnw dependency:tree -Dincludes=io.micrometer
```

Check the following points:

- `micrometer-core` is present via Actuator or declared directly when running standalone.
- The exact registry adapter required by the backend is present.
- Micrometer modules are managed by a compatible BOM rather than pulled in at multiple unexpected versions.
- The registry appears on the Spring Boot application's runtime classpath.
- There are no unused registries or duplicate declarations across modules.

If the dependency tree shows multiple Micrometer versions, find which transitive dependency introduced the other version and adjust the BOM or dependency constraints at the management level. Do not solve this by adding arbitrary versions to individual dependencies, as that can create an incompatible set of libraries.

## 8. Verifying Integration at Runtime

Successful dependency resolution only confirms the build tool downloaded the libraries. You must start the application to verify that Spring Boot actually creates the expected registry and endpoint.

With Spring Boot and the Prometheus registry, the basic verification flow is:

1. Start the application with a profile where Actuator is enabled and the endpoint is configured.
2. Call `/actuator/health` to confirm Actuator is running.
3. Call `/actuator/prometheus` and confirm the response has Prometheus metrics format.
4. Trigger a few instrumented business operations to confirm the corresponding meters appear or change.
5. Check the Prometheus scrape target and confirm the target is up.

If the endpoint returns 404, check the registry dependency, exposure configuration, management port, and base path. If the endpoint exists but custom meters are missing, check that the instrumentation code is Spring-managed, the meter is registered in the registry, and the business flow produces measurements. If the build succeeds but the application reports a missing registry or fails to create the endpoint, check the runtime classpath and version compatibility.

## 9. Dependencies for Testing

When using Spring Boot Actuator or declaring `micrometer-core`, the `SimpleMeterRegistry` API is available for testing instrumentation in memory. If a test module does not receive Core through existing dependencies, declare it in the test scope appropriate for your build tool. Maven example:

```xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-core</artifactId>
    <scope>test</scope>
</dependency>
```

Gradle example:

```groovy
testImplementation 'io.micrometer:micrometer-core'
```

If dependency management already manages Micrometer, do not add a separate version to the test dependency. Use `SimpleMeterRegistry` to test counters, timers, tags, and measurements without connecting to a backend. Test endpoints and registry adapters in separate integration tests where the Spring Boot application starts with the corresponding configuration.

## 10. Common Errors When Declaring Libraries

| Error | Symptom | Resolution |
| --- | --- | --- |
| Adding only `micrometer-core` without a registry adapter | Application records meters but does not export to the desired backend | Add the registry matching the backend |
| Adding a registry without Actuator in Spring Boot | No Actuator integration or Prometheus endpoint as expected | Add `spring-boot-starter-actuator` and configure exposure |
| Not managing versions with a BOM | Core and registry can drift in version | Use the Spring Boot BOM or Micrometer BOM |
| Placing the registry in a scope absent at runtime | Spring Boot does not detect the adapter when running | Ensure the registry is present on the runtime classpath |
| Adding all registries to one application | Unnecessary export paths and configuration | Only add adapters for backends in use |
| Confusing dependencies with endpoint configuration | Dependency is present yet the HTTP endpoint remains unreachable | Check Actuator exposure, port, and base path |

## 11. Recommended Declaration Sequence

When starting a project or adding Micrometer to an existing application, follow this order:

1. Determine whether the project uses Spring Boot or standalone Java.
2. Determine the monitoring backend and the required registry adapter.
3. For Spring Boot, add `spring-boot-starter-actuator` and the registry adapter; let the Spring Boot BOM manage versions.
4. For standalone Java, add `micrometer-core`, the registry adapter, and import the Micrometer BOM.
5. Confirm dependencies are in the proper compile/runtime classpaths.
6. For Spring Boot, configure Actuator exposure and required backend connection settings.
7. Inspect the dependency tree, start the application, and verify metrics are exported.

Declaring dependencies properly gives the application both the recording API and a compatible export adapter. After installation, instrumentation code can use `MeterRegistry` to record meaningful measurements; Spring Boot configuration or standalone registry configuration will determine how metrics are managed and delivered to the monitoring system.
