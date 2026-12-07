# Verifying Servlet, Reactive, or Native Applications by Support Level

## Learning Objectives

After completing this lesson, learners will be able to:

- Determine whether a Spring Boot application runs on the Servlet/Spring MVC model or the reactive/Spring WebFlux model.
- Build multi-layered verification: configuration checks, end-to-end HTTP, trace propagation, metrics, logs, and Collector export.
- Verify differences between the Servlet thread model and the Reactor context model.
- Distinguish testing applications on the JVM from testing executables compiled as GraalVM Native Images.
- Assess limitations of the Java agent and select suitable instrumentation for native executables.
- Verify completeness of traces, metrics, and logs without producing duplicate data or leaking sensitive information.
- Design a test matrix by framework, version, runtime, and actual support level.

## Context

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module. The module guides integrating OpenTelemetry into Java/Spring Boot applications to collect traces, metrics, and logs with unified context while exporting telemetry via the Collector to diagnose cross-service request flows.

Spring Boot can run web applications under the Servlet model (typically Spring MVC), the reactive model (typically Spring WebFlux), or compiled into a native executable. These models differ in runtime, context management, and instrumentation compatibility. Therefore, a test passing under `java -jar` is insufficient proof that the agent, framework instrumentation, or exporter works across all runtimes.

Verification must answer three questions:

1. **Which model is the application running on?** Servlet or reactive; JVM or native image?
2. **Which instrumentation is actually supported?** Java agent, Spring Boot starter, Micrometer bridge, or application-owned instrumentation API?
3. **Is telemetry accurate and traversing the entire pipeline?** Do spans, metrics, and logs have accurate semantics, linked context, and reach the Collector/backend?

## 1. Identify the Application Type Before Testing

Do not choose a test suite based solely on project name or dependencies listed in the build file. Determine the actual `ApplicationContext` and web server instantiated by Spring Boot.

### 1.1. Servlet and Spring MVC

Applications typically use `spring-boot-starter-web`, Spring MVC, and a Servlet container such as Tomcat, Jetty, or Undertow. Requests pass through Servlet filters, `DispatcherServlet`, controllers, and synchronous or async Servlet-API components.

Points to verify:

- A Servlet container is actually started.
- Filters/interceptors and controllers execute in the expected order.
- A server span is created for the request with `SpanKind.SERVER`.
- Current context is preserved across async processing boundaries used by the application.
- Trace context is injected into HTTP clients when requests call downstream services.

### 1.2. Reactive and Spring WebFlux

Applications typically use `spring-boot-starter-webflux` with Reactor Netty or another reactive server. Requests are modeled as Reactor Publishers and may switch threads across schedulers.

Points to verify:

- Spring Boot starts a reactive web application context and reactive server.
- `WebFilter`, handlers, and reactive controllers execute.
- OpenTelemetry `Context` is preserved across operators and scheduler switches.
- Spans do not end before asynchronous operations complete.
- Context is not accidentally picked up from a prior thread's `ThreadLocal`.

### 1.3. When both Spring MVC and WebFlux are present

If the classpath contains both `spring-boot-starter-web` and `spring-boot-starter-webflux`, Spring Boot typically chooses Spring MVC as the default web application type; WebFlux may still be used for a reactive HTTP client. If the application truly needs a WebFlux server, explicitly set `spring.main.web-application-type=reactive` and inspect the application context after startup.

Do not conclude an application is a reactive server solely because the project depends on Reactor or `WebClient`. Verify the actual server type and request path.

### 1.4. Checking the ApplicationContext type

In tests, you can verify the context type created by Spring Boot:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class WebApplicationTypeTest {

    @Autowired
    ApplicationContext applicationContext;

    @Test
    void startsTheExpectedWebApplicationContext() {
        assertThat(applicationContext)
            .isInstanceOf(ServletWebServerApplicationContext.class);
    }
}
```

For reactive applications, replace the assertion with `ReactiveWebServerApplicationContext`. This example checks the context type; it does not yet prove instrumentation creates spans or exports metrics. Also inspect server factories/handlers and send real HTTP requests.

## 2. Determine How OpenTelemetry Is Initialized

Before writing tests, document the single mechanism owning telemetry initialization in each run configuration:

| Mechanism | How it works | Suitable to verify |
|---|---|---|
| OpenTelemetry Java agent | Instruments bytecode at JVM startup and auto-configures many frameworks. | JVM apps running with `-javaagent`; verify auto-instrumentation and propagation. |
| OpenTelemetry Spring Boot starter/autoconfiguration | Builds SDK and instrumentation via Spring Boot configuration/dependency injection. | JVM apps using the starter; verify beans, properties, and supported framework instrumentations. |
| Manual API/SDK instrumentation | Application creates spans/metrics/logs and explicitly configures providers/exporters. | Verify application-owned instrumentation logic and runtime compatibility. |
| Micrometer bridge/registry | Collects metrics via the Micrometer ecosystem and forwards to matching backends. | Verify metrics mapping, registry, and absence of duplicate export with OTel SDK. |

Do not simultaneously enable the Java agent, starter, and an independent self-built SDK to instrument the same request without an explicit design. Doing so can produce duplicate server spans, client spans, or metrics; test results would fail to reflect production behavior.

### 2.1. JVM configuration with the Java agent

Example JVM application run configuration:

```bash
export OTEL_SERVICE_NAME=orders-api
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
export OTEL_TRACES_EXPORTER=otlp
export OTEL_METRICS_EXPORTER=otlp
# Only enable when the agent/distro includes the Logs SDK and matching logging appender/bridge
export OTEL_LOGS_EXPORTER=otlp
export OTEL_PROPAGATORS=tracecontext,baggage

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

These variables illustrate OTLP and W3C propagation configuration. Actual endpoint/protocol must match the running Collector. `OTEL_LOGS_EXPORTER=otlp` only takes effect when the distribution/SDK in use includes a Logs pipeline and matching logging appender/bridge; setting this variable alone does not automatically convert Logback/SLF4J events into `LogRecord`s. When testing, use a distinct service name and deployment environment to separate test data from production.

### 2.2. Verifying the starter or self-configured SDK

If the application uses the Spring Boot starter, verify:

- Dependencies and versions are compatible with Spring Boot, Java, and OpenTelemetry API/SDK.
- SDK/providers are created only once as designed.
- Properties for Resource, sampler, exporter, and propagators load under the right profile.
- Instrumentation beans are created and not unexpectedly replaced.
- Application shutdown flushes and closes providers/exporters per lifecycle.

If the application builds the SDK itself, `OTEL_*` variables do not necessarily take effect automatically. Inspect actual reader, exporter, and provider configuration instead of merely checking that environment variables are set.

## 3. Telemetry Verification Layers

A good test separates failures across the application, instrumentation, exporter, Collector, and backend.

| Layer | What to verify | Tool or approach |
|---|---|---|
| Build/configuration | Correct dependencies, agent, starter, profile, and runtime. | Build output, application context, startup logs. |
| Framework runtime | Servlet or reactive server actually started. | Spring context assertions and HTTP requests. |
| Instrumentation | Server/client spans and attributes created properly. | In-memory exporter for manual SDK or OTLP test receiver for agent. |
| Propagation | Trace ID and parent relationships across HTTP/RPC. | Send `traceparent` and verify trace/parent IDs. |
| Metrics | Accurate instruments, units, attributes, and aggregation. | In-memory metric reader or Collector/backend test. |
| Logs | Accurate severity, Resource, and trace context attachment. | Log capture, OTLP Logs receiver, and `LogRecord` inspection. |
| Export pipeline | Data reaches the Collector and backend. | Collector telemetry, debug exporter in tests, backend queries. |
| Runtime/deployment | JVM or native executable starts and works in the target environment. | Integration tests and smoke tests on the deployable artifact. |

Mock tests only verify code is invoked under test scenarios. They do not prove bytecode instrumentation, server network stacks, TLS, DNS, or OTLP export work in live execution.

## 4. Verifying Servlet/Spring MVC Applications

### 4.1. Use a real embedded server

For Servlet applications, include at least one integration test starting the embedded server on a random port:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrdersHttpIntegrationTest {

    @LocalServerPort
    int port;

    @Test
    void servesAnHttpRequest() throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://localhost:" + port + "/health/ready"))
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        assertThat(response.statusCode()).isEqualTo(200);
    }
}
```

This example verifies a real HTTP server starts and handles requests. The readiness endpoint is illustrative; use a suitable test endpoint from your application. To verify telemetry, add assertions on spans/metrics/logs or inspect an OTLP receiver.

### 4.2. Checking the server span

For each instrumented request, verify:

- There is one server span representing the request, without duplicate server spans from an agent and manual filter running together.
- The span has `SpanKind.SERVER` and a name based on a stable route.
- HTTP method, route template, status code, and semantic convention attributes match the instrumentation version.
- The span ends after the response completes; business/HTTP errors are represented accurately.
- Resource has expected `service.name`, version, and instance/environment.

Do not assert that span names or every attribute key are identical across all agent versions. Semantic conventions and instrumentations evolve across versions; pin versions in tests and assert against the corresponding schema.

### 4.3. Checking filters and async Servlet

If the application uses Servlet filters, `Callable`, `DeferredResult`, `AsyncContext`, or executors:

- Confirm `Context` is captured before leaving the request thread.
- Confirm callbacks continue the same trace and create child spans with the right parent.
- Confirm the span does not end immediately when the controller returns an async handle.
- Confirm MDC/`ThreadLocal` are restored when the worker thread finishes.
- Test timeouts, exceptions, and client disconnects.

Do not rely on a synchronous controller test to conclude async instrumentation works properly. Create a dedicated test endpoint with asynchronous completion and verify span lifecycle.

## 5. Verifying Reactive/Spring WebFlux Applications

### 5.1. Test through a real reactive server

For WebFlux servers, use `@SpringBootTest(webEnvironment = RANDOM_PORT)` combined with an HTTP client or `WebTestClient.bindToServer()` to send requests to the running server. `WebTestClient.bindToController()` or `bindToApplicationContext()` can be useful for testing handlers/filters, but they do not replace networked tests when verifying server instrumentation and transport.

Verify:

- Reactive web application context and server actually start.
- The server span stays open until the Publisher completes.
- Downstream `WebClient` calls create client spans and preserve parent/trace IDs.
- Exceptions, timeouts, cancellations, and retries do not leave orphaned spans or end spans at the wrong time.
- Trace context remains accurate after `publishOn`, `subscribeOn`, and scheduler switches.

### 5.2. Reactor Context differs from ThreadLocal

Reactor can move signals across many threads. `ThreadLocal` or plain MDC is not a safe context storage mechanism across an entire reactive chain. OpenTelemetry needs Reactor instrumentation or compatible context-propagation integration to bind OTel `Context` to each subscription/signal.

A test should construct a chain with a scheduler switch and verify:

1. A span is created before the chain switches schedulers.
2. Inside callbacks after `publishOn`, the current span still belongs to the expected trace.
3. Child spans created in callbacks have the right parent.
4. Logs emitted in callbacks carry the corresponding trace ID if logging integration is enabled.
5. When the chain completes or errors, context does not leak to another subscription.

### 5.3. Using StepVerifier for reactive logic

`StepVerifier` is useful for asserting Publisher signals, errors, and completions. You can use it to verify span-creation logic within operators, though tests using `StepVerifier` alone do not prove the Reactor Netty server or HTTP auto-instrumentation works. Combine unit-level reactive tests with at least one HTTP integration test against a real server.

### 5.4. Avoid manually creating spans for every operator

Do not create a span for every `map`, `filter`, or small operator. Create spans for meaningful business boundaries, dependency calls, or time-consuming stages. Too many spans make traces hard to read and increase overhead. Rely on framework instrumentation for server/client boundaries and add manual spans where business context is needed.

## 6. Verifying Cross-Service Trace Propagation

An end-to-end test should verify trace identity and parent relationships, not merely that the backend contains some trace.

You can send a request with a fixed W3C `traceparent` in tests:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

When ingress accepts remote parents per policy, verify:

- The server span preserves trace ID `4bf92f3577b34da6a3ce929d0e0e4736`.
- The server span's parent span ID is `00f067aa0ba902b7`.
- Downstream client/server spans continue the same trace ID.
- No unintended new trace starts at HTTP boundaries.

If ingress intentionally starts a new trace under a trust policy, expected outcomes will differ; tests must reflect the actual policy. Never use client-supplied trace IDs for authentication or authorization.

Also test missing `traceparent`, malformed headers, and untrusted remote contexts. Business requests should still proceed normally; the application starts a new root trace per policy instead of failing requests simply because a telemetry header was malformed.

## 7. Verifying Metrics and Logs

### 7.1. Metrics

Verify metrics semantically, not merely checking that a metric name appears:

- Counters increment accurately according to business events.
- Histograms have appropriate units, buckets/aggregations, and measurements.
- Observable instruments return accurate snapshots during reader collection.
- Attributes have low cardinality and contain no request IDs or user IDs.
- Temporality, Resource, and instrumentation scope match the active reader/exporter.
- No duplicate metrics arise from Micrometer registries and OTel SDK instrumenting the same quantity.

With a manual SDK, an in-memory metric reader can verify data points. With the Java agent or auto-configured starter, capture OTLP metrics through a test receiver/Collector to verify the real pipeline.

### 7.2. Logs

Verify log events have accurate severity, body, Resource, and attributes. When logging inside an active span, confirm `LogRecord` carries `TraceId`/`SpanId`/`TraceFlags` if the logging bridge is expected to propagate context.

When testing console MDC, check `trace_id`/`span_id` in the log pattern separately. MDC correlation does not prove the OTLP Logs exporter works; conversely, OTLP export does not prove the console pattern displays trace IDs. Verify both paths independently and check for duplicates.

### 7.3. Do not depend on a single backend

To verify the right layer, use:

- In-memory exporters/readers for manual instrumentation unit tests.
- OTLP receiver or Collector test pipelines for exporter integration tests.
- Test backend instances for end-to-end queries and log/trace correlation.

If querying only the backend, an indexing/retention issue can be mistaken for an SDK bug. If using only an in-memory exporter, endpoint, TLS, DNS, batching, and Collector errors go undetected.

## 8. Native Image: Understanding Support Levels

A Native Image is an executable compiled ahead of time using GraalVM Native Image or a compatible buildpack. This runtime is not a JVM loading and transforming bytecode the way the Java agent operates.

### 8.1. The Java agent does not run inside native executables

The OpenTelemetry Java agent relies on JVM instrumentation and bytecode transformation at JVM startup. A native executable has no JVM agent startup path like `-javaagent`; therefore, passing JVM tests with the Java agent cannot serve as proof that auto-instrumentation works in a native image.

For native images, select instrumentation compatible with AOT/native compilation—typically the OpenTelemetry API/SDK and instrumentations linked directly into the application or a starter confirmed to support native. Do not pass `-javaagent` when executing a native binary.

### 8.2. Native support depends on the entire dependency graph

The fact that Spring Boot can build a native image does not mean every OpenTelemetry library or exporter is automatically compatible. Check:

- Spring Boot and GraalVM Native Build Tools versions.
- OpenTelemetry API/SDK, instrumentation, and exporter versions.
- Reachability metadata for reflection, resources, serialization, and service loading.
- Proxies, TLS providers, DNS, gRPC/Netty, or HTTP clients used by exporters.
- Whether auto-configuration conditions execute in the AOT context.
- Whether Resource attributes and endpoints configure properly at runtime.

A native build may succeed while runtime export fails because resource/service metadata was omitted from the image or a TLS/network dependency is incompatible.

### 8.3. Do not generalize from one native smoke test

A binary starting successfully only proves part of the setup. Send real requests, generate spans, export metrics/logs, and verify the Collector receives data. Testing only a readiness endpoint may fail to exercise the code paths or exporters requiring verification.

## 9. Building and Running Native Executables

Exact commands depend on Maven/Gradle, GraalVM, and project plugins. Common examples with GraalVM Native Build Tools:

```bash
# Maven
./mvnw -Pnative native:compile

# Gradle
./gradlew nativeCompile
```

With Spring Boot buildpacks, you can use the native image build goal/task if the project configures an appropriate builder and profile. Read build output to identify the exact binary or image artifact.

Run the generated executable:

```bash
# Example Maven path; actual path depends on artifactId/build plugin
./target/application
```

Do not re-run via `java -jar` and call it native verification. Execute the native binary or container image built in native mode. The command above is illustrative; substitute your project's actual artifact path.

### 9.1. Separate build-time and runtime configuration

Native images can fix some configuration at build time. Do not bake OTLP credentials, access tokens, or secrets into the binary/image. Keep endpoints, TLS material, service names, and environment-specific values in runtime configuration/secret management when supported by the libraries.

Verify Resource and exporter endpoints in the actual native runtime environment. Do not assume JVM and native profiles receive identical properties or auto-configuration paths if build profiles differ.

### 9.2. Verifying exporters/networking

Native tests should verify:

- DNS resolution of the Collector endpoint.
- Successful TCP connection and TLS handshake.
- OTLP protocol/port matching the Collector receiver.
- Batch processor flush on shutdown or test completion.
- Retries/timeouts not stalling application shutdown excessively.
- Collector receiving traces, metrics, and logs under the expected native service name/instance.

If a native executable uses a gRPC/Netty-based exporter and hits metadata or TLS errors, verify native compatibility for that exact dependency version; consider another exporter/protocol if supported and architecturally appropriate.

## 10. Verification Matrix by Runtime

| Scenario | Servlet/JVM | Reactive/JVM | Native image |
|---|---|---|---|
| Starts expected application context | Required | Required | Required after AOT build |
| HTTP request through real server | Required | Required | Required against binary/image |
| Server span and HTTP attributes | Verify | Verify | Verify with native-compatible instrumentation |
| Context across async/thread switches | Servlet async/executors | Reactor schedulers/Context | Match the application's actual async model |
| Downstream trace propagation | Verify | Verify | Verify |
| Metrics export | Verify | Verify | Verify exporter/native support |
| Logs and trace correlation | Verify | Verify | Verify logging bridge/native support |
| Java agent | Usable if version supports | Usable if version supports | Not used in native executables |
| Manual API/SDK | Usable | Usable | Use only when dependency graph/AOT support is verified |
| OTLP Collector end-to-end | Recommended | Recommended | Recommended |

Do not mark "native supported" merely because Servlet or WebFlux tests pass on the JVM. Native is a distinct runtime dimension.

## 11. Layered Verification in CI

A practical CI pipeline can split into groups:

1. **Unit tests:** verify manual instrumentation logic, span names, attributes, and metric semantics.
2. **Application context tests:** confirm auto-configuration and web application type.
3. **JVM HTTP integration tests:** run embedded server, send real requests, and check telemetry.
4. **Collector integration tests:** send OTLP to a test Collector stack and verify all signals arrive.
5. **Native build tests:** compile binary/image using supported toolchains.
6. **Native smoke/integration tests:** execute binary, send requests, and verify telemetry reaches the Collector.
7. **Compatibility tests:** run across supported versions of Spring Boot, Java, agent/starter, and exporters in the release matrix.

Native builds do not have to run on every unit test cycle. Native build/integration tests can run in dedicated jobs, yet they must gate releasing native artifacts.

### 11.1. Test data must be identifiable

Use a dedicated service name or deployment environment, such as `orders-api-it` and `test`. Generate deterministic trace IDs for propagation tests. Expire/delete test data under short retention so it does not pollute production dashboards or alerts.

### 11.2. Do not merely check "a span exists"

Minimum assertions should verify:

- Trace ID and parent span ID are accurate.
- Server/client span kinds and names are appropriate.
- Status/errors and HTTP attributes are accurate.
- Resource/service identity is accurate.
- Span counts are not doubled by duplicate instrumentation.
- Exports complete before the test tears down the Collector or terminates the process.

For metrics, check values and aggregations; for logs, check severity, body, and trace fields. Telemetry present with incorrect context or semantics is still a test failure.

## 12. Diagnosing Failures by Layer

| Symptom | Possible cause | How to investigate |
|---|---|---|
| Wrong application context type | Both MVC/WebFlux on classpath or wrong web type property | Inspect dependencies and `spring.main.web-application-type` |
| Missing server span | Agent/starter did not run, unsupported version, or request bypassed instrumented server | Inspect startup logs, instrumentation config, and request path |
| Two server spans for one request | Java agent and manual filter/starter both instrumenting | Identify instrumentation owner and disable duplicate path |
| Reactive trace splits after scheduler switch | Reactor Context propagation disabled or incompatible version | Inspect Reactor instrumentation and test after `publishOn` |
| Async Servlet span ends too early | Async lifecycle uninstrumented or custom executor drops `Context` | Check callback completion and context wrapping |
| Spans exist but never reach Collector | Sampler dropped, exporter error, wrong endpoint/TLS/protocol, or process not flushed | Check recording/sampled state, exporter logs, and Collector receiver |
| Native binary builds but fails to export | Missing reachability metadata, service loading/resources, or incompatible network/TLS dependency | Run binary with diagnostics and test OTLP endpoint |
| Native image lacks agent spans | Java agent does not run inside native executables | Use native-compatible instrumentation linked into the application |
| Console logs show trace ID but OTLP lacks trace link | MDC sits only in text/event map without mapping to `LogRecord` trace fields | Inspect logging appender and `LogRecord` context |
| Duplicate metrics or exploding cardinality | Micrometer and OTel both exporting or dynamic attributes | Check registry ownership and attribute schema |

## 13. Pre-Release Verification Workflow

1. **Specify runtime target.** Servlet/JVM, reactive/JVM, or native image.
2. **Pin dependency versions.** Spring Boot, Java, OpenTelemetry agent/starter/SDK, Reactor, and exporters.
3. **Verify web application type.** Inspect actual context and server.
4. **Choose one dominant instrumentation mechanism.** Avoid overlapping agent/starter/manual instrumentation.
5. **Run HTTP integration tests.** Use a real embedded server and networked requests.
6. **Inspect traces.** Server/client spans, parent-child, status, attributes, and Resource.
7. **Inspect metrics/logs.** Values, aggregations, severity, trace correlation, and duplicates.
8. **Test async/reactive behavior.** Including thread switches, cancellations, timeouts, and error paths.
9. **Run Collector end-to-end.** Confirm OTLP protocol, TLS, batching, retries, and flush.
10. **If shipping native, build and run the real binary.** Do not use JVM agent; verify every native-compatible dependency and exporter.
11. **Gate releases by the test matrix.** Only publish claims for verified runtime/framework combinations.

## 14. Common Misconceptions

- **Having a WebFlux dependency means the app runs reactively.** Spring Boot can still pick MVC if both web starters are present.
- **MockMvc passing proves the Servlet agent works end-to-end.** MockMvc does not start an embedded Servlet server like networked HTTP tests over a real port.
- **StepVerifier passing proves WebFlux server instrumentation works.** It verifies the Publisher; HTTP integration tests are still required.
- **ThreadLocal suffices for Reactor.** Reactive chains can switch threads; use proper `Context` propagation.
- **The Java agent can attach to a native binary.** The agent requires JVM startup and bytecode instrumentation; native executables need AOT-compatible instrumentation.
- **A successful native build means telemetry export works.** You must run the binary and verify the Collector receives data.
- **Every OpenTelemetry exporter is native-compatible.** Compatibility depends on the exporter, network stack, reflection, service loading, and versions.
- **Seeing one trace in the backend is enough.** Verify parents, attributes, status, Resource, and duplicates.
- **Metrics/logs are verified once traces pass.** Each signal has its own pipeline and semantics.

## 15. Self-Assessment Checklist

- [ ] I can identify whether an application uses a Servlet or reactive server.
- [ ] I know how Spring Boot behaves when both MVC and WebFlux are on the classpath.
- [ ] I verify the actual application context and HTTP server.
- [ ] I distinguish mock/context tests from end-to-end HTTP tests.
- [ ] I test Reactor `Context` across scheduler switches.
- [ ] I verify Servlet async lifecycles and thread pool propagation.
- [ ] I clearly identify whether Java agent, starter, or manual SDK is the instrumentation owner.
- [ ] I verify traces, metrics, and logs independently.
- [ ] I confirm OTLP export to the Collector with no duplicate data.
- [ ] I understand the Java agent does not run in native executables.
- [ ] I build and run actual native binaries before claiming native support.
- [ ] I document the verified framework/version/runtime combinations.

## Conclusion

Verifying OpenTelemetry for Spring Boot must be grounded in the actual web stack and runtime. For Servlet, test the embedded server, filter/async lifecycles, and server/client spans; for WebFlux, test Reactor `Context` across scheduler switches, completions, and cancellations; for native images, build and run the actual binary using AOT-compatible instrumentation because the JVM Java agent does not execute inside native executables. Across every setup, independently verify traces, metrics, logs, propagation, and OTLP export to the Collector. A passing test only proves the specific framework, dependency, instrumentation, and runtime combination exercised in that test; document the support matrix and use it as a release gate.
