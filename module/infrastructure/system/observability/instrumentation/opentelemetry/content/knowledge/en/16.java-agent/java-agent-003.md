# Checking Libraries and Versions Supported by the Agent

OpenTelemetry Java Agent can automatically generate traces, metrics, and logs for many Java frameworks, clients, and libraries without modifying business code. However, adding the agent file to the JVM launch command does not guarantee every library in the application will be instrumented. Each instrumentation supports only specific libraries, modules, and version ranges; whether it works also depends on the JDK, application packaging, class loader, and deployed agent version.

When checking support, cross-reference the **Java runtime version**, the **library version actually loaded at runtime**, and the **instrumentation version range in the exact Java Agent release**. Then verify with a real operation and check spans at the Collector/backend. This approach helps distinguish library compatibility errors from exporter configuration or context propagation issues.

## Distinguishing Compatibility Layers

There is no single answer to "is this application supported by the Java Agent?". Each layer must be checked:

| Layer | What to Verify | Why It Matters |
| --- | --- | --- |
| JDK/JVM | Whether the Java version, vendor, and JVM launch method are within the agent's supported scope. | The agent must load bytecode transformers and run on the runtime. |
| Java Agent | The JAR version, distribution, and extensions in use. | Each release may add instrumentation, fix bugs, or change supported version ranges. |
| Framework | Actual loaded versions of Spring MVC, Spring WebFlux, Servlet container, or other frameworks. | The agent typically instruments specific modules and APIs, not every app bearing that framework's name. |
| Client/driver | Version of HTTP client, JDBC driver, messaging client, or database library. | Spans depend on matching instrumentation and the APIs/bytecode the library uses. |
| Instrumentation configuration | Whether instrumentation is enabled, disabled, or excluded. | A supported library may still produce no spans if instrumentation is disabled or calls bypass the instrumented API. |
| Runtime packaging | Fat JAR, application server, shaded JAR, module system, and class loader. | How classes are loaded can affect how the agent detects and transforms bytecode. |

For example, Spring Boot is an application packaging platform. A Spring Boot app might run Spring MVC on Servlet, Spring WebFlux on a reactive runtime, or only include certain starters without an HTTP server. You cannot conclude HTTP server instrumentation will work solely from the Spring Boot version; you must determine the actual web module and runtime.

## Cross-Referencing the Exact Java Agent Version

The Java Agent's support matrix changes across releases. An instrumentation may support multiple version ranges of a library, and those ranges may expand or change in later releases. Therefore, consult the **Supported libraries** list or instrumentation documentation tied to the exact agent version being deployed.

When looking it up, record at least:

- OpenTelemetry Java Agent version, e.g., the artifact version pinned in the image or deployment manifest.
- Instrumentation name corresponding to the library, such as Spring Web MVC, JDBC, or a specific HTTP client.
- Artifact/module recognized by the instrumentation.
- Library version range published as supported for that agent release.
- Additional conditions, limitations, or experimental status if noted in documentation.
- Individual instrumentation enable/disable configuration and required dependencies.

Do not use the latest agent's matrix to draw conclusions about an older JAR running in production. Likewise, do not infer support merely because a dependency has a name similar to an instrumentation. Match actual artifacts and modules against the support list.

## Determining Actual Library Versions in the Application

Dependency declaration files do not always reveal the version loaded at runtime. Spring Boot dependency management, BOMs, transitive dependencies, version constraints, dependency substitutions, or application servers can cause the runtime version to differ from what developers expect.

### Maven

Inspect the dependency tree related to the library to check:

```bash
mvn dependency:tree -Dincludes=org.springframework:spring-webmvc
mvn dependency:tree -Dincludes=org.springframework:spring-webflux
mvn dependency:tree -Dincludes=org.apache.tomcat.embed:tomcat-embed-core
mvn dependency:tree -Dincludes=org.postgresql:postgresql
```

To inspect the Maven configuration after applying the parent POM and BOM, you can generate the effective POM:

```bash
mvn help:effective-pom -Doutput=target/effective-pom.xml
```

Check both direct and transitive dependencies. If multiple versions appear in the tree, determine which version is resolved and which modules actually sit on the runtime classpath.

### Gradle

List dependencies on the runtime classpath:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Use `dependencyInsight` to see why Gradle chose a specific version:

```bash
./gradlew dependencyInsight \
  --dependency spring-webmvc \
  --configuration runtimeClasspath
```

Do the same for Spring WebFlux, Servlet container, JDBC driver, HTTP client, or messaging client used by the application. For applications running on an application server, also check server-provided libraries, as they may not appear in the WAR/EAR dependency tree.

### Inspecting the Packaged Artifact

For a Spring Boot executable JAR, runtime libraries typically reside in `BOOT-INF/lib`. You can list the artifact contents to confirm packaged modules:

```bash
jar tf target/application.jar
```

If a library is shaded, relocated, or provided by the container, artifact names in the build file may not suffice to identify actual classes. In that case, inspect package structure, class loaders, and deployment environment dependencies. Do not conclude instrumentation is unsupported solely because package names were altered during packaging.

## Checking the Exact Framework Module

A major framework can have multiple modules and implementation styles. Identify the exact path requests traverse:

| Application Uses | What to Check |
| --- | --- |
| Spring MVC | Presence of Spring Web MVC and Servlet runtime; check Spring Web MVC/Servlet instrumentation suitable for the agent release. |
| Spring WebFlux | Presence of Spring WebFlux and corresponding reactive server/client; check supported reactive instrumentation. |
| Servlet container | Identify Tomcat, Jetty, Undertow, or container provided by the application server and its actual version. |
| HTTP client | Identify the exact client such as Apache HttpClient, OkHttp, JDK HttpClient, or another library. |
| JDBC | Identify the driver and JDBC API called; check JDBC instrumentation and statement capture options. |
| Messaging | Identify Kafka, RabbitMQ, JMS, or specific client; check producer/consumer instrumentation and propagation. |

Not every library in the same category shares the same instrumentation. For example, an application might use Spring WebFlux but make outbound calls via a specific HTTP client; the server span and client span may be created by two different instrumentations. Checking only Spring WebFlux while ignoring the client runtime can result in traces missing outbound call spans.

## Verifying Instrumentation Is Loaded and Enabled

After cross-referencing versions, confirm the agent is actually loaded by the JVM. The launch command must include `-javaagent` pointing to the correct JAR file:

```bash
java \
  -javaagent:/opt/opentelemetry-javaagent.jar \
  -Dotel.service.name=order-service \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 \
  -jar application.jar
```

Check the deployment manifest, Docker entrypoint, or actual Java command; having the JAR file inside the image does not mean the JVM loaded the agent. If using `JAVA_TOOL_OPTIONS` or a similar environment variable to append JVM arguments, verify the variable applies to the right process.

In a test environment, you can enable Java Agent debug logs:

```bash
export OTEL_JAVAAGENT_DEBUG=true
java -javaagent:/opt/opentelemetry-javaagent.jar -jar application.jar
```

Debug logs let you inspect agent initialization, configuration, and instrumentation-related messages. Log content and verbosity depend on the agent version; do not leave debug enabled long-term in production because output can be large and expose environment details.

A supported instrumentation can still be disabled by configuration. The Java Agent lets you control individual instrumentations by the configuration name published in release documentation. Before making changes, look up the exact instrumentation name and its enable/disable property; do not guess names from Java packages. Check both global disable settings and specific overrides.

## Verifying with an End-to-End Smoke Test

After confirming runtime and configuration, trigger a small operation exercising the exact library under check. For example, to verify Spring MVC and JDBC:

1. Start the application with the agent and OTLP configured toward a test Collector.
2. Call a known HTTP endpoint that performs a database query.
3. Open Collector logs or the tracing backend.
4. Locate the request's server span and corresponding database span.
5. Compare span name, SpanKind, Resource, and timing.
6. Repeat for HTTP client or messaging client if those are the instrumentations to verify.

A minimal Collector for testing traces can use an OTLP receiver and debug exporter:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  batch: {}

exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
```

The smoke test must trigger the exact operation monitored by the instrumentation. An endpoint that does not query the database will not create JDBC spans; an app that makes no outbound HTTP requests will not create client spans. Do not treat the absence of a span type as proof that a library is unsupported if the corresponding operation never executed.

## Interpreting Missing Spans

When expected spans are missing, check sequentially to isolate the issue:

| Symptom | What to Check |
| --- | --- |
| No spans from the process | Whether the JVM loaded the agent, exporter/endpoint is correct, and Collector receives OTLP. |
| Server span exists but expected framework span is missing | Whether requests pass through the instrumented framework module; whether instrumentation is disabled. |
| HTTP server span exists but no JDBC span | Whether driver/runtime version is in the supported range; whether the request actually queries the DB; whether JDBC instrumentation is enabled. |
| Spans appear locally but missing in production | Whether dependency versions, JDK, agent, class loader, or production config differ. |
| Spans exist but are not linked in a trace | Check context propagation, client/server instrumentation, and thread boundaries. |
| Duplicate spans | Check whether agent, starter, bridge, or manual instrumentation simultaneously instrument a boundary. |

Distinguish three failure layers: **not instrumented** (no span created), **not exported** (span may be created but does not reach the Collector), and **not displayed** (Collector/backend receives data, but pipeline or query does not show it). Inspect agent logs, app logs, Collector logs, and the backend to pinpoint where the failure occurs.

## Factors That Can Prevent Instrumentation Despite Supported Versions

The support list is an important compatibility condition, but it does not guarantee every application configuration will automatically produce spans. Practical factors include:

- **Instrumentation disabled:** configuration properties or environment profiles disable the instrumentation.
- **Instrumented API bypassed:** the application uses an adapter, wrapper, or custom call path that does not hit the API observed by instrumentation.
- **Special class loader:** application servers, plugin runtimes, or isolated class loaders can interfere with bytecode transformation.
- **Shading/relocation:** packages or classes were renamed, preventing instrumentation matchers from recognizing them.
- **Agent loaded too late or not loaded:** the JVM started via a different entrypoint than the checked configuration.
- **Instrumentation conflict:** another agent, profiler, APM, or manual instrumentation interferes with the same classes.
- **Operation did not occur:** the smoke test did not execute the request, query, or publish/consume to observe.
- **Sampling:** spans may be excluded from exported data by sampler decisions.

When encountering these cases, test a minimal application with the same JDK, agent, and library to separate compatibility bugs from complex main-app configurations. Change only one factor at a time so test results remain meaningful.

## Managing Agent and Library Upgrades

The Java Agent can be upgraded independently of application dependencies, though changing the agent can also change instrumentation, semantic conventions, default attributes, or propagation behavior. Therefore, do not drop the latest agent JAR directly into production without testing.

Controlled upgrade process:

1. Record the running JDK, agent version, and runtime dependency versions.
2. Read the release notes and supported library matrix of the target agent.
3. Check whether currently used instrumentations still support current version ranges.
4. Run smoke tests in staging with representative requests.
5. Compare span names, attributes, Resource, propagation, and span counts before/after.
6. Check for duplicate instrumentation, exporter errors, and overhead.
7. Pin the verified agent version in the image/deployment manifest and record compatibility results.

If upgrading a framework or client library, repeat the support matrix cross-check as well. Do not assume a new agent is automatically compatible with every new library version; check the published range and test in practice.

## Checklist for Confirming Library Support

- Identify the exact JDK version and runtime type running.
- Record the actual Java Agent version loaded by the JVM.
- Identify the actual runtime module/framework and artifact, not just starters or declaration files.
- Cross-reference the artifact and version range with the supported library list of the exact agent release.
- Check whether instrumentation is disabled by global or specific configuration.
- Confirm requests/tests actually pass through the instrumented API.
- Use agent debug logs in test environments when diagnostics are needed.
- Verify spans at the Collector/backend via smoke tests.
- Distinguish instrumentation, export, sampling, and display failures.
- Record tested versions to govern future upgrades.

Checking libraries and versions supported by the agent is a necessary step before relying on auto-instrumentation in Java/Spring Boot applications. Cross-reference the JDK, agent release, and runtime dependencies against the corresponding support matrix; then verify with real operations. By understanding clearly which instrumentation is loaded, enabled, and generating spans where, teams can decide accurately when to update the agent, change dependencies, or add manual instrumentation.
