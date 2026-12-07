# Managing Dependencies and Avoiding Version Conflicts

A Java/Spring Boot application can pull OpenTelemetry from multiple sources: API and SDK declared directly in the application, OTLP exporters, the Java Agent, Spring Boot starters, instrumentation libraries, and transitive dependencies. Without a clear versioning policy for these components, the application may encounter runtime errors such as `NoSuchMethodError` or `ClassNotFoundException`, generate duplicate telemetry, or emit data incompatible with the Collector/backend.

Effective dependency management starts by choosing an instrumentation model, aligning artifacts along the same release line, inspecting the actual resolved dependency graph, and upgrading in verifiable steps. The OpenTelemetry API, SDK, exporters, and instrumentation libraries should be treated as an ecosystem with compatibility relationships; the Java Agent is a separate runtime package that must be pinned and tested alongside the application.

In the **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY** module, the goal is to integrate traces, metrics, and logs with unified context into Java/Spring Boot, then forward telemetry through the Collector. Dependency policy must ensure applications adhere to the same telemetry contract, avoid creating unintended duplicate providers, and upgrade safely.

## 1. Identifying Dependency Groups

Before adding libraries, clearly distinguish the role of each group:

| Group | Role | Example artifact or package |
|---|---|---|
| OpenTelemetry API | API called by application code | `opentelemetry-api` |
| OpenTelemetry SDK | Creates, processes, and exports telemetry | `opentelemetry-sdk` |
| Exporter | Sends telemetry to OTLP or another backend | `opentelemetry-exporter-otlp` |
| Instrumentation libraries | Automatically instrument frameworks/libraries | instrumentation modules |
| Spring Boot integration | Integrates SDK or instrumentation into Spring lifecycle | Starter matching the chosen approach |
| Java Agent | Instruments the JVM from startup | `opentelemetry-javaagent.jar` |
| SDK testing | Tools for testing telemetry in memory | `opentelemetry-sdk-testing` |

Not every application needs all of these groups. If using the Java Agent to auto-configure the SDK and exporter, do not add a standalone SDK just because you saw an embedded SDK example. If the application manages its own SDK, define clearly what initializes the provider, exporter, and lifecycle.

## 2. Choosing One Primary Instrumentation Model

Two common models:

**Java Agent:** The JVM loads the agent at startup. The agent instruments common libraries, configures the SDK, and exports telemetry via properties/environment variables. This is usually the fastest way to start for applications that do not need fine-grained programmatic control over every detail.

**Embedded SDK in the application:** The application declares the API/SDK/exporter and initializes the OpenTelemetry provider. This fits cases requiring programmatic control over resources, samplers, processors, exporters, or custom instrumentation in code.

You can use the API in code alongside the Java Agent to create custom spans, provided you understand the classloader and SDK ownership. When the Agent already provides the OpenTelemetry API/runtime for instrumentation, avoid bundling another SDK or initializing a second global provider without an explicit design.

| Decision | Java Agent | Embedded SDK |
|---|---|---|
| Instrumenting common libraries | Agent provides built-in instrumentation | Must add appropriate instrumentation libraries |
| SDK initialization | Managed by agent via configuration | Managed by application |
| Custom spans | Code can call compatible API | Code calls API of the injected SDK |
| Upgrading instrumentation | Pin agent and extensions | Pin SDK and instrumentation artifacts |
| Risk of duplicate instrumentation | Yes, if adding another starter/agent instrumenting the same boundaries | Yes, if multiple interceptors/SDKs create spans |

Do not adopt both the Agent and an embedded SDK as two independent systems instrumenting the same boundary. If combining them, clearly establish which API code calls, which provider is authoritative, and which component owns exporting.

## 3. Using the OpenTelemetry BOM to Align Versions

The OpenTelemetry BOM groups versions for Java artifacts belonging to the same release line. When using multiple modules such as API, SDK, exporters, and SDK testing, the BOM prevents declaring differing versions per artifact.

With Gradle:

~~~kotlin
dependencies {
    implementation(platform("io.opentelemetry:opentelemetry-bom:OTEL_VERSION"))
    implementation("io.opentelemetry:opentelemetry-api")
    runtimeOnly("io.opentelemetry:opentelemetry-sdk")
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")

    testImplementation(platform("io.opentelemetry:opentelemetry-bom:OTEL_VERSION"))
    testImplementation("io.opentelemetry:opentelemetry-sdk-testing")
}
~~~

Replace `OTEL_VERSION` with the project-approved version. The BOM only manages artifacts whose versions are declared within the BOM; do not assume it manages the Java Agent distribution, every instrumentation extension, or third-party libraries.

If the SDK is supplied solely by the Java Agent, evaluate whether the application actually needs a separate runtime SDK. Declaring the API may be required for compile-time custom instrumentation; the packaging and version of that API must be compatible with the running Agent.

## 4. Using `dependencyManagement` in Maven

Maven can import the OpenTelemetry BOM in `dependencyManagement` so modules within the same project use aligned versions:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>io.opentelemetry</groupId>
      <artifactId>opentelemetry-bom</artifactId>
      <version>OTEL_VERSION</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-api</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-sdk</artifactId>
    <scope>runtime</scope>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-exporter-otlp</artifactId>
    <scope>runtime</scope>
  </dependency>
</dependencies>
~~~

In multi-module Maven builds, place the BOM in the parent POM or corporate dependency management so all services share the same version. Avoid declaring separate versions in child modules, which can cause one service to accidentally drift from the release line of the rest.

## 5. Do Not Confuse the SDK BOM with the Java Agent Version

The Java Agent is usually published as a separate distribution, such as a standalone JAR. The SDK BOM does not pin this JAR's version.

Manage the Agent using a separate variable/version catalog or build/deploy manifest:

~~~text
OTEL_JAVA_AGENT_VERSION=AGENT_VERSION
OTEL_SDK_BOM_VERSION=OTEL_VERSION
~~~

Pin the Java Agent version in the Docker image build, deployment manifest, or artifact repository. If using Java Agent extensions, verify the extension is built against the exact API/extension contract of that Agent version.

Do not use dynamic tags like `latest` in production. When building images, store the checksum or digest of the agent JAR to identify the exact binary deployed.

## 6. Classloader and Runtime Boundaries of the Java Agent

The Java Agent uses its own instrumentation and classloader mechanism to instrument libraries in the JVM. Certain APIs/runtimes are exposed or bridged by the Agent so application code can interact with OpenTelemetry.

Errors can arise if the application simultaneously bundles multiple copies of the same API/SDK:

- Classes with the same name loaded by different classloaders may be incompatible when cast.
- The global provider may be initialized twice or overwritten by application code.
- Agent and starter instrumentation may both create spans for the same HTTP request.
- Extensions compiled against a different API may fail to load or throw method/class errors.

When using the Agent, start from the official custom instrumentation integration guide for your pinned Agent version. Avoid adding a separate runtime SDK and exporter unless you have identified a specific requirement the Agent cannot satisfy.

## 7. Avoiding Duplicate Instrumentation in Spring Boot

A Spring Boot application may contain:

- The Java Agent instrumenting Spring MVC/WebFlux and HTTP clients.
- A Spring Boot starter auto-configuring an SDK or instrumentation.
- Standalone instrumentation libraries for JDBC, messaging, or HTTP clients.
- Custom filters, interceptors, or AOP aspects creating spans.

If two sources instrument the same boundary, a trace may contain two server spans or two client spans for a single operation. If two SDK providers operate concurrently, part of the telemetry may export to a different endpoint or lack consistent Resource attributes.

Inventory your boundaries and assign a single instrumentation owner per boundary. Custom spans should capture business operations not already auto-instrumented; do not duplicate spans already emitted by the Agent/starter.

## 8. Managing Versions Across Spring Boot and OpenTelemetry

Spring Boot has its own dependency management via its BOM. OpenTelemetry has its own BOM. The two BOMs may both manage shared dependencies or pull in different transitive versions.

Principles:

1. Use the Spring Boot BOM matching the application's Spring Boot version.
2. Use the OpenTelemetry BOM for OpenTelemetry artifacts managed by that BOM.
3. Inspect the dependency graph after importing both BOMs.
4. Do not force transitive versions just to make the build pass without verifying binary compatibility.
5. For third-party starters, verify supported version ranges and the OpenTelemetry API/SDK versions they target.

If a starter bundles an SDK or manages OpenTelemetry beans itself, determine whether the application still needs to add the SDK/exporter directly. Read the starter documentation and inspect bean conditions to avoid two configuration sources initializing providers simultaneously.

## 9. Inspecting the Dependency Graph Instead of Only Reading Build Files

Build files show direct dependencies; the dependency graph shows the actual versions selected after resolving transitive dependencies.

With Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency opentelemetry-api --configuration runtimeClasspath
./gradlew dependencyInsight --dependency opentelemetry-sdk --configuration runtimeClasspath
~~~

With Maven:

~~~bash
mvn dependency:tree -Dincludes=io.opentelemetry
mvn dependency:tree -Dverbose
~~~

Look for warning signs:

- Multiple versions of `opentelemetry-api` or `opentelemetry-sdk`.
- An exporter pulling a different API version than expected.
- A starter pulling an unintended SDK or exporter.
- An older instrumentation library pulling an outdated API/runtime.
- A dependency evicted from the graph by conflict resolution.

Inspect `runtimeClasspath`/packaged output as well, not just `compileClasspath`. An application may compile cleanly yet load a different version at runtime from a fat JAR, container layer, or application server.

## 10. Understanding How Gradle and Maven Resolve Version Conflicts

Gradle and Maven use different resolution mechanisms. Do not assume the outcome of one build tool matches the other.

Gradle typically selects versions based on its conflict resolution strategy and declared constraints; dependency constraints or platforms can govern version sets. Maven uses dependency mediation based on nearest-definition in the tree, combined with `dependencyManagement` for centralized version control. Two dependencies on the same artifact can resolve by nearest-path if not centrally managed.

Therefore:

- Do not look solely at versions in direct declarations.
- Verify the winning version in the resolved graph.
- Confirm that `dependencyManagement`/platform actually applies to the module.
- Avoid adding arbitrary `force`/`strict` version overrides.
- In multi-module builds, inspect the graph of every module that emits runtime telemetry.

## 11. Using Gradle Version Catalogs and Constraints

Version catalogs centralize version and alias declarations in a single file:

~~~toml
[versions]
otel = "OTEL_VERSION"

[libraries]
otel-bom = { module = "io.opentelemetry:opentelemetry-bom", version.ref = "otel" }
otel-api = { module = "io.opentelemetry:opentelemetry-api" }
otel-sdk = { module = "io.opentelemetry:opentelemetry-sdk" }
otel-otlp = { module = "io.opentelemetry:opentelemetry-exporter-otlp" }
otel-testing = { module = "io.opentelemetry:opentelemetry-sdk-testing" }

[plugins]
~~~

Platforms/BOMs remain the right mechanism for aligning OpenTelemetry-managed artifacts. A version catalog centralizes aliases and platform version selection; it does not replace inspecting the dependency graph.

Declaring the BOM via alias in Gradle:

~~~kotlin
dependencies {
    implementation(platform(libs.otel.bom))
    implementation(libs.otel.api)
    runtimeOnly(libs.otel.sdk)
    runtimeOnly(libs.otel.otlp)
}
~~~

If a constraint is needed for a transitive dependency pulled in by multiple libraries, declare the constraint deliberately and document the rationale. Avoid applying strict versions merely to mask an uninvestigated conflict.

## 12. Using Maven Enforcer to Detect Dependency Skew

Maven Enforcer can fail a build when the dependency graph violates policy. The example below enables dependency convergence checking:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-enforcer-plugin</artifactId>
  <version>ENFORCER_VERSION</version>
  <executions>
    <execution>
      <id>enforce-dependency-convergence</id>
      <goals>
        <goal>enforce</goal>
      </goals>
      <configuration>
        <rules>
          <dependencyConvergence/>
        </rules>
      </configuration>
    </execution>
  </executions>
</plugin>
~~~

Choose the Enforcer plugin version according to your project's build policy. Dependency convergence detects multiple paths pulling the same artifact at different versions; not every discrepancy causes a runtime error, but each should be understood rather than ignored.

If the rule fails, inspect the dependency tree to find the dependency pulling the divergent version, then upgrade the root library or adjust `dependencyManagement`. Do not scatter blanket exclusions just to turn the build green.

## 13. Excluding Transitive Dependencies in a Controlled Manner

Exclusions may be necessary when a starter pulls an unused module or a dependency conflicts with the chosen Agent/SDK model. However, exclusions can also strip runtime classes needed by a library.

Gradle exclusion example:

~~~kotlin
implementation("com.example:some-starter:STARTER_VERSION") {
    exclude(group = "io.opentelemetry", module = "opentelemetry-sdk")
}
~~~

Maven exclusion example:

~~~xml
<dependency>
  <groupId>com.example</groupId>
  <artifactId>some-starter</artifactId>
  <version>STARTER_VERSION</version>
  <exclusions>
    <exclusion>
      <groupId>io.opentelemetry</groupId>
      <artifactId>opentelemetry-sdk</artifactId>
    </exclusion>
  </exclusions>
</dependency>
~~~

Only exclude after confirming the starter does not require that module or that the module is supplied by another runtime layer. After adding an exclusion, run unit, integration, and startup tests; check the actual classpath to catch `NoClassDefFoundError` or auto-configuration failures.

Document the reason for the exclusion in the build file or dependency governance record. When upgrading the starter, revisit exclusions because the starter's dependency graph may have changed.

## 14. Do Not Package the Agent Inside Application Dependencies

The Java Agent is a binary attached to the JVM via startup options such as `-javaagent`. It is not a standard library to place on the application compile classpath.

A typical deployment can:

- Store the Agent JAR in a controlled image layer or artifact path.
- Attach the JAR via `JAVA_TOOL_OPTIONS` or the command line.
- Configure `OTEL_SERVICE_NAME`, `OTEL_EXPORTER_OTLP_ENDPOINT`, and Resource attributes via environment/config.
- Keep only the compile-time API needed for custom instrumentation under a compatible model.

Do not add the Java Agent JAR into a fat JAR as an ordinary runtime dependency. Do not shade or relocate OpenTelemetry packages through which the Agent and application code interact, unless the solution explicitly documents and supports that pattern.

## 15. Shading, Relocation, and Fat JARs

Some applications package dependencies into an uber/fat JAR or use Maven Shade/Gradle Shadow. Packaging can alter resource files, service loader metadata, and class names.

Risks for OpenTelemetry include:

- Service provider metadata failing to merge properly.
- Relocated classes preventing instrumentation from finding the expected API/runtime.
- One copy of the SDK bundled inside an internal library and another in the application.
- Agent instrumentation seeing different classes than those application code compiled against.
- Native images or application servers enforcing custom classloader policies.

If you must shade a library with an OpenTelemetry dependency, consider keeping the API as a shared dependency rather than relocating it, or isolate the entire integration behind a verified contract. Inspect service loader resources and classloader behavior in the packaged artifact.

Do not conclude that a successful build guarantees runtime compatibility. Run the actual packaged artifact using the exact startup command and Agent flags used in production.

## 16. Establishing a Compatibility Matrix

Before each upgrade wave, record the relevant components and tested versions:

| Component | Version to record | What to confirm |
|---|---|---|
| Java runtime | JDK distribution/version | Bytecode, module access, and agent compatibility |
| Spring Boot | Boot version | Auto-configuration and dependency management |
| OpenTelemetry BOM | SDK/API release line | Artifact alignment |
| Java Agent | Agent distribution version | Instrumentation and extension compatibility |
| Spring starter | Starter version | Provider ownership and auto-configuration |
| Custom instrumentation | Extension/library version | API/SDK compatibility |
| OTLP Collector | Collector distribution/version | OTLP protocol and component support |
| Backend | Version/edition | Signal support, semantic conventions, and ingest behavior |

Components do not need to share identical version numbers. What matters is that compatible pairs have verified contracts. For instance, the Java Agent has its own version; the Collector has its own release cadence; the backend may support multiple OTLP versions.

Keep the matrix alongside release records or deployment metadata so you can answer accurately which applications run which Agent, SDK, Collector, and backend versions.

## 17. Upgrading Layer by Layer with Rollback Points

An upgrade can alter APIs, instrumentation behavior, semantic conventions, exporter defaults, or Collector components. Changing multiple layers simultaneously makes pinpointing the cause of telemetry changes difficult.

The workflow can be staged as:

1. Update dependency management/BOM and resolve the graph.
2. Upgrade SDK/API/exporters on a test branch if using the embedded SDK.
3. Upgrade the Java Agent and custom extensions if using the Agent.
4. Check Spring starter/auto-configuration.
5. Upgrade the Collector after confirming OTLP and component compatibility.
6. Verify backend ingest, queries, and retention.
7. Canary rollout, then expand service by service.

Keep previous artifacts/versions and deployment manifests for rollback. When changing schemas or semantic conventions, determine how long dashboards and queries must keep reading legacy data.

Do not upgrade the SDK, Agent, starter, and Collector simultaneously unless you have a compatibility test suite covering all those interactions.

## 18. Pre-Upgrade Verification Procedure

Before merging a dependency update:

- Read the release notes and migration notes of the upgraded artifact.
- Review breaking changes in APIs, configuration, and semantic conventions.
- Verify Java runtime and Spring Boot compatibility.
- Diff the before/after dependency trees.
- Confirm the BOM still manages the expected artifacts.
- Check dependency vulnerabilities and license policies.
- Confirm Java Agent extensions remain compatible.
- Verify used Collector components still exist and configs remain compatible.
- Run instrumentation and integration tests.

For transitive dependencies, identify the root library pulling the new version. If the new version arrives via a starter update, review the starter's migration guide rather than only the OpenTelemetry BOM.

## 19. Post-Upgrade Testing

The test suite should validate both telemetry structure and runtime behavior:

| Test | Expected result |
|---|---|
| Application startup | No linkage or class-loading errors |
| Span instrumentation | Correct span name, kind, parent, and attributes |
| Context propagation | Trace ID propagates across HTTP, executors, and messaging |
| Metrics | Correct instrument type, name, unit, and dimensions |
| Logs | Correct severity, body, Resource, and trace context |
| OTLP export | Collector receives expected signals |
| Collector pipeline | Processors/exporters work under the new config |
| Resource identity | Accurate `service.name`, version, and environment |
| Sampling | Trace completeness and retention match policy |
| Performance | Latency, CPU, memory, and payload size stay within budget |

Compare before/after telemetry using the same request fixtures. An upgrade might pass tests yet alter span names or attributes; dashboards and alert queries can break silently without contract assertions.

## 20. Detecting Dependency Errors at Compile Time and Runtime

Common failures:

| Symptom | Possible cause | Investigation path |
|---|---|---|
| `NoSuchMethodError` | Runtime loads a different API/library version than compile time | Inspect runtime dependency graph and packaged JAR |
| `NoClassDefFoundError` | Missing artifact or improper exclusion/shading | Check `runtimeClasspath` and service loaders |
| `ClassCastException` on same-named class | Classloader loaded two separate copies | Inspect Agent, app server, and shaded JAR |
| Agent does not instrument framework | Framework version unsupported or instrumentation disabled | Check Agent release notes and startup logs |
| Two server spans for one request | Agent and starter/custom filter both instrument | Clarify instrumentation ownership |
| No telemetry after startup | SDK provider/exporter uninitialized or overwritten | Check provider ownership and exporter config |
| Collector rejects OTLP | Incompatible protocol/component/config | Check receiver version, protocol, and exporter |
| Logs lose trace context | Logging bridge or context integration version skew | Check logging instrumentation and SDK |

When runtime failures occur, collect the dependency graph, Java command line, Agent version, application package contents, and startup logs. Do not resolve it by randomly adding an API version to the classpath; doing so can mask the root issue and introduce further conflicts.

## 21. Managing Dependency Updates and Security Fixes

OpenTelemetry components and transitive libraries receive security patches, bug fixes, and compatibility updates. Projects should maintain a periodic review cadence and an advisory handling process.

Recommended policy:

- Track security advisories for OpenTelemetry, the Java runtime, Spring Boot, and exporter/instrumentation libraries.
- Prioritize security patches by impact and exposure.
- Automate dependency update pull requests, while requiring CI checks.
- Pin Agent versions and image/container artifacts.
- Verify checksums/digests for binaries downloaded outside Maven/Gradle.
- Retain an SBOM or dependency inventory per release.
- Document exceptions if a vulnerable dependency must temporarily remain.

Do not auto-merge every update merely because a dependency bot opens a pull request. An update can alter instrumentation semantics or transitive dependencies; verify the graph and telemetry contract first.

## 22. Version Catalogs and Central Policy Across Multiple Services

In organizations with many Spring Boot services, a shared platform convention or version catalog reduces drift:

- Define the OpenTelemetry BOM version in one place.
- Define the Java Agent version separately.
- Provide dependency aliases and convention plugins.
- Standardize Resource attributes and exporter configurations.
- Provide test fixtures or shared instrumentation modules.
- Publish the tested compatibility matrix.

Services can upgrade in waves, provided it is recorded which services have moved to the new release line and which remain on older versions. Do not force every service to upgrade simultaneously if they differ in JDK, Spring Boot, or runtime versions.

Shared instrumentation libraries need their own versioning and changelog. If a library's public API changes, verify binary compatibility for consuming applications and update test fixtures accordingly.

## 23. Dependency Governance Checklist

1. Choose the Java Agent or embedded SDK model and clarify provider ownership.
2. Use the OpenTelemetry BOM for BOM-managed API/SDK/exporter/testing artifacts.
3. Pin the Java Agent and extension versions separately.
4. Manage the Spring Boot BOM and OpenTelemetry BOM deliberately.
5. Inspect the runtime dependency graph, not just direct declarations.
6. Detect duplicate API/SDK artifacts and duplicate instrumentation.
7. Exclude transitive dependencies only when runtime impact is understood.
8. Verify shading, service loaders, and classloaders when packaging fat JARs.
9. Maintain a compatibility matrix across JDK, Spring Boot, Agent, SDK, Collector, and backend.
10. Read release notes, migration notes, and security advisories before upgrading.
11. Run unit, component, propagation, OTLP, and Collector integration tests.
12. Perform canary rollouts, monitor the telemetry contract, and retain rollback points.

For **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**, dependency governance requires designating a single primary owner for the SDK and instrumentation, aligning API/SDK/exporters via the BOM, pinning the Java Agent independently, and inspecting the actual resolved graph of each Spring Boot service. With a compatibility matrix, post-upgrade tests, and a rollback plan, teams can update OpenTelemetry in a controlled manner without losing traces, metrics, or logs or introducing runtime conflicts.
