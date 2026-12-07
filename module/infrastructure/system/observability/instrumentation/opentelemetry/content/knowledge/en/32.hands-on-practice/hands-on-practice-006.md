# Context Propagation Across Service Calls and Asynchronous Tasks

A request traversing multiple services typically produces several spans: a server span at the receiving service, a client span at the outbound caller, a server span at the downstream service, and internal spans for asynchronous work. To see them as a unified distributed trace, services must propagate Trace Context accurately across HTTP/message boundaries; within a single JVM, Context must be preserved when work moves to another thread or executor.

This hands-on lab builds a flow where `orders-api` calls `inventory-api`, then executes an audit task on a background executor. We will use the OpenTelemetry Java Agent to instrument HTTP servers and clients, W3C Trace Context to transmit `traceparent`, and the OpenTelemetry Context API to carry Context into asynchronous tasks. Logs in each operation will be checked to confirm matching Trace ID/Span ID values.

The goal is to trace a request end-to-end, pinpoint exactly where Context is lost, and verify Context restoration after task completion. This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, Hands-on Practice chapter; it connects concepts across spans, propagation, Java instrumentation, logging correlation, and end-to-end testing in Java/Spring Boot applications.

## 1. Expected Outcomes

Lab flow:

~~~mermaid
sequenceDiagram
    participant Client
    participant Orders as orders-api
    participant Inventory as inventory-api
    participant Executor as Audit executor
    Client->>Orders: POST /orders
    Note over Orders: Server span A
    Orders->>Inventory: GET /inventory/{sku}<br/>traceparent
    Note over Inventory: Server span B
    Inventory-->>Orders: Availability
    Orders->>Executor: Submit audit task with Context
    Note over Executor: Child span C
    Executor-->>Orders: Audit result
    Orders-->>Client: Order response
~~~

For a traced request, we expect:
- `orders-api` creates a server span.
- The HTTP client span in `orders-api` is a child of the server span.
- `inventory-api` extracts `traceparent` and creates a server span with the same Trace ID.
- The audit task runs on a different thread yet still receives the request's Context.
- The audit span has the same Trace ID and its parent is the captured active span.
- Logs emitted inside an active span carry Trace ID/Span ID when supported by logging integration.
- When the task finishes, old Context does not leak into subsequent tasks or requests.

When inspecting the trace, differing Span IDs are normal. What must be preserved is the shared Trace ID and accurate parent-child relationships.

## 2. Lab Architecture

We use three processes:
- `orders-api`: Spring Boot MVC, receives requests, calls inventory, and submits the audit task.
- `inventory-api`: Spring Boot MVC, exposes an inventory check endpoint.
- OpenTelemetry Collector: receives OTLP from both services and displays data in the debug exporter.

~~~mermaid
flowchart LR
    U["HTTP client"] --> O["orders-api :8080"]
    O -->|"HTTP + traceparent"| I["inventory-api :8081"]
    O -->|"Context.wrap(executor)"| A["Audit worker thread"]
    O --> C["OTLP gRPC :4317"]
    I --> C
    C --> D["Collector debug exporter"]
~~~

Use the Java Agent for both services to automatically instrument Spring MVC and the HTTP client. Use the Context API for application-managed executors if the agent/framework does not automatically propagate Context across that boundary. Do not add a second propagation mechanism for the same boundary when the agent already handles it; check actual instrumentation behavior before deciding.

### 2.1 Illustrative Project Structure

~~~text
otel-context-lab/
  collector/
    otelcol.yaml
  orders-api/
    src/main/java/.../OrdersController.java
    src/main/java/.../AuditService.java
    src/main/resources/application.yml
  inventory-api/
    src/main/java/.../InventoryController.java
    src/main/resources/application.yml
~~~

Both applications use compatible JDK and Spring Boot lines. Pin the versions of Spring Boot, OpenTelemetry Java Agent, and Collector in the lab so results are reproducible. The snippets below show the core parts; package names, DTOs, and dependency versions must be adapted to your actual project.

## 3. Starting the Collector for the Lab

Create `collector/otelcol.yaml`:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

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
~~~

This configuration receives traces over OTLP gRPC or HTTP and writes span details to the Collector logs. Use a Collector distribution containing the OTLP receiver and debug exporter; verify the components exist in the exact image/version being run. Expose receivers only on necessary interfaces within an isolated lab environment.

Start the Collector using this config file according to your environment's deployment method. Confirm the Collector starts and the receiver listens on port 4317 before starting the two applications.

### 3.1 Reading Output

In the debug exporter output, look for:
- Resource containing `service.name`.
- Span name and SpanKind.
- Trace ID, Span ID, Parent Span ID.
- HTTP attributes.
- Status and events, if present.

The debug exporter is a local testing sink, not a production storage backend. Do not enable dumping sensitive payloads in real environments.

## 4. Configuring the Two Spring Boot Services

Both services require:
- Spring Web MVC.
- OpenTelemetry Java Agent attached to the JVM.
- OTLP exporter pointing to the Collector.
- W3C Trace Context propagator.
- Distinct service identities.

Example environment for `orders-api`:

~~~bash
JAVA_TOOL_OPTIONS=-javaagent:/otel/opentelemetry-javaagent.jar
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=local,service.version=1.0.0
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
OTEL_TRACES_EXPORTER=otlp
OTEL_PROPAGATORS=tracecontext,baggage
OTEL_TRACES_SAMPLER=always_on
~~~

For `inventory-api`, keep the same endpoint but change the service name:

~~~bash
JAVA_TOOL_OPTIONS=-javaagent:/otel/opentelemetry-javaagent.jar
OTEL_SERVICE_NAME=inventory-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=local,service.version=1.0.0
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
OTEL_TRACES_EXPORTER=otlp
OTEL_PROPAGATORS=tracecontext,baggage
OTEL_TRACES_SAMPLER=always_on
~~~

`always_on` is only suitable for the lab so every trace can be easily observed. Production needs a sampling policy designed around traffic, errors, latency, and budget. If the applications run inside containers, `localhost` points to the container itself; replace the endpoint with a hostname or service name reachable from that container.

### 4.1 Role of the Java Agent

In the lab, the agent automatically instruments supported boundaries:
- Spring MVC server requests.
- HTTP client requests.
- Other libraries/frameworks depending on the agent version.

When a request arrives at `orders-api`, server instrumentation creates a server span and sets the current Context. When the controller calls an instrumented HTTP client, client instrumentation creates a client span and injects W3C Trace Context into the outbound request. `inventory-api` extracts the context and creates a downstream server span.

The list of supported instrumentations varies by Java Agent version and actual HTTP client library. If client or server spans are missing, check the agent compatibility matrix, client implementation, dependencies, and agent startup logs.

### 4.2 Avoiding Manual Spans That Duplicate Auto-Instrumentation

Do not manually create an additional server span wrapping the entire controller if the Java Agent already creates a server span. Manual spans should describe meaningful internal operations such as `orders.audit` or `inventory.reserve`.

If a single HTTP call produces two identical client spans, check whether both auto-instrumentation and custom instrumentation are applied to the same call.

## 5. Creating the Endpoint in inventory-api

Controller example:

~~~java
@RestController
@RequestMapping("/inventory")
public class InventoryController {
    private static final Logger log =
        LoggerFactory.getLogger(InventoryController.class);

    @GetMapping("/{sku}")
    public InventoryResponse check(@PathVariable String sku) {
        SpanContext context = Span.current().getSpanContext();

        log.info(
            "Inventory check; traceValid={}, sku={}",
            context.isValid(),
            sku
        );

        return new InventoryResponse(sku, true, 12);
    }
}
~~~

Illustrative DTO:

~~~java
public record InventoryResponse(
    String sku,
    boolean available,
    int quantity
) {}
~~~

The server span is created by the Java Agent when the request passes through Spring MVC. `Span.current()` checks the active span inside the controller. Logs do not need to manually concatenate Trace ID into the message if logging integration already puts correlation fields into MDC/LogRecord.

In production, evaluate data classification before logging `sku`; this example uses synthetic SKU codes for the lab.

## 6. Creating the HTTP Client in orders-api

Use a Spring-managed `RestTemplate`:

~~~java
@Configuration
public class HttpClientConfig {
    @Bean
    RestTemplate restTemplate(RestTemplateBuilder builder) {
        return builder
            .rootUri("http://localhost:8081")
            .build();
    }
}
~~~

Client calling inventory:

~~~java
@Service
public class InventoryClient {
    private final RestTemplate restTemplate;

    public InventoryClient(RestTemplate restTemplate) {
        this.restTemplate = restTemplate;
    }

    public InventoryResponse check(String sku) {
        return restTemplate.getForObject(
            "/inventory/{sku}",
            InventoryResponse.class,
            sku
        );
    }
}
~~~

When the agent has compatible instrumentation for this HTTP client path, the outbound call creates a client span and injects `traceparent`. Downstream server instrumentation extracts the header to continue the trace.

Do not inject a fake `traceparent` by copying the Trace ID into a custom header. If you must manage an uninstrumented HTTP transport manually, use OpenTelemetry `TextMapPropagator` to inject/extract compliant W3C formats; do not write a custom parser/formatter.

### 6.1 Observing traceparent Downstream

In the lab, you can temporarily inspect the inbound header:

~~~java
@GetMapping("/{sku}")
public InventoryResponse check(
    @PathVariable String sku,
    HttpServletRequest request
) {
    String traceparent = request.getHeader("traceparent");
    log.info("Received W3C trace context; present={}", traceparent != null);
    return new InventoryResponse(sku, true, 12);
}
~~~

This is a diagnostic variant replacing the `check` method in the earlier example; do not declare a second handler for the same route. Log only the presence of the header during testing—there is no need to write raw headers into production logs. `traceparent` carries technical identifiers; downstream code must use a propagator for extraction rather than merely inspecting the string.

## 7. Propagating Context Through an Asynchronous Executor

The thread-local Context of the request thread does not automatically appear on worker threads. When submitting a task, capture the current Context and wrap the executor.

Executor configuration:

~~~java
@Configuration
public class AsyncConfig {
    @Bean(destroyMethod = "shutdown")
    ExecutorService auditExecutor() {
        return Executors.newFixedThreadPool(4);
    }
}
~~~

Service executing the audit:

~~~java
@Service
public class AuditService {
    private static final Logger log =
        LoggerFactory.getLogger(AuditService.class);

    private final ExecutorService auditExecutor;
    private final Tracer tracer;

    public AuditService(
        ExecutorService auditExecutor,
        OpenTelemetry openTelemetry
    ) {
        this.auditExecutor = auditExecutor;
        this.tracer = openTelemetry.getTracer("orders.audit");
    }

    public CompletableFuture<String> recordAsync(String orderId) {
        Context requestContext = Context.current();
        Executor contextAwareExecutor =
            requestContext.wrap(auditExecutor);

        return CompletableFuture.supplyAsync(() -> {
            Span span = tracer.spanBuilder("orders.audit")
                .setParent(requestContext)
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();

            try (Scope scope = span.makeCurrent()) {
                log.info("Audit task started; orderId={}", orderId);
                return "recorded";
            } catch (RuntimeException error) {
                span.recordException(error);
                span.setStatus(StatusCode.ERROR);
                throw error;
            } finally {
                span.end();
            }
        }, contextAwareExecutor);
    }
}
~~~

There are two critical steps:
1. `Context.current()` captures Context on the request thread at task submission time.
2. `requestContext.wrap(auditExecutor)` makes that Context current while the executor runs the task and restores the previous Context after the task ends.

The `orders.audit` span sets its parent to the captured Context. Scope is closed automatically, and the span ends in `finally`. If the Java Agent or framework already propagates Context across this executor automatically, do not add a second wrapper; inspect the trace to verify there is only one expected parent-child relationship.

### 7.1 Why Capture Before Submitting?

Do not call `Context.current()` inside the worker and expect to obtain the original request's Context. A worker thread may hold a root Context or the Context of a previous task. You must capture on the submitting thread while the request span is still active.

Do not store Trace ID in a static variable. Concurrent requests would overwrite the value and attach logs/spans to the wrong trace.

### 7.2 Preventing Context Leakage Between Tasks

The Context wrapper sets Context for the duration of execution and restores the previous Context when the callback exits. This matters because thread pools reuse threads.

Test two consecutive tasks:
- Task A runs under request trace A.
- Task B runs under request trace B.
- Logs in A must have Trace ID A.
- Logs in B must have Trace ID B.
- Neither task inherits the Trace ID of the previous task.

## 8. Wiring the Flow in orders-api

The controller combines the HTTP call and the async task:

~~~java
@RestController
@RequestMapping("/orders")
public class OrdersController {
    private final InventoryClient inventoryClient;
    private final AuditService auditService;

    public OrdersController(
        InventoryClient inventoryClient,
        AuditService auditService
    ) {
        this.inventoryClient = inventoryClient;
        this.auditService = auditService;
    }

    @PostMapping
    public OrderResponse create(@RequestBody CreateOrderRequest request) {
        InventoryResponse inventory =
            inventoryClient.check(request.sku());

        if (!inventory.available()) {
            throw new ResponseStatusException(
                HttpStatus.CONFLICT,
                "Inventory unavailable"
            );
        }

        String auditResult = auditService
            .recordAsync(request.orderId())
            .join();

        return new OrderResponse(
            request.orderId(),
            inventory.sku(),
            auditResult
        );
    }
}
~~~

DTOs:

~~~java
public record CreateOrderRequest(
    String orderId,
    String sku
) {}

public record OrderResponse(
    String orderId,
    String sku,
    String auditStatus
) {}
~~~

In this example, the request waits for the audit task to finish so a complete, observable trace is formed before returning the response. In real systems, if auditing is background work that should not block the response, design a separate lifecycle and error handling; do not hold the request thread solely to wait for asynchronous work.

If `join()` throws `CompletionException`, handle the exception per application policy and retain the error span inside the task. Do not swallow exceptions just to make the request succeed while the background operation failed.

## 9. Verifying Log Correlation

With Logback, the pattern can print trace context from MDC if the active Java Agent or logging integration populates the corresponding keys:

~~~xml
<configuration>
  <appender name="CONSOLE" class="ch.qos.logback.core.ConsoleAppender">
    <encoder>
      <pattern>
        %d{HH:mm:ss.SSS} %-5level
        trace_id=%X{trace_id}
        span_id=%X{span_id}
        [%thread] %logger{36} - %msg%n
      </pattern>
    </encoder>
  </appender>
  <root level="INFO">
    <appender-ref ref="CONSOLE"/>
  </root>
</configuration>
~~~

MDC key names and behavior depend on the logging instrumentation and version. Verify actual output; the pattern only displays values already present in MDC and does not create Context itself. If the application uses the OTLP Logs API, the LogRecord must receive the current Context to populate its Trace ID/Span ID fields.

When checking:
- Logs in the `orders-api` controller have the request's Trace ID.
- Logs in `inventory-api` have the same Trace ID.
- Logs in the audit worker have the same Trace ID.
- Span IDs may differ depending on which span is active.
- Startup logs outside requests may lack Trace IDs; this is normal.

## 10. Running End-to-End Tests

Start in order:
1. Collector.
2. `inventory-api` on port 8081.
3. `orders-api` on port 8080.
4. Send a test request.

Example:

~~~bash
curl -X POST http://localhost:8080/orders   -H "Content-Type: application/json"   -d '{"orderId":"order-test-001","sku":"SKU-001"}'
~~~

Expected response contains the order ID, SKU, and audit status. Check the logs of both services and the Collector's debug exporter output.

### 10.1 Expected Trace Tree

A basic trace may have this structure:

~~~text
orders-api POST /orders                 SERVER
  ├── HTTP GET inventory-api            CLIENT
  │     └── inventory-api GET /inventory/{sku} SERVER
  └── orders.audit                      INTERNAL
~~~

The audit span becomes a child of the server span when Context is captured directly from the request. Client/server span relationships are produced by HTTP instrumentation and W3C propagation.

Exact span names depend on the Java Agent version and HTTP instrumentation. Verify Trace IDs and parent IDs rather than requiring span names to match the illustrative strings verbatim.

### 10.2 Cross-Checking IDs

In the Collector debug output:
- Locate the root server span of `orders-api`.
- Note the Trace ID and Span ID.
- Locate the client span to `inventory-api`; its Trace ID must match the root.
- Locate the server span of `inventory-api`; its Trace ID must match the root.
- Locate the `orders.audit` span; its Trace ID must match the root.
- The audit span's Parent Span ID must be the captured active span.

If downstream has a different Trace ID, check `traceparent`, propagators, and HTTP instrumentation. If the async span has a new Trace ID, check Context capture and executor wrapping.

## 11. Unit Testing Context Propagation

You can test the Context API independently of Spring Boot using `InMemorySpanExporter`. Illustrative JUnit example:

~~~java
@Test
void asyncTaskKeepsParentTrace() throws Exception {
    InMemorySpanExporter exporter = InMemorySpanExporter.create();

    SdkTracerProvider provider = SdkTracerProvider.builder()
        .addSpanProcessor(SimpleSpanProcessor.create(exporter))
        .build();

    Tracer tracer = provider.get("context-test");
    ExecutorService pool = Executors.newSingleThreadExecutor();

    Span parent = tracer.spanBuilder("request").startSpan();
    String parentTraceId = parent.getSpanContext().getTraceId();
    String parentSpanId = parent.getSpanContext().getSpanId();
    List<SpanData> spans;
    boolean parentEnded = false;

    try {
        try (Scope scope = parent.makeCurrent()) {
            Context captured = Context.current();
            Executor wrapped = captured.wrap(pool);

            CompletableFuture<Void> task = CompletableFuture.runAsync(() -> {
                Span child = tracer.spanBuilder("async.work")
                    .setParent(captured)
                    .startSpan();
                try (Scope childScope = child.makeCurrent()) {
                    assertEquals(
                        parentTraceId,
                        Span.current().getSpanContext().getTraceId()
                    );
                } finally {
                    child.end();
                }
            }, wrapped);

            task.get(5, TimeUnit.SECONDS);
        }
        parent.end();
        parentEnded = true;
        spans = exporter.getFinishedSpanItems();
    } finally {
        if (!parentEnded) {
            parent.end();
        }
        pool.shutdown();
        provider.close();
    }

    assertEquals(2, spans.size());

    SpanData childData = spans.stream()
        .filter(span -> span.getName().equals("async.work"))
        .findFirst()
        .orElseThrow();

    assertEquals(parentTraceId, childData.getTraceId());
    assertEquals(parentSpanId, childData.getParentSpanId());
}
~~~

This illustrative test requires importing the corresponding JUnit, SDK, trace, and concurrency classes. In a complete test, read exported spans before closing the exporter/provider if the test exporter in your SDK version does not retain results after shutdown; always shut down the provider and executor in cleanup even if assertions fail.

### 11.1 Control Test Without Wrapping the Executor

Write a separate test submitting a task directly to an executor without a Context wrapper. When the thread carries no other Context, the child span can become a root span. The control test demonstrates the difference made by capturing and wrapping.

Do not assume the control test will always produce a different Trace ID in every environment if an agent or framework auto-instruments executors. Run the test under an isolated SDK configuration or disable auto-instrumentation for the boundary under test so results are deterministic.

## 12. Testing Errors and Exceptions

Create a downstream branch that returns an error or throws an exception:
- Inventory service returns 503.
- The client span is marked as error per instrumentation/version.
- The inventory server span has the corresponding status.
- The controller handles the exception per HTTP mapping.
- The async span records the exception/status if the audit task fails.

Example in a manual span:
- Call `span.recordException(error)`.
- Set `span.setStatus(StatusCode.ERROR)`.
- Do not ignore exceptions and return a fake success.

Not every business error needs to mark the span ERROR. For instance, `inventory unavailable` as a business outcome can be represented via status/attributes according to an agreed convention. Define the policy before writing assertions.

## 13. Testing Common Propagation Failures

| Lab Modification | Symptom | Where to Check |
|---|---|---|
| Remove Java Agent from inventory-api | Missing downstream server span | Agent startup and server instrumentation |
| Disable W3C propagator | Downstream does not continue Trace ID | `OTEL_PROPAGATORS`, inbound/outbound context |
| Use uninstrumented HTTP client | Missing client span or header | Client library support |
| Submit task to bare executor | Async span becomes root or logs lack IDs | Context capture/wrapper |
| Capture Context after leaving request scope | Context no longer holds expected parent | Submission timing |
| Fail to close Scope | Context may leak across threads | `try-with-resources` |
| End span before task runs | Parent lifecycle behaves unexpectedly | Task ownership and completion |
| Wrap executor twice | Confusing trace topology or duplicate instrumentation | Agent/framework vs. custom wrapper |
| Sampler drops trace | Trace missing even though logs show IDs | Sampling policy and exporter |

Change one factor at a time to pinpoint the cause. After each experiment, restore the standard configuration and re-run the happy path.

## 14. Baggage: Controlled Metadata Propagation

Baggage can carry key/value pairs across service boundaries alongside Context, but it does not replace Trace Context. Use it only for small, necessary, permitted metadata such as non-sensitive routing hints.

Do not put access tokens, passwords, emails, session IDs, or sensitive business data into baggage. Baggage can traverse multiple services and header boundaries; enforce allowlists, size limits, and inbound validation.

If the lab does not need baggage, do not add it merely to complicate trace context. Trace Context via `traceparent` is sufficient to prove distributed trace relationships.

## 15. Verifying Consistency Under Concurrent Requests

Context propagation must remain accurate per request even when multiple requests run concurrently. Perform:
- Send multiple requests with distinct synthetic order IDs.
- Spawn an async task for each request.
- Record Trace ID/Span ID in both the controller and worker.
- Cross-reference order IDs with Trace IDs.
- Confirm no task picks up the Context of another request.

Do not use order ID or user ID as metric labels. In the lab, synthetic order IDs may be logged or attached to attributes in a controlled manner for cross-checking, but production requires data classification and minimization.

### 15.1 Checking Cleanup

After a task finishes, execute a task without a parent Context and verify that it does not inherit the previous task's trace. Use a single-threaded pool in tests to force two tasks to reuse the same worker thread; this easily exposes un-restored Context or MDC.

## 16. Integration Testing in CI

A solid test suite may include:

| Test Type | Scope | Assertion |
|---|---|---|
| Unit | Context + executor wrapper | Child retains Trace ID/Parent ID |
| MVC integration | orders-api controller | Server span is created |
| HTTP integration | orders-api calling inventory-api | Client/server spans share Trace ID |
| Async integration | CompletableFuture/executor | Async span has right parent |
| Logging integration | Logback/OTel bridge | Logs carry Trace ID/Span ID when expected |
| Negative test | Unwrapped Context | Parent lost per test fixture |
| Concurrency test | Concurrent requests | No cross-contamination |
| Failure test | Downstream/worker error | Error/status and exceptions are accurate |

In CI, use an in-memory exporter or an isolated test Collector. Do not depend on a production backend. Pin agent, SDK, and Collector versions to prevent results from shifting when dependencies update.

## 17. Troubleshooting by Context-Loss Point

~~~mermaid
flowchart TD
    A["No unified trace found"] --> B{"Does orders-api have a server span?"}
    B -->|No| C["Check Java Agent / Spring MVC"]
    B -->|Yes| D{"Is there a client span?"}
    D -->|No| E["Check HTTP client instrumentation"]
    D -->|Yes| F{"Does inventory-api share Trace ID?"}
    F -->|No| G["Check traceparent / propagator"]
    F -->|Yes| H{"Does async span share Trace ID?"}
    H -->|No| I["Check Context capture / executor wrap"]
    H -->|Yes| J["Check log correlation and parent IDs"]
~~~

### 17.1 Missing Server Span

- Confirm the agent JAR is loaded.
- Inspect startup logs.
- Verify Spring MVC instrumentation is supported.
- Confirm the endpoint actually passes through the instrumented framework.
- Check whether the sampler dropped the span.

### 17.2 Missing Client/Server Relationship

- Verify the client implementation is instrumented by the agent.
- Check whether the outbound request carries `traceparent`.
- Check whether gateways/proxies preserve the header.
- Verify downstream uses W3C Trace Context.
- Confirm downstream does not manually create a root span.

### 17.3 Missing Async Span Correlation

- Capture Context immediately at submit time.
- Use a Context-wrapped executor.
- Set parent from the captured Context.
- Use `try-with-resources` to close `Scope`.
- Ensure the span ends when the task completes.
- Check whether the agent/framework already performs auto-propagation to avoid duplicate wrapping.

### 17.4 Spans Exist but Logs Lack IDs

- Confirm the logger executes while a span is active.
- Check MDC/logging integration.
- Check appender/JSON encoder configuration.
- If using OTLP Logs, check top-level Trace ID/Span ID fields on the LogRecord.
- Inspect async Context and MDC cleanup.

## 18. Completing the Lab and Cleaning Up

After verification:
- Stop both Spring Boot services.
- Shut down the executor and wait for tasks to finish.
- Ensure providers/SDK shut down along the application lifecycle.
- Stop the Collector.
- Delete fixtures/test data if required by the environment.
- Remove debug exporters/log dumps from non-lab configurations.
- Restore sampling policies appropriate for the deployment environment.

Do not leave `always_on`, detailed debug exporters, or raw header logging enabled in production simply because they were helpful in the lab.

## 19. Acceptance Checklist

### HTTP Propagation
- [ ] `orders-api` creates a server span.
- [ ] HTTP client creates a client span.
- [ ] `traceparent` is injected and extracted.
- [ ] `inventory-api` server span shares the Trace ID.
- [ ] Parent Span ID is accurate.

### Async Context
- [ ] Context is captured before submitting the task.
- [ ] Executor is wrapped or framework propagation is verified.
- [ ] Async span shares the Trace ID and has the proper parent.
- [ ] Scope is closed via `try-with-resources`.
- [ ] Span ends inside `finally`.
- [ ] Context is restored after the task.
- [ ] Concurrent requests do not mix Contexts.

### Logs and Errors
- [ ] Logs inside active spans carry Trace ID/Span ID when expected.
- [ ] Logs outside requests are allowed to lack IDs.
- [ ] Async logs preserve the proper Context.
- [ ] Exceptions are recorded and status follows policy.
- [ ] No raw secrets or sensitive baggage are logged.

### Operations
- [ ] Collector receives traces from both services.
- [ ] Service Resource identities are distinct and accurate.
- [ ] Test sampling uses a deterministic policy in the lab.
- [ ] Agent/SDK/Collector versions are pinned.
- [ ] Regression tests cover HTTP and async boundaries.
- [ ] Debug configuration is removed from production.

This practice demonstrates that distributed tracing requires both inter-process propagation and intra-process Context propagation. The Java Agent handles supported HTTP boundaries; W3C Trace Context carries Trace ID/Span ID via `traceparent`; the Context API propagates request context across application-managed executors and asynchronous tasks. By verifying Trace ID, Parent Span ID, log correlation, and cleanup in end-to-end tests, development teams can pinpoint exactly where traces break and maintain continuity across requests, downstream services, and background work.
