# Testing Trace Correlation

## 1. Why Test Trace Correlation?

In a Spring Boot application using **Spring Modulith**, a request can traverse multiple application modules. For example, the **orders** module receives an order creation request, calls a public component of **inventory**, publishes an event for **notifications** to send an alert, and then calls **payments** to process payment. When an error occurs, operations teams need to know whether those steps belong to the same journey or are producing disconnected traces.

**Trace correlation** is the ability to link spans and logs belonging to the same processing journey. As a request crosses multiple modules or services, the trace ID is preserved across the propagated context; each span has its own span ID identifying specific work. Logs within a span's scope can carry the trace ID and span ID via MDC, enabling lookups from logs directly to a trace backend.

Seeing a trace ID in a single log line is not enough to prove correlation works properly. You must test the real boundaries: incoming HTTP requests, outgoing HTTP client calls, module entry observations, event listeners, async executors, and logging context.

This lesson **"Testing Trace Correlation"** belongs to the **Testing** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. This module uses Spring Modulith to document application module boundaries and observe interactions between parts of a Spring Boot application. This lesson focuses on verifying trace context across those boundaries using repeatable integration tests.

After this lesson, you will be able to:

- Distinguish trace ID, span ID, parent span, and correlation ID.
- Test that the application extracts W3C Trace Context from incoming HTTP requests.
- Test that trace context is injected into outgoing HTTP client requests.
- Verify that MDC contains trace ID/span ID within the right scope and restores them after the scope closes.
- Test Spring Modulith module entry spans using recorded span data.
- Test context propagation across executors and event listeners.
- Design tests without relying on hard-coded random IDs or span export ordering.
- Distinguish propagation failures, sampling, logging patterns, and exporter issues.

## 2. What Does Trace Correlation Consist Of?

A trace can contain multiple spans. Trace ID identifies the entire trace; span ID identifies a specific span. A child span usually shares its parent span's trace ID while having a distinct span ID.

| Component | Role | What to test |
| --- | --- | --- |
| traceId | Groups spans within a trace | Remains unchanged as context propagates |
| spanId | Identifies the current span | Differs across distinct spans |
| parent span ID | Links child span to parent span | Child span has the right parent/child relationship |
| traceparent | W3C header carrying trace context over HTTP | Header is extracted/injected properly |
| MDC | Key-value context for logging | IDs present inside span scope and restored afterward |
| Correlation ID | Log format combining trace ID and span ID | Log pattern renders the MDC keys accurately |
| Baggage | Optional contextual data propagated alongside | Propagates only allowed and necessary keys |

### 2.1. Example Trace Across Modules

An order creation request might follow a path like this:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as orders
    participant I as inventory
    participant N as notifications
    C->>O: POST /orders
    Note over O: Trace T1, span S1
    O->>I: reserve stock
    Note over I: Trace T1, span S2
    O--)N: OrderPlaced
    Note over N: Trace T1, span S3 if context is propagated
~~~

In this example:
- T1 is the shared trace ID when steps belong to the same trace.
- S1, S2, and S3 are distinct span IDs.
- Synchronous calls between modules can create nested spans within the same trace.
- Asynchronous listeners retain trace context only if propagation across the executor/event transport boundary is properly configured.
- If work is designed to start a new trace, the two traces can be linked via business correlation or span links per system semantics.

Do not write tests requiring every span to always have the same span ID. What needs testing is the trace ID and the parent/child relationships matching the designed execution path.

### 2.2. Trace Context Differs from Baggage

Trace context holds trace/span identifiers and sampling flags according to the propagator. Baggage is an optional set of values carried alongside the context, such as tenant tier or processing region when genuinely needed.

Do not use baggage as a substitute for trace ID, and never put emails, access tokens, order payloads, or personal data into baggage. Trace correlation tests should verify separately:
- Does the trace ID propagate?
- Does the span ID change properly when a new span is created?
- Is baggage restricted to an allowlist?

## 3. Preparing Tracing for Integration Tests

To test real tracing, the application needs Spring Boot Actuator together with a compatible Micrometer Tracing bridge/tracer, such as OpenTelemetry or Brave. Spring Modulith observability must be enabled if the test inspects module entry spans.

Gradle dependency example with Spring Boot 3.5 and OpenTelemetry:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-tracing-bridge-otel'
    runtimeOnly 'io.opentelemetry:opentelemetry-exporter-otlp'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
~~~

With newer Spring Boot versions, you can use the tracing starter provided by Boot. Do not add multiple tracer bridges at the same time. Manage versions with the Spring Boot BOM and choose the starter/bridge matching your version.

In the test profile, configure 100% sampling so spans are recorded consistently:

~~~yaml
management:
  tracing:
    sampling:
      probability: 1.0
    propagation:
      type: w3c
~~~

A sampling value of 1.0 is suitable only for tests or bounded test environments. Do not copy this configuration into production by default because it can drive up tracing costs.

The W3C configuration ensures the examples below use the traceparent header. If the application uses B3 or another propagator, update header matchers to match the actual configuration.

### 3.1. Choosing How to Collect Spans in Tests

To inspect module spans or span hierarchies, tests need a place to observe finished spans. You can choose:
- OpenTelemetry SDK testing with InMemorySpanExporter.
- Brave test support with TestSpanHandler.
- A dedicated test exporter/collector for your tracing backend.

This part depends on the bridge. Do not assume every project shares the same exporter API. Keep assertions focused on meaningful properties: trace ID, span ID, parent ID, span name, and module tags. Do not depend on export ordering because spans may finish at different times.

## 4. Testing Trace Context Extraction from HTTP Requests

When a request enters a Spring Boot web application, server instrumentation must read trace context from headers and create a new server span. With W3C Trace Context:
- The traceparent header carries the trace ID and parent span ID from the client.
- The server span shares the same trace ID.
- The server span gets a new span ID, different from the client's parent span ID.

You can write a test-only endpoint in test sources to return the current context. This endpoint must not be packaged into production artifacts.

~~~java
import java.util.Map;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

import io.micrometer.tracing.Span;
import io.micrometer.tracing.Tracer;

@RestController
class TraceProbeController {

    private final Tracer tracer;

    TraceProbeController(Tracer tracer) {
        this.tracer = tracer;
    }

    @GetMapping("/__test/trace")
    Map<String, String> currentTrace() {
        Span span = tracer.currentSpan();

        if (span == null) {
            return Map.of();
        }

        return Map.of(
            "traceId", span.context().traceId(),
            "spanId", span.context().spanId()
        );
    }
}
~~~

Test sending a traceparent with known trace ID and parent span ID:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.ResponseEntity;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = {
        "management.tracing.sampling.probability=1.0",
        "management.tracing.propagation.type=w3c"
    }
)
@Import(TraceProbeController.class)
class IncomingTraceContextTests {

    @Autowired
    TestRestTemplate http;

    @Test
    void extractsTraceparentFromIncomingRequest() {
        String remoteTraceId = "4bf92f3577b34da6a3ce929d0e0e4736";
        String remoteParentSpanId = "00f067aa0ba902b7";

        HttpHeaders headers = new HttpHeaders();
        headers.set(
            "traceparent",
            "00-" + remoteTraceId + "-" + remoteParentSpanId + "-01"
        );

        ResponseEntity<TraceInfo> response = http.exchange(
            "/__test/trace",
            HttpMethod.GET,
            new HttpEntity<>(headers),
            TraceInfo.class
        );

        assertThat(response.getStatusCode().is2xxSuccessful()).isTrue();
        assertThat(response.getBody()).isNotNull();
        assertThat(response.getBody().traceId()).isEqualTo(remoteTraceId);
        assertThat(response.getBody().spanId()).isNotBlank();
        assertThat(response.getBody().spanId())
            .isNotEqualTo(remoteParentSpanId);
    }

    record TraceInfo(String traceId, String spanId) {}
}
~~~

Register TraceProbeController in the test context using @Import or a test configuration fitting your project layout. If the probe endpoint sits in its own class, ensure the class is loaded only in tests.

The test above verifies:
1. Server instrumentation extracted traceparent.
2. The server span's trace ID matches the incoming trace ID.
3. The server span has its own span ID, not reusing the remote parent span ID.

Do not assert a fixed span ID because the server generates a new ID on every run.

### 4.1. Testing Requests Without traceparent

A request without traceparent typically starts a new root trace when tracing is enabled. You can check:
- Probe response contains non-empty trace ID and span ID.
- Trace ID does not equal a stale value from a prior request.
- Context does not leak between two independent requests.

Do not demand IDs differ via naive random comparison if tests can run concurrently or use custom fixtures. It is better to verify independent trace scopes via an exporter and clear parent relationships.

## 5. Testing Trace Context Injection in HTTP Clients

When one service calls another, client instrumentation must create a client span and inject trace context into request headers. With Spring Boot, use auto-configured builders such as RestClient.Builder, RestTemplateBuilder, or WebClient.Builder. Manually creating an HTTP client without observation/tracing integration can lose propagation.

Example using RestClient.Builder and MockRestServiceServer:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpMethod;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

import io.micrometer.tracing.Span;
import io.micrometer.tracing.Tracer;

import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;

@SpringBootTest(properties = {
    "management.tracing.sampling.probability=1.0",
    "management.tracing.propagation.type=w3c"
})
class OutgoingTraceContextTests {

    @Autowired
    RestClient.Builder autoConfiguredBuilder;

    @Autowired
    Tracer tracer;

    @Test
    void injectsTraceparentIntoOutgoingRequest() {
        RestClient.Builder builder = autoConfiguredBuilder.clone();

        MockRestServiceServer server =
            MockRestServiceServer.bindTo(builder).build();

        RestClient client = builder
            .baseUrl("https://inventory.test")
            .build();

        Span parent = tracer.nextSpan()
            .name("orders.reserve-stock")
            .start();

        try (Tracer.SpanInScope scope = tracer.withSpan(parent)) {
            server.expect(requestTo(
                    "https://inventory.test/reservations"))
                .andExpect(method(HttpMethod.POST))
                .andExpect(request -> {
                    String header = request.getHeaders()
                        .getFirst("traceparent");

                    assertThat(header).isNotBlank();

                    String[] fields = header.split("-");
                    assertThat(fields).hasSize(4);
                    assertThat(fields[0]).isEqualTo("00");
                    assertThat(fields[1])
                        .isEqualTo(parent.context().traceId());
                    assertThat(fields[2])
                        .isNotEqualTo(parent.context().spanId());
                })
                .andRespond(withSuccess());

            client.post()
                .uri("/reservations")
                .retrieve()
                .toBodilessEntity();
        } finally {
            parent.end();
        }

        server.verify();
    }
}
~~~

This test assumes RestClient.Builder is injected from Spring Boot auto-configuration and has ObservationRegistry/tracing instrumentation. MockRestServiceServer binds to the builder before building RestClient so it observes requests after client interceptors have run.

The assertions verify:
- The traceparent header is present.
- W3C version is 00.
- The trace ID equals the parent span's trace ID.
- The outbound span ID differs from the parent span ID because the HTTP client creates a new span.

If the test receives an HTTP request without traceparent, check the builder used, whether ObservationRegistry is wired to the client, sampling/propagator settings, and the tracer bridge.

## 6. Testing MDC Within Span Scope

Spring Boot integrates with Micrometer Tracing to populate trace ID and span ID into MDC while a current span is active. With default configuration, the two keys are usually traceId and spanId.

The following test checks MDC inside the scope and restoration after the scope closes:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.slf4j.MDC;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import io.micrometer.tracing.Span;
import io.micrometer.tracing.Tracer;

@SpringBootTest
class MdcTraceCorrelationTests {

    @Autowired
    Tracer tracer;

    @Test
    void putsTraceAndSpanIdsIntoMdcWithinScope() {
        String previousTraceId = MDC.get("traceId");
        String previousSpanId = MDC.get("spanId");

        Span span = tracer.nextSpan()
            .name("mdc-correlation-test")
            .start();

        try (Tracer.SpanInScope scope = tracer.withSpan(span)) {
            assertThat(MDC.get("traceId"))
                .isEqualTo(span.context().traceId());
            assertThat(MDC.get("spanId"))
                .isEqualTo(span.context().spanId());
        } finally {
            span.end();
        }

        assertThat(MDC.get("traceId")).isEqualTo(previousTraceId);
        assertThat(MDC.get("spanId")).isEqualTo(previousSpanId);
    }
}
~~~

If the application customizes MDC keys, replace traceId/spanId in assertions according to the active configuration. This test verifies MDC integration, not whether the logging pattern actually prints those values.

### 6.1. Checking Correlation IDs in Log Output

To verify log formatting, use Spring Boot Test's OutputCaptureExtension or a test log appender. Inside a span scope:
1. Write a log message with a unique marker, such as trace-correlation-probe.
2. Capture log output.
3. Verify the log line contains the expected trace ID and span ID.
4. Verify the pattern does not print literal null strings or empty keys when no span is active.

Do not compare the entire log line because timestamps, thread names, logger names, and formatting can vary by environment. Assert only the correlation portion you want to protect.

## 7. Testing Context Propagation Through an Executor

MDC is usually thread-bound. When a task moves from a request thread to an executor thread, tracing context is not automatically preserved if the executor does not propagate context.

Spring Framework provides ContextPropagatingTaskDecorator to capture and restore context when a task executes. This setup requires Micrometer Context Propagation and a tracing bridge that has registered accessors for the contexts to propagate. The executor example below resides in test sources:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.core.task.TaskExecutor;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.boot.test.context.TestConfiguration;

@TestConfiguration(proxyBeanMethods = false)
class TraceExecutorConfiguration {

    @Bean
    TaskExecutor traceTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(1);
        executor.setMaxPoolSize(1);
        executor.setThreadNamePrefix("trace-test-");
        executor.setTaskDecorator(
            new ContextPropagatingTaskDecorator()
        );
        executor.initialize();
        return executor;
    }
}
~~~

The test can open a parent span on the test thread, submit a task, and then read the context on the worker:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.core.task.TaskExecutor;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Import;

import io.micrometer.tracing.Span;
import io.micrometer.tracing.Tracer;

@SpringBootTest
@Import(TraceExecutorConfiguration.class)
class ExecutorTracePropagationTests {

    @Autowired
    @Qualifier("traceTaskExecutor")
    TaskExecutor traceTaskExecutor;

    @Autowired
    Tracer tracer;

    @Test
    void propagatesCurrentTraceToExecutorTask() throws Exception {
        Span parent = tracer.nextSpan()
            .name("parent-operation")
            .start();

        try (Tracer.SpanInScope scope = tracer.withSpan(parent)) {
            CompletableFuture<String> result = new CompletableFuture<>();

            traceTaskExecutor.execute(() -> {
                Span current = tracer.currentSpan();
                result.complete(
                    current == null ? null : current.context().traceId()
                );
            });

            assertThat(result.get(5, TimeUnit.SECONDS))
                .isEqualTo(parent.context().traceId());
        } finally {
            parent.end();
        }
    }
}
~~~

The example uses Future/CompletableFuture to wait for task completion rather than Thread.sleep. In real tests, add a timeout on result.get to prevent hanging the pipeline if the executor fails to run.

If the task needs to create its own child span, start a new span inside the worker and assert the trace ID equals the parent while the span ID differs. The test above only verifies that the current context propagates across the executor, since the task does not start a new span.

### 7.1. Testing the Non-Propagating Case

A negative test can use an executor without a TaskDecorator. Inside the task, check that tracer.currentSpan() does not carry context propagated from the parent. Exact behavior depends on other accessors and context propagation configuration in the application, so the test must isolate the executor and ensure no other decorator/propagator interferes.

Do not use this negative test to conclude that every executor in the application loses context. Conclude only about the executor configured in that test fixture.

## 8. Testing Spring Modulith Module Entry Spans

Spring Modulith observability can create module entry observations/spans when calls pass through an application module's component API. Spans can carry metadata identifying the module, such as:

| Tag | Purpose |
| --- | --- |
| module.identifier | Technical name of the module |
| module.name | Display name |
| module.invocation-type | Invocation type, e.g., bean or event listener |
| module.method | Method invoked at the module boundary |

To test:
1. Enable Spring Modulith observability and Micrometer Tracing in the test context.
2. Configure 100% sampling for tests.
3. Call the public API of the orders module from inside a parent span.
4. Have orders call a public component of inventory.
5. Collect exported spans using an in-memory exporter matching your tracer bridge.
6. Find the module entry span with the corresponding module.identifier.
7. Verify the module span's trace ID equals the parent trace ID.
8. Verify the module span's span ID differs from the parent span ID.
9. Verify module.method and invocation type if your version exports those tags.

Do not assert the entire span list in a fixed order. Multiple spans can finish in varying orders, especially with async processing. Filter spans by name and module tags before asserting.

### 8.1. Testing Event Listener Spans

If the notifications module listens to an event published by orders:
- Publish the event within an active trace.
- Confirm the listener is invoked and has a module entry observation if supported by instrumentation.
- For synchronous listeners, check trace/span relationships according to execution scope.
- For asynchronous listeners, verify the specific propagation mechanism through the executor or message transport.
- If the design starts a new trace, verify link/correlation per chosen semantics instead of forcing identical trace IDs.

An event publication counter only proves the event was published. It does not prove the listener ran, created a span, or finished successfully. Separate assertions are needed for listener invocation and exported spans.

## 9. Testing Propagation Over a Message Broker

HTTP propagation typically uses the traceparent header. With message brokers, trace context is usually injected/extracted in message headers by instrumentation or producer/consumer code.

An integration test should check:
- The producer writes trace context into message headers.
- The consumer extracts context before processing the message.
- The consumer span maintains a link to the propagated trace per instrumentation semantics.
- Correlation IDs in consumer logs point to the corresponding trace/span.
- Messages without tracing headers follow the policy for starting a new root trace or running untraced.

Do not assume every broker client propagates automatically. Check documentation and instrumentation for Kafka, RabbitMQ, or your broker in use. If injecting/extracting manually, use the tracer's propagator rather than parsing traceparent strings manually in business code.

## 10. Sampling and Test Determinism

Sampling decides which spans are recorded/exported. In production, sampling probability is usually below 1 to limit cost. That means exporter-based tests may miss spans if test configuration does not control sampling.

Rules:
- Set sampling probability = 1.0 in the test profile when asserting exported spans.
- Do not use that test configuration in production.
- Distinguish context propagation from span export: trace context can propagate even when a span is not recorded/exported.
- Never treat an absent span in the backend as proof that the request lacked trace context.
- When testing sampling itself, write dedicated sampler tests rather than letting random sampling affect other integration tests.

Tests must be deterministic: control sampling, exporters, executors, and request fixtures. Avoid relying on remote backends when the goal is verifying trace context inside the application.

## 11. Assertions to Use and Avoid

| Do check | Avoid checking |
| --- | --- |
| Trace ID remains identical across propagated boundaries | A single hard-coded random trace ID across all runs |
| New span ID when a new span is created | Identical span IDs across all modules |
| Parent/child relationship matches execution | Fixed span export ordering |
| Valid traceparent header | Comparing whole header strings containing random IDs |
| MDC is set in scope and restored after scope | MDC remaining populated after request completion |
| Module tags match module entry spans | Requiring every span to carry module tags |
| Consumer span appears when listener is actually instrumented | Treating event publication counter as listener success |
| Context does not leak between two tasks/requests | Using Thread.sleep to wait for async tasks |
| Sampling is controlled in tests | Relying on random production sampling |

## 12. Troubleshooting Failing Correlation Tests

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Incoming traceparent is ignored | Propagation type mismatch or server instrumentation disabled | Check management.tracing.propagation.type and tracing dependencies |
| Outbound trace ID differs from parent | HTTP client not using auto-configured builder or context inactive | Check RestClient/RestTemplate/WebClient builders and span scope |
| Missing traceparent header | Client observation/tracing instrumentation not wired to request | Check ObservationRegistry and client instrumentation |
| MDC lacks traceId/spanId | No active span, MDC integration disabled, or keys customized | Check current span and MDC configuration |
| MDC retains values after scope | Broken scope cleanup/context restoration or manual MDC.put | Check scope closing and thread reuse |
| Module entry span does not appear | Modulith observability disabled, call does not cross module API boundary, or sampling/exporter | Check instrumentation and span exporter |
| Listener span has different trace ID | Async context not propagated or listener creates a separate root trace | Check executor/message headers and tracing semantics |
| Flaky pass/fail tests | Non-deterministic sampling, async wait, or exporter | Set sampling 1.0, use Future/latch and in-memory exporter |
| Trace ID in logs but missing from trace backend | Span not sampled/exported, exporter error, or retention | Check sampling, exporter, and backend |
| Trace backend has span but logs lack correlation | Wrong logging pattern/MDC key or log pipeline parser error | Inspect raw logs and correlation pattern |

## 13. Integrating Tests into CI

A trace correlation test suite can be organized into groups:

1. **Unit tests:** verify code that creates spans or manages Tracer scopes properly.
2. **HTTP integration tests:** verify extracting traceparent and injecting context for outbound clients.
3. **MDC tests:** verify trace/span IDs are present inside scope and restored afterward.
4. **Async tests:** verify executors propagate context and do not leak context across tasks.
5. **Modulith tests:** verify module entry spans carry appropriate module tags.
6. **Event tests:** verify listeners actually run and tracing context follows intended semantics.
7. **Architecture tests:** ApplicationModules.verify() protects module boundaries; this is a separate architecture check, not a substitute for trace correlation tests.

In CI:
- Use a test profile with deterministic sampling and exporters.
- Use an in-memory exporter or mock HTTP server instead of depending on external tracing backends.
- Run async tests with explicit timeouts.
- Keep tests isolated to prevent MDC or context leaks between test cases.
- Never run tests relying on production sampling or retention.
- Capture span dumps/log output on test failure to aid diagnosis.

## 14. Checklist Before Completing Trace Correlation Tests

| Item | Passing condition |
| --- | --- |
| Tracing setup | Actuator and matching Micrometer Tracing bridge/starter |
| Sampling | 100% in tests when checking exported spans |
| Propagator | Tests use the same propagation format as the application |
| Incoming HTTP | traceparent extracted; trace ID preserved |
| Outgoing HTTP | traceparent injected; client span has its own ID |
| MDC | traceId/spanId accurate in scope and restored |
| Log output | Correlation pattern displays the right MDC keys |
| Async | Context propagated through explicitly configured executor |
| Module spans | Module identifier and invocation metadata verified |
| Event listener | Listener invocation asserted separately from publication |
| Exporter | Uses in-memory/test exporter with no remote backend dependency |
| Determinism | No hard-coded random IDs or Thread.sleep |
| CI | Tests include timeouts, cleanup, and failure diagnostics |

## 15. Takeaway

**Trace correlation must be verified at every boundary where context can be lost or altered.** Incoming HTTP must extract traceparent; outgoing HTTP must inject context; executors and message listeners need proper propagation; MDC must be populated inside the span scope and restored afterward.

In Spring Modulith, checking module entry spans by trace ID, span ID, and module tags confirms that module entry points appear in traces as expected. Event publication, listener invocation, and listener completion are distinct events, so separate assertions are needed for each condition.

Control sampling and exporters in tests, work with dynamic IDs while asserting relationships between them, and avoid depending on span order or arbitrary timing. Deterministic integration tests catch broken correlation early before operations teams have to investigate fragmented traces in production.

## References

- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Micrometer Tracing, sampling, propagation, and log correlation.
- [Micrometer Tracing — API](https://docs.micrometer.io/tracing/reference/api.html): Tracer, Span, and SpanInScope.
- [Micrometer Tracing — Sampling](https://docs.micrometer.io/tracing/reference/sampling.html): sampling decisions and sampler configuration.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module observations/spans and event publication metrics.
- [Spring Framework — Context Propagation](https://docs.spring.io/spring-framework/reference/integration/observability.html): observation context and propagation in Spring applications.
- [Spring Framework — ContextPropagatingTaskDecorator](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/task/support/ContextPropagatingTaskDecorator.html): propagating context across executor tasks.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): traceparent format and trace context propagation rules.
- [Spring Boot — Testing](https://docs.spring.io/spring-boot/reference/testing/index.html): integration testing and test support.

> **Version note:** Examples using RestClient.Builder and MockRestServiceServer apply to Spring Framework 6.1+; older projects can use RestTemplateBuilder/MockRestServiceServer. Sampling/propagation property names and MDC keys should be verified against your Spring Boot version. Collecting spans in tests depends on the tracer bridge; choose the matching exporter and do not assume all bridges expose the same API.
