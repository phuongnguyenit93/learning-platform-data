# Managing Starter Dependencies and Versions

When integrating OpenTelemetry into a Spring Boot application, the team must choose the right dependencies, synchronize versions across OpenTelemetry components, and determine which component is responsible for initializing the SDK. A starter can help automate configuration and instrument supported frameworks; the API/SDK and exporters add the ability to create telemetry manually or customize the pipeline. Adding dependencies arbitrarily or mixing release trains can cause compatibility errors, classpath conflicts, missing instrumentation, or duplicate spans.

With the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, the goal is to bring traces, metrics, and logs with a unified Resource into Java/Spring Boot applications. Dependency management should start from the actual Spring Boot and JDK versions, choose a compatible OpenTelemetry Spring Boot starter version, use a BOM to manage artifacts in the same ecosystem, and inspect the runtime classpath before deployment.

## Distinguishing Spring Boot Starter, API, SDK, and Exporter

OpenTelemetry dependencies serve distinct roles:

| Component | Role | When needed |
| --- | --- | --- |
| `opentelemetry-spring-boot-starter` | Integrates SDK configuration and instrumentations compatible with Spring Boot according to the starter version. | When you want the packaged Spring Boot integration mechanism. |
| `opentelemetry-api` | API for application code to create tracers, meters, loggers, and manipulate context. | When manual instrumentation or calling OpenTelemetry APIs in business code is needed. |
| `opentelemetry-sdk` | Implements the API, manages providers, samplers, processors, readers, and Resource. | When the application manages the SDK itself or needs custom SDK configuration. The starter may already provide this transitively. |
| OTLP exporter | Sends traces, metrics, or logs to an OpenTelemetry Collector/compatible backend. | When the application configures exporters itself or an integration dependency requires a separate exporter. |
| Instrumentation libraries | Automatically instrument a specific framework or library. | When not using the Java agent and needing to add instrumentation via application dependencies. |

Not every application needs to declare all of the above components directly. The starter typically manages the required configuration and foundational dependencies. Before adding `opentelemetry-sdk` or exporters manually, inspect the dependency tree of the chosen starter and the configuration documentation for that exact release. Adding unnecessary providers or exporters can create parallel pipelines, send duplicate data, or complicate lifecycle management.

## Choose the Integration Mechanism Before Adding Dependencies

There are two common approaches for integrating auto-instrumentation:

1. **OpenTelemetry Java Agent:** load the agent into the JVM with `-javaagent`; the agent instruments supported frameworks and libraries without adding instrumentation dependencies to the application.
2. **OpenTelemetry Spring Boot starter:** declare the starter in the application; the starter integrates OpenTelemetry configuration with Spring Boot and provides instrumentation within the release's support scope.

Both approaches can coexist in a process, but if both instrument the same HTTP/JDBC/messaging boundary, traces may contain duplicate spans. Choose one mechanism to own auto-instrumentation for each boundary; only combine them when you have clearly defined which component creates which spans and tested that there are no duplicates.

If the project already uses the Java Agent in deployment environments, do not add the starter just to create a few business spans. You can use the appropriate API for manual instrumentation or let the agent provide the API in the manner supported by the agent documentation. If the team wants to manage the integration from application dependencies, the starter is an option; verify the compatibility matrix and configuration style of the selected release.

## Use a BOM to Synchronize Versions

OpenTelemetry consists of many artifacts published across release trains. Setting versions individually per artifact easily creates incompatible combinations across the API, SDK, exporters, instrumentation, and starter. A Maven BOM or Gradle platform allows centralized version declarations and omits versions from individual dependencies.

With the Spring Boot starter, pay attention to at least two version groups:

- **OpenTelemetry Instrumentation BOM:** manages the starter and instrumentation artifacts belonging to the same release train.
- **OpenTelemetry core BOM:** manages the API, SDK, and core artifacts when declared directly by the application.

Do not infer the starter version from the Spring Boot version. These are two projects with separate release schedules and compatibility matrices. Choose a compatible version pair based on the release documentation, JDK, and Spring Boot in use; pin specific versions in the build so local, CI, and production environments share the exact same dependency graph.

## Maven Configuration

The example below illustrates how to declare the BOMs and starter. Replace `REPLACE_WITH_TESTED_VERSION` values with versions verified against the project's release documentation and support matrix:

```xml
<properties>
    <otel.instrumentation.version>REPLACE_WITH_TESTED_VERSION</otel.instrumentation.version>
    <otel.core.version>REPLACE_WITH_COMPATIBLE_CORE_VERSION</otel.core.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>io.opentelemetry.instrumentation</groupId>
            <artifactId>opentelemetry-instrumentation-bom</artifactId>
            <version>${otel.instrumentation.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
        <dependency>
            <groupId>io.opentelemetry</groupId>
            <artifactId>opentelemetry-bom</artifactId>
            <version>${otel.core.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>io.opentelemetry.instrumentation</groupId>
        <artifactId>opentelemetry-spring-boot-starter</artifactId>
    </dependency>

    <!-- Only needed directly if application code creates spans/metrics/logs itself. -->
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-api</artifactId>
    </dependency>
</dependencies>
```

The example separates properties for instrumentation and core to reflect the two release trains. When selecting real versions, verify that the two BOMs are compatible per the instrumentation release documentation; if the instrumentation BOM already manages a compatible core version, avoid overriding it with an incompatible core BOM. BOM import order in Maven can affect dependency management when multiple BOMs manage the same artifact; inspect the effective POM and dependency tree instead of relying on assumptions.

The Spring Boot BOM continues to manage Spring Boot dependencies. Do not replace the Spring Boot BOM with the OpenTelemetry BOM or vice versa. Each BOM manages its own ecosystem; the goal is to avoid forcing one BOM to manage artifacts outside its scope.

## Gradle Configuration

With Gradle, use `platform` to import the BOMs and declare the starter without an individual version:

```kotlin
val otelInstrumentationVersion = "REPLACE_WITH_TESTED_VERSION"
val otelCoreVersion = "REPLACE_WITH_COMPATIBLE_CORE_VERSION"

dependencies {
    implementation(platform(
        "io.opentelemetry.instrumentation:opentelemetry-instrumentation-bom:$otelInstrumentationVersion"
    ))
    implementation(platform(
        "io.opentelemetry:opentelemetry-bom:$otelCoreVersion"
    ))

    implementation("io.opentelemetry.instrumentation:opentelemetry-spring-boot-starter")

    // Add only if application code needs to call the OpenTelemetry API directly.
    implementation("io.opentelemetry:opentelemetry-api")
}
```

If using the Spring Dependency Management plugin or Spring Boot plugin, you can still use platform BOMs for OpenTelemetry. Inspect `dependencyInsight` to see which version Gradle resolves when multiple platforms or constraints govern the same module. Do not add versions directly to individual artifacts just to mask an unresolved conflict.

## When Do You Need to Declare the SDK and Exporters Directly?

If the starter already auto-configures the SDK and exporters per the release documentation, there is usually no need to create a second `SdkTracerProvider`, `SdkMeterProvider`, or `SdkLoggerProvider`. Declaring the API directly suffices when you only need to create spans or metrics through the facade configured by the starter.

Declare the SDK/exporters directly when there is a specific requirement, such as:

- Building a custom provider aligned with application architecture.
- Needing an exporter or processor not auto-configured by the starter.
- Needing a custom sampler, span processor, metric reader, log processor, or View.
- Registering Resource or instrumentation scope using specialized logic.

When managing the SDK yourself, establish clearly who owns the provider and closing lifecycle. Do not let both the starter and manual configuration create global providers without an explicit design. If extending the SDK initialized by the starter, prefer the customizer or extension point documented for that exact starter version.

## Choosing a Starter Based on JDK and Spring Boot

Do not choose a starter simply because the dependency downloads from Maven Central. Cross-check:

| Factor | What to verify |
| --- | --- |
| JDK | Minimum Java version and runtimes supported by the instrumentation release. |
| Spring Boot | Range of Spring Boot versions supported by the starter/instrumentation release. |
| Spring Framework | Transitive framework version managed by the Spring Boot BOM and actual web modules. |
| Servlet/reactive runtime | Whether Tomcat, Jetty, Undertow, Netty, or another runtime has corresponding instrumentation. |
| Logging framework | Whether Logback, Log4j, or bridges/appenders have compatible versions and APIs. |
| Build/runtime packaging | Whether Maven/Gradle, executable JAR, WAR/EAR, class loaders, or native image fall within support scope. |

The Spring Boot starter version does not necessarily equal the Spring Boot version. Nor can you conclude a Spring Boot application is fully supported solely by checking the starter: HTTP servers, HTTP clients, JDBC drivers, messaging clients, and logging bridges may have separate support matrices.

## Inspecting the Dependency Graph After Adding the Starter

After declaring dependencies, check the actual resolved versions on the runtime classpath. With Maven:

```bash
mvn dependency:tree -Dincludes=io.opentelemetry
mvn dependency:tree -Dincludes=io.opentelemetry.instrumentation
mvn help:effective-pom -Doutput=target/effective-pom.xml
```

Look for signs such as:

- Multiple versions of `opentelemetry-api`, `opentelemetry-sdk`, or exporters present simultaneously.
- Starter and instrumentation modules not on the expected release train.
- A transitive dependency pulling in a core version that differs from the BOM.
- Both starter and agent instrumentation targeting the same library unintentionally.
- Multiple logging bridges/appenders forwarding the same event to OpenTelemetry.

With Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight \
  --dependency opentelemetry-api \
  --configuration runtimeClasspath
./gradlew dependencyInsight \
  --dependency opentelemetry-spring-boot-starter \
  --configuration runtimeClasspath
```

`dependencyInsight` shows which module requested the resolved version and which rule determined the outcome. If conflicts occur, fix them at the BOM, constraint, or intentional dependency declaration; avoid applying global resolution force rules before understanding the source of the conflict.

## Avoiding Duplicate Dependencies and Multiple SDK Owners

Certain combinations are prone to issues:

| Combination | Risk | Resolution |
| --- | --- | --- |
| Java Agent + Spring Boot starter both auto-instrumenting HTTP/JDBC | Duplicate spans or instrumentation running twice. | Pick one mechanism for that boundary or disable the duplicate part via supported config. |
| Starter + unnecessary manual `opentelemetry-sdk` declaration | Two SDK initialization paths or skewed dependency versions. | Use the starter-managed provider; only add the SDK directly for clear custom needs. |
| Multiple OTLP exporter versions | `NoSuchMethodError`, `ClassNotFoundException`, or inconsistent behavior. | Use compatible BOMs and inspect the runtime graph. |
| Multiple Logback appenders/bridges exporting the same event | Duplicate log records. | Pick one conversion path and one export pipeline per log source. |
| API from one release, instrumentation from another | Incompatible APIs or missing methods/classes. | Align release trains and run smoke tests after upgrading. |

Do not remove a dependency simply because its name contains OpenTelemetry. Some libraries are APIs needed by application code; some are SDKs or exporters; some are instrumentations. Identify the role and provider owner before removing anything.

## Configuring Exporters Once Dependencies Are Right

Dependencies only provide capability; endpoints, protocols, and Resource still need configuration. For environment-variable configuration, for example:

```bash
export OTEL_SERVICE_NAME=order-service
export OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=staging
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
```

Variable names and how the starter consumes configuration should be checked for the exact release. Do not mix Java Agent properties with starter configuration if the process uses only one mechanism. In containers, `otel-collector` must be a hostname resolvable from the application's network; `localhost` inside a container only points to that container itself.

When the application configures the SDK manually, verify that the corresponding exporter dependency is on the runtime classpath. If the starter auto-configures the exporter, check the documentation for which exporters are supported and whether a separate artifact must be declared.

## Testing After Dependency Changes

After updating the BOM/starter, run appropriate checks in CI or staging:

1. Build the application to catch compile and dependency resolution errors.
2. Start Spring Boot with the test environment's telemetry configuration.
3. Send a representative HTTP request through a supported controller.
4. Invoke a real dependency such as an HTTP client or JDBC to verify the corresponding instrumentation.
5. Verify the Collector receives traces; if metrics/logs are configured, verify each pipeline.
6. Inspect Resource (`service.name`, `service.namespace`, `service.version`) and context propagation.
7. Check for duplicate spans, duplicate logs, exporter errors, and clean shutdown.
8. Record the verified JDK, Spring Boot, starter, BOM versions, and runtime dependency graph.

Do not treat a successful build as proof that instrumentation works. A dependency may compile cleanly while instrumentation fails to detect the runtime module or is disabled by configuration. Smoke tests must exercise the exact libraries the team intends to instrument.

## Managing Version Upgrades

When upgrading Spring Boot, the JDK, or the OpenTelemetry starter, re-verify both the dependency graph and telemetry behavior. Steps to perform:

- Read the release notes for the target starter/instrumentation BOM and core BOM.
- Check the supported JDK and Spring Boot ranges.
- Review the instrumentation modules the application uses.
- Run dependency convergence or inspect the dependency tree in CI.
- Run smoke tests on staging and compare spans/attributes before and after.
- Verify exporters, sampling, propagation, and logging bridges.
- Pin verified versions rather than using dynamic versions like `latest` or uncontrolled ranges.

Do not upgrade a single instrumentation artifact to a newer version just to pick up a bug fix if it pulls in a core API from a different release train. Check the BOM and compatibility guidance for that release; if an override is necessary, document the reason and validate with tests.

## Dependency Checklist for Spring Boot

- Identify the running JDK and Spring Boot versions.
- Choose one primary auto-instrumentation path: Java Agent or Spring Boot starter.
- Cross-check the starter/instrumentation release support matrix against the JDK, Spring Boot, and runtime modules.
- Use BOMs to manage starter, instrumentation, and core artifacts.
- Only declare API/SDK/exporters directly when application code or custom configuration requires them.
- Do not create a second SDK/provider if the starter already owns the SDK lifecycle.
- Inspect Maven effective POM/dependency tree or Gradle `runtimeClasspath`/`dependencyInsight`.
- Resolve version conflicts intentionally via BOMs/constraints; do not force versions arbitrarily.
- Check for duplicate instrumentation and duplicate logging bridges.
- Run smoke tests with HTTP, database/messaging, and the Collector before deployment.
- Pin verified versions and retain the dependency graph as an upgrade baseline.

Properly managing starter dependencies and versions gives Spring Boot a consistent, easy-to-upgrade, and diagnosable OpenTelemetry setup. Clearly separate the roles of starter, API, SDK, exporters, and instrumentation; choose versions based on JDK/Spring Boot and the support matrix; use BOMs to align them; and verify the runtime classpath and end-to-end telemetry. That way, the application can collect traces, metrics, and logs without creating unintended duplicate providers or instrumentations.
