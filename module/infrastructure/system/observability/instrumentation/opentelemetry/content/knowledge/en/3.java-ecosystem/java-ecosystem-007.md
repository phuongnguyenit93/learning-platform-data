# Supported libraries and version scope

A Java/Spring Boot application typically combines multiple library layers: web frameworks, HTTP clients, databases, message brokers, logging, and background-processing libraries. OpenTelemetry can automatically instrument many of those components, though support levels depend on the Java version, library versions, OpenTelemetry Java Agent or instrumentation library version, and how the application is packaged.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, selecting an integration approach starts from the application's actual ecosystem. An agent may support a framework in one version while lacking full support in another; an instrumentation library may require a specific API or runtime; a Spring Boot application using Jakarta APIs differs from an older one using Java EE `javax.*`. Consequently, no single OpenTelemetry version number guarantees compatibility with every application.

## 1. Understanding compatibility layers properly

When evaluating an OpenTelemetry setup, separate at least four questions:

1. **Is the Java runtime supported?** JDK version, vendor, JVM type, and launch method must meet the requirements of the Java Agent or SDK in use.
2. **Are the frameworks and libraries instrumented?** Verify exact versions of Spring, servlet containers, HTTP clients, database drivers, or messaging clients.
3. **Is the integration mechanism compatible?** Java Agent, manual SDK, Spring Boot integration, and Micrometer bridges have different lifecycles and dependency requirements.
4. **Do signals behave properly in the actual runtime?** Trace context must propagate properly, spans must reflect actual operations, and metrics and logs must carry proper resource identity.

A library may run normally in an application without having auto-instrumentation. Conversely, instrumentation may generate spans yet lack needed semantics or fail to propagate context across an asynchronous boundary. Thus, "the application started cleanly" is only part of compatibility verification.

### Layers to cross-check

| Layer | Version to know | What to confirm |
|---|---|---|
| JVM | Java runtime and vendor | Java Agent/SDK supports that runtime; any constraints with module system, classloaders, or native images |
| OpenTelemetry Java Agent | Agent file version | JDK requirement, included instrumentations in that release, and supported library version ranges |
| OpenTelemetry API/SDK | Artifact versions | API, SDK, exporters, and extensions align on compatible release lines |
| Spring Boot | Boot and Spring Framework versions | `javax`/`jakarta` namespace, servlet/reactive stack, and bean configuration |
| Application libraries | Actual versions at runtime | Matching instrumentation exists and falls within tested ranges |
| Collector and backend | Version, protocol, configuration | OTLP endpoint, signals, authentication, semantic conventions, and ingestion support |

Do not infer running library versions solely from versions declared directly in build files. Dependency management, starters, BOMs, and transitive dependencies can alter the final versions on the classpath. Inspect the resolved dependency tree and actual runtime.

## 2. Three main integration approaches in Java

### Java Agent: automatically instrumenting libraries

The OpenTelemetry Java Agent is loaded into the JVM using the `-javaagent` flag. The agent uses runtime instrumentation to add observability to supported libraries, usually without modifying application source code. It can generate spans for server requests, HTTP calls, JDBC queries, message producers/consumers, and other frameworks depending on the agent version.

Example launch command:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=orders-api \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 \
  -Dotel.exporter.otlp.protocol=grpc \
  -jar application.jar
```

Configuration can use system properties or environment variables. When using environment variables, properties typically carry the `OTEL_` prefix; consult the configuration list for the exact agent version. The agent can be enabled in containers by baking the JAR into the image and adding the JVM flag to the startup command.

The agent's advantages are fast rollout, wide coverage across common libraries, and instrumentation without source changes. Its limitation is that automatic coverage depends on the instrumentation list of each agent release. The agent can also affect startup time, memory, class loading, and application behavior; test on the actual runtime under representative load.

### SDK: manual instrumentation in application code

The OpenTelemetry API/SDK fits when you need to describe business semantics the agent cannot infer, such as `order.validate`, `payment.authorize`, or an internal processing step. The SDK is also appropriate when you want explicit control over initialization, exporter configuration, and telemetry lifecycle.

Example of a manual span:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public class PaymentService {
    private final Tracer tracer;
    private final PaymentGateway gateway;

    public PaymentService(Tracer tracer, PaymentGateway gateway) {
        this.tracer = tracer;
        this.gateway = gateway;
    }

    public PaymentResult authorize(PaymentCommand command) {
        Span span = tracer.spanBuilder("payment.authorize")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("app.payment.method", command.method());
            return gateway.authorize(command);
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }
}
```

This example assumes the application provides a properly configured `Tracer` and corresponding business classes. In real applications, do not put card numbers, tokens, personal data, or payment payloads into span attributes. Use `Scope` to set the current span during execution and always end the span, even when exceptions occur.

The SDK allows precise instrumentation of business boundaries, though the development team is responsible for properly initializing the SDK, resources, exporters, context propagation, and shutdown. Even when using the agent, manual spans can still be created via the API; avoid manually instrumenting spans duplicating what the agent already produces for a library operation.

### Spring Boot integration and Micrometer

Spring Boot applications can adopt OpenTelemetry through the Java Agent, an in-application configured SDK, or a Spring Boot integration. Some systems use Spring Boot Actuator and Micrometer Observation/Tracing; a corresponding bridge can forward tracing data from Micrometer to OpenTelemetry.

These options can work together, provided you clearly define who owns span creation, context management, and data export. For instance, if the agent creates a server span for Spring MVC and the Micrometer bridge also creates a span for the same request, traces may show duplicate or unnecessary nested spans. Inspect auto-configuration, bridges, and agent instrumentation settings before enabling them concurrently.

Do not assume a starter or bridge is compatible with every Spring Boot line. Cross-check Spring Boot, Spring Framework, Micrometer, OpenTelemetry API/SDK, and integration artifact versions against corresponding release documentation. For applications using WebFlux, verify context propagation across reactive chains; traditional ThreadLocal mechanisms do not automatically preserve context across every operator or scheduler.

## 3. Common library scope

The OpenTelemetry Java Agent maintains an instrumentation list by library and version. The table below maps groups typically inspected in a Spring Boot application; it does not assert that every version of these libraries is supported.

| Group | Common libraries/technologies | What to check |
|---|---|---|
| Spring and web | Spring MVC, Spring WebFlux, Servlet API, Tomcat, Jetty, Undertow, Netty | Spring/Servlet version, `javax` vs `jakarta`, server spans, and propagation in reactive flows |
| HTTP clients | RestTemplate, WebClient, Apache HttpClient, OkHttp, JDK HttpClient | Client version, client spans, header injection, and timeout/error attributes |
| Databases | JDBC, specific PostgreSQL/MySQL drivers, and connection pools | JDBC driver, extent of SQL capture, query sanitization, and pool instrumentation |
| Messaging | Kafka clients, JMS, RabbitMQ, or supported messaging libraries | Producer/consumer spans, message headers, async processing, and parent/link relationships |
| RPC | gRPC and RPC libraries with instrumentation | Runtime version, metadata propagation, and error status |
| Logging | SLF4J, Logback, Log4j 2, and logging appenders/bridges | Automatic injection of trace context into MDC or log records, log export path, and risk of duplicate emission |
| Runtime and platform | Executors, scheduled tasks, servlet containers, application servers | Context propagation across thread pools, schedulers, classloaders, and agent deployment method |

Library names in the table serve as examples to scope checks. There may be dedicated instrumentation for a library, generic instrumentation through an underlying API, or no auto-instrumentation at all. An HTTP client outside the agent's list can still be instrumented manually using the API or a matching instrumentation library.

### Spring MVC and Spring WebFlux

Spring MVC typically handles requests on a servlet model with threads tied to requests. Spring WebFlux can run reactively, where a request crosses multiple operators and schedulers. Check whether the agent version includes instrumentation for the exact stack and framework version. For WebFlux, confirm trace context is preserved across scheduler switches, callbacks, or asynchronous service calls.

If both Spring MVC and WebFlux are used in the same application, do not infer that support for one stack means full support for the other. Create smoke tests for each endpoint and inspect parent-child spans in traces.

### HTTP client and server

Server instrumentation creates spans at the request-receiving boundary; client instrumentation creates spans for outbound calls. When both sides support W3C Trace Context or the configured propagator, traces span across multiple services. With only server spans, you see overall processing duration but cannot isolate downstream wait times. With only client spans, incoming request context is missing.

When an application uses multiple HTTP clients, inspect each client implementation and resolved version. Switching from RestTemplate to WebClient or from Apache HttpClient to JDK HttpClient can change which instrumentation activates.

### JDBC, messaging, and background processing

JDBC instrumentation typically creates spans for database operations, though SQL detail depends on configuration and data-protection policies. Do not assume full queries or bind parameters are collected safely by default. For messaging, producers and consumers must propagate context through message headers. For scheduled jobs or executors, check how context is captured and restored when work shifts to another thread.

## 4. Distinguishing supported, tested, and working by coincidence

When reading instrumentation lists, distinguish these levels:

- **Supported:** the instrumentation project declares support for a specific library or version range in that release.
- **Tested:** automated tests or compatibility tests exist for that version combination. This is stronger evidence than simply seeing instrumentation code exist.
- **Works in current environment:** the application ran in a local trial, though it may not fall within the officially supported or tested range.
- **Not instrumented:** the library is not automatically instrumented in the current setup. This does not mean the application is incompatible with OpenTelemetry; manual instrumentation may be needed.

A support list is always tied to a specific agent or instrumentation library version. Upgrading the agent can change library coverage; upgrading frameworks may enable support, alter span creation, or require configuration adjustments. Record agent, SDK, Spring Boot, and key library versions in release records so results remain reproducible.

Do not use a compatibility list captured in the past to draw conclusions for a new release. Open the instrumentation list, release notes, and runtime requirements for the exact version under evaluation. If a library sits outside the supported range, document the risk clearly and test on live behavior before going to production.

## 5. Managing OpenTelemetry versions in builds

OpenTelemetry API, SDK, and exporter artifacts are normally released together by version. Using a BOM aligns dependencies from the same release train, reducing the risk of mixing incompatible modules.

Maven example illustrating BOM import; `${otel.version}` is the version chosen by the organization after verifying Java runtime requirements and active integrations:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>io.opentelemetry</groupId>
      <artifactId>opentelemetry-bom</artifactId>
      <version>${otel.version}</version>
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
  </dependency>
</dependencies>
```

The OTLP exporter, SDK autoconfigure, and instrumentation libraries may need to be declared separately depending on the integration model. The Java Agent is a JVM-level JAR with its own release cycle; do not manage the agent by assuming it automatically tracks the BOM of application dependencies.

With Gradle, use the appropriate dependency platform/BOM to align API and SDK. After changes, inspect dependency resolution to catch versions pulled off-track by starters or transitive libraries. Avoid forcing a version just to make a build pass without checking binary API compatibility and instrumentation requirements.

### Notes on Java and Spring Boot

An application's minimum Java version may differ from the minimum Java version required by an OpenTelemetry Agent release. If an application runs on an older JDK, a newer agent may no longer fit; if the application upgrades its JDK, other underlying libraries must also be compatible. Check individually:

- JDK used at build time and actual JRE/JVM at runtime.
- Minimum Java version of the agent and SDK/instrumentation libraries.
- Versions of Spring Boot, Spring Framework, and Servlet/Jakarta namespace.
- Versions of HTTP clients, database drivers, messaging clients, and logging backends.
- Classloader setup of application servers, containers, and how the agent is loaded.

Do not assume Spring Boot manages every OpenTelemetry dependency just because the application uses Spring Boot dependency management. Inspect the dependency tree after resolution.

## 6. Special deployment scenarios

### Containerized applications

The Java Agent must be present in the image or mounted from a controlled location, and the JVM startup command must load the agent before the application starts. Pin the agent version and verify checksums or release provenance per your organization's supply chain policy. When updating the agent, test the new image with the actual application and runtime.

### Application servers and classloaders

Applications running on application servers may use isolated classloaders or share libraries across multiple applications. The agent must be loaded on the right JVM process; instrumentation can affect multiple applications on the same server. Check server compatibility guidance, agent loading method, and risks of shared libraries being instrumented multiple times.

### GraalVM Native Image

The Java Agent relies on runtime instrumentation and generally cannot be applied in the usual way to executables compiled as native images. Native image applications require verifying OpenTelemetry support for the runtime, extensions, and native-image metadata; you may need an SDK or integration designed for native images. Do not deduce that instrumentation working on the JVM also works on native images.

### Reactive applications and asynchronous tasks

ThreadLocal context is convenient in synchronous flows, but does not automatically guarantee context propagation across every scheduler, callback, or message consumer. Use instrumentation compatible with the reactive framework or capture/restore context using supported APIs. Verify with actual traces that include at least one scheduler switch or an asynchronously processed message.

## 7. Avoiding duplicate instrumentation

Auto-instrumentation and manual spans can be combined, provided boundaries are clearly drawn. For example, the agent creates a server span for `POST /orders`; business code adds an `order.create` span; the agent creates a client span for the inventory call. This combination works well because each layer describes a distinct level.

Problems arise when multiple mechanisms create spans for the same boundary. For instance, the agent instruments Spring MVC while another starter or bridge also creates a server span for the same request. Consequences can include duplicate spans, hard-to-read trace trees, double-counted request metrics, or reset contexts.

To keep control:

1. List all enabled instrumentation mechanisms: Java Agent, SDK, Spring Boot integration, Micrometer bridge, and standalone instrumentation libraries.
2. Identify which component creates server spans, client spans, database spans, and messaging spans.
3. Disable redundant instrumentation using the configuration keys of your exact agent or integration version.
4. Keep manual spans for business boundaries that automatic instrumentation does not describe.
5. Inspect a sample request to verify span counts, span names, parent-child relationships, and metric values are reasonable.

Do not disable the entire agent just because of one duplicate span. First determine which integration created the span and the specific configuration scope to adjust.

## 8. Process for verifying supported versions

A repeatable verification workflow prevents choosing versions by guesswork:

1. **Record runtime details.** Collect actual JDK/JRE, vendor, Spring Boot version, and application packaging format.
2. **Inventory critical libraries.** Record resolved versions of the web framework, servlet container, HTTP clients, JDBC drivers, messaging clients, and logging backend.
3. **Select instrumentation model.** Decide on Java Agent, manual SDK, Spring Boot integration, or a controlled combination.
4. **Check agent/SDK requirements.** Cross-check Java runtime, artifact versions, and release notes for the exact release.
5. **Check the instrumentation list.** For each library, confirm module name, supported version range, emitted signals, and known limitations.
6. **Check dependency resolution.** Confirm API, SDK, exporters, bridges, and starters are not pulled into mismatched versions.
7. **Run smoke tests.** Send a request through the web layer, HTTP clients, database, and messaging if used; verify trace context flows across components.
8. **Test load and failure paths.** Measure overhead and verify exceptions, timeouts, async propagation, log correlation, and metric cardinality.
9. **Document results.** Store the verified compatibility matrix alongside agent/SDK versions and config so future upgrades can compare against it.

The following commands display runtime and resolved dependency versions. Run them in the corresponding application repository:

```bash
java -version

# Maven: view resolved dependency tree
mvn dependency:tree

# Gradle: view resolved runtime classpath
./gradlew dependencies --configuration runtimeClasspath
```

These commands only provide evidence of the runtime and dependencies. They do not verify that OpenTelemetry instrumentation works. Cross-check results against the support list for the exact agent/library version and run end-to-end smoke tests.

### Sample compatibility matrix for a service

| Item | Version in use | Verified OpenTelemetry version | Outcome |
|---|---|---|---|
| JDK/JVM | Record from runtime environment | Record tested agent/SDK version | Supported / Needs test / Unsupported |
| Spring Boot / Spring Framework | Record from dependency resolution | Record agent/integration version | Supported / Needs test / Unsupported |
| Servlet container or WebFlux runtime | Record from runtime classpath | Record instrumentation version | Supported / Needs test / Unsupported |
| HTTP client | Record implementation and version | Record agent instrumentation version | Supported / Needs test / Unsupported |
| JDBC driver / connection pool | Record driver and pool version | Record instrumentation version | Supported / Needs test / Unsupported |
| Messaging client | Record Kafka/JMS/RabbitMQ client version if used | Record instrumentation version | Supported / Needs test / Unsupported |
| Logging backend | Record SLF4J binding/backend version | Record logging integration version | Supported / Needs test / Unsupported |
| Collector and OTLP | Record endpoint, protocol, and Collector version | Record exporter/SDK version | End-to-end pass / Needs test |

Do not mark `Supported` just because the application starts cleanly. Only record that status when supported by clear evidence from the support list or compatibility tests. Without evidence, record `Needs test` and describe the scope to test.

## 9. Example evaluating a framework upgrade

Suppose a development team upgrades a service from an older Spring Boot line to a newer one. This change can simultaneously upgrade Spring Framework, shift namespaces from `javax.*` to `jakarta.*`, update the servlet container, and change transitive HTTP client versions.

Do not merely verify whether the application starts. Compare the dependency tree before and after the upgrade, verify the agent has instrumentation for the new versions, and send a sample request across primary components. In the trace, confirm the server span appears once, client spans are created for downstream calls, and database spans have proper parent-child relationships. For WebFlux, test a reactive flow that switches schedulers. For logs, confirm trace ID and span ID are recorded accurately; for metrics, verify request counts and durations are not doubled.

If a new library is not yet inside the supported instrumentation range, you can keep auto-instrumentation for the remaining components and add manual spans at the needed boundary. Document that limitation in the compatibility matrix so the next agent upgrade can re-evaluate it.

## 10. Pre-release checklist

- JDK/JVM versions in build and runtime environments have been recorded.
- Java Agent or API/SDK/exporter versions have been pinned and checked for compatibility requirements.
- Spring Boot, Spring Framework, and Servlet/Jakarta namespaces have been cross-checked.
- Critical HTTP, JDBC, messaging, and logging libraries fall within supported or tested scope.
- No overlapping integrations instrument the same boundary in ways that produce duplicate spans or metrics.
- Context propagation works across synchronous requests, reactive flows, and relevant asynchronous tasks.
- Resource attributes and semantic conventions are consistent across services.
- Logs include trace context when integration is enabled; sensitive data is not exported.
- The Collector receives signals over OTLP and the backend displays data as expected.
- The compatibility matrix records versions, test outcomes, and known limitations.

Supported library scope is always tied to a specific combination of versions. When upgrading Java, Spring Boot, drivers, or the agent, repeat the cross-check process and smoke tests on the exact deployment runtime. Doing so keeps traces, metrics, and logs consistent across Java/Spring Boot applications as the library ecosystem evolves.
