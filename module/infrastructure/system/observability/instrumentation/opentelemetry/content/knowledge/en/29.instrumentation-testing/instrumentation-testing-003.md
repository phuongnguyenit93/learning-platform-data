# Testing Span Name, Parent, Kind, Attributes, and Status

Instrumentation testing needs to confirm that trace data accurately describes the running operation. A span may be created and exported successfully yet still be semantically wrong: its name contains per-request IDs, a client span carries kind `SERVER`, the parent is lost during async execution, attributes use inconsistent keys, or business failures are not reflected in status.

For Java/Spring Boot applications, tests should cover both spans created by application code and spans automatically created by the Java Agent or framework instrumentation. Key checks include span name, parent-child relationships, span kind, Resource and instrumentation scope, attributes, events, status, exception recording, and propagation across HTTP or executors. Test assertions should be grounded in semantic conventions and avoid coupling to implementation details that are not part of the application contract.

This lesson walks through using the OpenTelemetry Java SDK and `InMemorySpanExporter` to verify `SpanData` with JUnit, testing root/local/remote parents, distinguishing span kinds, verifying attributes and status, testing context propagation in synchronous and asynchronous flows, and extending to Java Agent and HTTP instrumentation testing via an OTLP test receiver.

## What needs to be verified in a valid span?

A span is a unit of work with start/end times, identifiers, a relationship to a trace, and descriptive metadata. When testing, do not merely assert that a span exists. Verify the elements that give the span meaning:

| Component | Test question |
|---|---|
| Name | Does the name describe a stable operation without dynamic IDs? |
| Trace ID / Span ID | Does the span have valid identifiers and belong to the expected trace? |
| Parent | Is the span a root or does it have the right parent for the call flow? |
| Span kind | Does `SERVER`, `CLIENT`, `INTERNAL`, `PRODUCER`, or `CONSUMER` match the role? |
| Resource | Does the span belong to the right service, instance, and environment? |
| Instrumentation scope | Was the span created by the expected instrumentation/library? |
| Attributes | Are required semantic attributes present with the right types and values? |
| Events / links | Are exceptions, events, or link relationships recorded properly? |
| Status | Does `UNSET`, `OK`, or `ERROR` reflect the operation outcome? |
| Timing | Did the span end with a valid duration? |

~~~mermaid
flowchart TD
    A["Execute request or operation"] --> B["Instrumentation creates span"]
    B --> C["Span is ended"]
    C --> D["Test exporter collects SpanData"]
    D --> E["Assert name and kind"]
    D --> F["Assert trace and parent"]
    D --> G["Assert Resource and attributes"]
    D --> H["Assert events and status"]
    E --> I["Test pass/fail"]
    F --> I
    G --> I
    H --> I
~~~

Tests must distinguish between three outcomes:

- No span: instrumentation did not run, sampler dropped the span, or execution bypassed the instrumented path.
- Span exists but content is wrong: name, parent, kind, attributes, or status are incorrect.
- Span is correct in the SDK but missing in the backend: export error, Collector issue, downstream sampling, or backend query issue; this is an integration concern distinct from direct SDK assertions.

## Span naming conventions

Span names should be concise, stable, and describe the operation. Names should not include per-request data, as that hinders querying and creates excessive distinct values.

| Names to avoid | Better names | Reason |
|---|---|---|
| `GET /orders/ORD-91823` | `GET /orders/{orderId}` | Use route template instead of concrete ID |
| `load-user-8721` | `user.load` | Stable operation name |
| `SELECT * FROM orders WHERE id=91823` | `SELECT orders` | Do not embed SQL parameters in name |
| `payment-5500-2026-12-05` | `payment.authorize` | Do not put transaction IDs or timestamps in name |
| `POST /checkout?session=abc` | `POST /checkout` | Strip query strings and session data |

For HTTP server spans, names typically combine the method and route template per semantic conventions, such as `GET /orders/{orderId}`. When the framework does not provide a route template, avoid falling back to a raw URL containing path parameters or query strings. For client spans, names should reflect the appropriate operation/target per the instrumentation's convention.

For database spans, use operation/table or a stable operation name per database semantic conventions. Do not put raw SQL containing literals, user values, or secrets into span names. For internal spans, choose a verb + business object name such as `inventory.reserve` or `invoice.calculate`.

### Verifying stable names

Tests should check exact names per the application's instrumentation contract:

~~~java
assertEquals("GET /orders/{orderId}", spanData.getName());
~~~

If testing the Java Agent or third-party library instrumentation, names may evolve across instrumentation versions and semantic convention migrations. In such cases, pin versions in test fixtures or assert more stable properties; avoid overly broad assertions that let any name pass.

In addition to matching the name, you can assert that the name does not contain dynamic identifiers:

~~~java
assertFalse(spanData.getName().contains("ORD-91823"));
assertFalse(spanData.getName().contains("?session="));
~~~

Do not use overly loose regexes like "name contains GET" as proof that a span is right. A span with a roughly matching name can still represent the wrong operation or route.

## Distinguishing SpanKind

`SpanKind` describes a span's role in communication and processing:

| Kind | Role | Example |
|---|---|---|
| `INTERNAL` | Internal work within a service | Price calculation, stock check |
| `SERVER` | Receiving a synchronous request from another component | Spring MVC controller handling an HTTP request |
| `CLIENT` | Sending a request to another service or dependency | HTTP client calling inventory service, JDBC client |
| `PRODUCER` | Emitting a message or dispatching async work | Publishing an event to Kafka |
| `CONSUMER` | Receiving/processing a message or async work | Consumer processing an event from Kafka |

Do not infer kind from span name alone. A span named `GET /orders/{orderId}` is usually `SERVER` if representing an inbound request, but may be `CLIENT` if describing an outbound HTTP call. Tests must verify both name and kind.

Example creating an internal span:

~~~java
Span span = tracer.spanBuilder("inventory.reserve")
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();
try (Scope scope = span.makeCurrent()) {
    reserveStock();
} finally {
    span.end();
}
~~~

An HTTP server span created by framework instrumentation typically has kind `SERVER`. Do not manually create a duplicate span for the same function if the Java Agent already creates the server span; instead, test that the automatically created span has the right kind and attributes.

## Testing with InMemorySpanExporter

For manual instrumentation using the OpenTelemetry SDK, `InMemorySpanExporter` collects finished `SpanData` without needing a Collector or backend. Add the test dependency with the same version as the application's OpenTelemetry SDK artifacts:

~~~xml
<dependency>
  <groupId>io.opentelemetry</groupId>
  <artifactId>opentelemetry-sdk-testing</artifactId>
  <scope>test</scope>
</dependency>
~~~

Manage versions consistently using the OpenTelemetry BOM or project dependency management. Do not mix different versions of API, SDK, and SDK testing.

Setting up the exporter and tracer provider for tests:

~~~java
class SpanInstrumentationTest {
    private InMemorySpanExporter exporter;
    private SdkTracerProvider tracerProvider;
    private Tracer tracer;

    @BeforeEach
    void setUp() {
        exporter = InMemorySpanExporter.create();
        tracerProvider = SdkTracerProvider.builder()
            .addSpanProcessor(SimpleSpanProcessor.create(exporter))
            .build();

        OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
            .setTracerProvider(tracerProvider)
            .build();

        tracer = openTelemetry.getTracer("com.example.orders", "1.0.0");
    }

    @AfterEach
    void tearDown() {
        tracerProvider.close();
        exporter.close();
    }
}
~~~

`SimpleSpanProcessor` exports immediately when a span ends, which is convenient for small unit tests. In production, `BatchSpanProcessor` is typically used to batch exports and reduce overhead. Do not use `SimpleSpanProcessor` in production just to make testing easier.

After invoking the instrumented code, retrieve the finished spans:

~~~java
List<SpanData> spans = exporter.getFinishedSpanItems();
assertEquals(1, spans.size());
SpanData spanData = spans.get(0);
~~~

`InMemorySpanExporter` only sees spans exported to this exporter. It does not test a Java Agent running in another JVM, Collector configuration, or backend ingestion. For manual SDK code, this directly verifies `SpanData`; for auto-instrumentation, use an appropriate test receiver.

## Checking name, kind, attributes, and status

A test for a manually instrumented HTTP operation:

~~~java
@Test
void recordsExpectedServerSpan() {
    Span span = tracer.spanBuilder("GET /orders/{orderId}")
        .setSpanKind(SpanKind.SERVER)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("http.request.method", "GET");
        span.setAttribute("http.route", "/orders/{orderId}");
        span.setAttribute("http.response.status_code", 200L);
    } finally {
        span.end();
    }

    SpanData data = exporter.getFinishedSpanItems().get(0);
    assertEquals("GET /orders/{orderId}", data.getName());
    assertEquals(SpanKind.SERVER, data.getKind());
    assertEquals("GET", data.getAttributes()
        .get(AttributeKey.stringKey("http.request.method")));
    assertEquals("/orders/{orderId}", data.getAttributes()
        .get(AttributeKey.stringKey("http.route")));
    assertEquals(200L, data.getAttributes()
        .get(AttributeKey.longKey("http.response.status_code")));
    // Successful HTTP server spans normally keep status UNSET.
    assertEquals(StatusCode.UNSET, data.getStatus().getStatusCode());
}
~~~

This example uses current HTTP semantic attributes. Key names and data types must match the semantic conventions and instrumentation version used by the application; do not swap in legacy keys just to make tests pass. If using automatic instrumentation, inspect the actual output of the pinned dependency/agent version.

### Checking Resource and instrumentation scope

`SpanData` also contains Resource and instrumentation scope. You can verify service identity:

~~~java
assertEquals(
    "orders",
    data.getResource().getAttribute(AttributeKey.stringKey("service.name"))
);
~~~

Checking scope helps identify which library or instrumentation module created the span. With a manual tracer registered with a clear name/version, assertions can verify scope name/version using the active SDK API. With the Java Agent, scope is usually determined by the instrumentation module; use it to diagnose span origin, but avoid coupling an entire test suite to internal names prone to change unless that is part of the application's contract.

Resource describes the service/process emitting telemetry, while attributes describe the operation. Do not attach order IDs or user IDs to Resource just to make assertions easier to filter; per-request values belong in the appropriate scope and per data policy.

## Checking parent-child relationships

Child spans must retain the parent's Trace ID and record the correct Parent Span ID. Test relationships by ID rather than relying solely on export order.

~~~java
@Test
void childSpanHasExpectedParent() {
    Span parent = tracer.spanBuilder("orders.handle")
        .setSpanKind(SpanKind.SERVER)
        .startSpan();

    try (Scope scope = parent.makeCurrent()) {
        Span child = tracer.spanBuilder("inventory.reserve")
            .setSpanKind(SpanKind.CLIENT)
            .startSpan();
        child.end();
    } finally {
        parent.end();
    }

    List<SpanData> spans = exporter.getFinishedSpanItems();
    SpanData parentData = spans.stream()
        .filter(s -> s.getName().equals("orders.handle"))
        .findFirst().orElseThrow();
    SpanData childData = spans.stream()
        .filter(s -> s.getName().equals("inventory.reserve"))
        .findFirst().orElseThrow();

    assertEquals(
        parentData.getSpanContext().getTraceId(),
        childData.getSpanContext().getTraceId()
    );
    assertEquals(
        parentData.getSpanContext().getSpanId(),
        childData.getParentSpanContext().getSpanId()
    );
}
~~~

Tests should also verify that a root span has no valid parent:

~~~java
assertFalse(rootData.getParentSpanContext().isValid());
~~~

If the child span has a different Trace ID from the parent, context was not propagated properly or the code started a new root span. If the Parent Span ID does not match, check the active scope, start/end order, and span creation inside callbacks/executors.

### Remote parent from traceparent

When a service receives an HTTP request from an upstream service, the parent may be a remote `SpanContext` extracted from W3C Trace Context. Tests should verify:

- The server span's Trace ID matches the upstream Trace ID.
- The Parent Span ID matches the Span ID in the inbound `traceparent`.
- The remote sampled flag is preserved or handled per the configured sampler policy.
- Invalid headers do not fabricate a fake parent.

Do not only assert that Trace IDs match. The Parent ID confirms the span links directly to the intended upstream span.

Example constructing a remote parent in a unit test without an HTTP server:

~~~java
String upstreamTraceId = "4bf92f3577b34da6a3ce929d0e0e4736";
String upstreamSpanId = "00f067aa0ba902b7";
SpanContext remoteParent = SpanContext.createFromRemoteParent(
    upstreamTraceId,
    upstreamSpanId,
    TraceFlags.getSampled(),
    TraceState.getDefault()
);
Context remoteContext = Context.root().with(Span.wrap(remoteParent));

Span server = tracer.spanBuilder("GET /orders/{orderId}")
    .setSpanKind(SpanKind.SERVER)
    .setParent(remoteContext)
    .startSpan();
server.end();

SpanData data = exporter.getFinishedSpanItems().get(0);
assertEquals(upstreamTraceId, data.getSpanContext().getTraceId());
assertEquals(upstreamSpanId, data.getParentSpanContext().getSpanId());
assertTrue(data.getParentSpanContext().getTraceFlags().isSampled());
~~~

This test verifies a directly supplied remote parent. Integration tests with the W3C propagator are still needed to test valid header parsing and behavior on malformed headers.

## Checking span status and exceptions

Span status has three main states:

| Status | Meaning | What to verify |
|---|---|---|
| `UNSET` | Instrumentation has not explicitly set status | Do not interpret as an error or explicit success |
| `OK` | Operation is explicitly confirmed successful | Set only when operation semantics require it |
| `ERROR` | Operation failed per its semantics | Verify error, exception event, and that description leaks no sensitive data |

When an exception occurs, instrumentation can record an exception event and set status to `ERROR`:

~~~java
Span span = tracer.spanBuilder("payment.authorize").startSpan();
try (Scope scope = span.makeCurrent()) {
    authorizePayment();
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR, "payment authorization failed");
    throw error;
} finally {
    span.end();
}
~~~

Tests can verify status and event:

~~~java
SpanData data = exporter.getFinishedSpanItems().get(0);
assertEquals(StatusCode.ERROR, data.getStatus().getStatusCode());
assertTrue(data.getEvents().stream()
    .anyMatch(event -> event.getName().equals("exception")));
~~~

Do not assert the full exception message if it could contain tokens, SQL parameters, emails, or user data. Check exception type and necessary redacted attributes. Do not set `ERROR` mechanically for every HTTP 4xx; apply status rules per HTTP/RPC/database semantic conventions and client/server roles.

Status `UNSET` does not mean the span is incomplete. Many valid spans remain `UNSET` when no explicit status is needed. Tests should verify behavior against the operation contract rather than forcing every span to `OK`.

## Checking events and links

Attributes describe the span; events mark a point in time during the span; links represent a relationship to another span without creating a parent-child hierarchy.

Cases to check:

- Exception event is recorded once when an error actually occurs.
- Event name is stable and timestamp falls within the span's time range.
- Event attributes contain no secrets or sensitive payloads.
- Links point to a valid `SpanContext` and the right trace when processing messages/batches from multiple sources.
- Do not create an event for every log line if doing so adds unnecessary data volume.

In messaging, a consumer processing a batch may relate to multiple producer spans. Depending on semantics, links may be more appropriate than forcing every message into a single parent. Tests should confirm the chosen relationship and expected link count.

## Checking attributes against semantic conventions

Attributes need standard keys, proper data types, and normalized values. Examples:

| Category | Example attribute | Type/value to check |
|---|---|---|
| HTTP | `http.request.method` | String such as `GET`, `POST` |
| HTTP | `http.route` | Route template, not raw path with ID |
| HTTP | `http.response.status_code` | Integer status code |
| Network/server | `server.address` | Normalized hostname or address per convention |
| Database | `db.system.name` | Database system name per convention |
| Database | `db.operation.name` | Stable operation name |
| Error | `error.type` | Error category with controlled value domain |

Semantic conventions can evolve across versions and go through migration periods. When upgrading the Java Agent or instrumentation libraries, check schema URLs, old/new attribute names, and compatibility settings. Tests should pin dependency versions so convention changes are reviewed intentionally.

### Checking data that should not appear

A good instrumentation test also checks for the absence of disallowed data:

~~~java
assertNull(data.getAttributes()
    .get(AttributeKey.stringKey("authorization")));
assertNull(data.getAttributes()
    .get(AttributeKey.stringKey("user.email")));
assertFalse(data.getName().contains("session="));
~~~

The key names here are examples per application policy. Check span attributes, event attributes, and exception messages; sensitive data can surface in multiple places.

Avoid putting request IDs, user IDs, or raw URLs into metric labels. On spans, high-cardinality attributes can still increase index size and backend cost, so record them only when there is a clear investigative purpose and appropriate access control.

## Checking context propagation over HTTP

HTTP propagation tests should verify both injection and extraction:

1. An active span is injected into an outbound request.
2. The request contains a valid W3C-formatted `traceparent`.
3. The receiving service extracts the remote context.
4. The new server span shares the Trace ID and has the corresponding Parent Span ID.
5. Outbound requests do not inadvertently forward baggage or sensitive headers outside the allowlist.

Example testing the W3C propagator with a `Map` carrier:

~~~java
Map<String, String> headers = new HashMap<>();
TextMapSetter<Map<String, String>> setter = Map::put;
TextMapGetter<Map<String, String>> getter = new TextMapGetter<>() {
    @Override
    public Iterable<String> keys(Map<String, String> carrier) {
        return carrier.keySet();
    }

    @Override
    public String get(Map<String, String> carrier, String key) {
        return carrier.get(key);
    }
};

TextMapPropagator propagator = W3CTraceContextPropagator.getInstance();
propagator.inject(contextWithCurrentSpan, headers, setter);
Context extracted = propagator.extract(Context.root(), headers, getter);
SpanContext extractedSpan = Span.fromContext(extracted).getSpanContext();

assertTrue(headers.containsKey("traceparent"));
assertEquals(expectedTraceId, extractedSpan.getTraceId());
assertEquals(expectedSpanId, extractedSpan.getSpanId());
~~~

This tests the propagator independently of an HTTP server/client. Integration tests still need real requests through client/server instrumentation to prove interceptors/filters invoke the propagator at the right time. Do not only check that the header exists; verify the parent in the receiving service's `SpanData`.

## Checking context in asynchronous tasks

A common bug is a parent span ending before an async task runs, or an executor failing to carry `Context` from the request thread to the worker thread. Tests should create a parent span, capture context, execute a callback on another executor, and verify that the child span still belongs to the same trace.

~~~java
ExecutorService pool = Executors.newSingleThreadExecutor();
try {
    Span parent = tracer.spanBuilder("orders.handle").startSpan();
    try (Scope scope = parent.makeCurrent()) {
        Runnable task = Context.current().wrap(() -> {
            Span child = tracer.spanBuilder("inventory.lookup").startSpan();
            child.end();
        });
        pool.submit(task).get();
    } finally {
        parent.end();
    }
} finally {
    pool.shutdown();
}
~~~

In practice, ensure the parent does not end before the child completes if the operation contract requires the parent to encompass async work. For long-running callbacks, message queues, or detached tasks, links may be needed instead of parent-child. Test both lifecycle and trace relationship; a matching Trace ID alone does not prove timing and operation semantics are right.

## Testing Java Agent and auto-instrumentation

`InMemorySpanExporter` works when the test owns the SDK and exporter. The Java Agent manages its own provider/exporter inside the instrumented JVM, so test code cannot simply grab the agent's in-memory exporter by creating a separate SDK.

To test the Java Agent:

1. Run the test application in a separate JVM with the exact Java Agent JAR.
2. Configure the agent to send OTLP to an isolated test receiver or Collector.
3. Send real HTTP requests or execute real database operations in the test.
4. Collect spans at the receiver and inspect name, kind, parent, attributes, and status.
5. Pin the agent version, framework version, and semantic convention settings.
6. Shut down the application gracefully to flush data before ending the test.

The test receiver can be a test Collector instance, a mock OTLP receiver, or an isolated test backend. Never send test telemetry to a production backend. With a test Collector instance, keep configuration minimal: an OTLP receiver and a suitable exporter/debug sink for the test harness to retrieve records.

### Testing HTTP server/client spans

An integration test can send a request through a Spring Boot embedded server to an endpoint that calls a downstream mock server:

| Expected span | Kind | Expected parent | Key checks |
|---|---|---|---|
| `GET /orders/{orderId}` | `SERVER` | Remote parent or root per test | Route template, method, status |
| HTTP client call | `CLIENT` | Server span | Destination and client operation |
| `inventory.lookup` | `INTERNAL` | Server/client operation per code | Business name and attributes |

Do not hard-code Span IDs because every run generates new IDs. Store `SpanData` by name/operation and compare parent relationships using IDs captured from that same run. If multiple spans share a name, use kind, instrumentation scope, Resource, and parent to distinguish them.

### Testing database instrumentation

For JDBC/R2DBC instrumentation, verify:

- A client span exists for the instrumented database operation.
- Kind is `CLIENT` per instrumentation.
- The span belongs to the trace of the request calling the database.
- Database system/operation/namespace attributes have appropriate values.
- Raw SQL, bind parameters, or credentials are not emitted if forbidden by policy.
- Span status/error reflects database failures per semantic conventions.

Do not assert exact SQL text if the driver/instrumentation may normalize or reformat it across versions. Prioritize semantic attributes and data-safe behavior.

## Testing parent, kind, and status with a test matrix

A minimal test suite should cover:

| Scenario | Parent | Kind | Status / assertions |
|---|---|---|---|
| Root operation | No valid parent | `INTERNAL` or `SERVER` per role | Span ends |
| HTTP inbound | Remote parent or root | `SERVER` | Method, route, response status |
| HTTP outbound | Current server/internal span | `CLIENT` | Right parent, right destination |
| Database call | DB-calling operation | `CLIENT` | DB semantic attributes |
| Message publish | Producer context | `PRODUCER` | Message destination and correlation |
| Message consume | Remote context or links | `CONSUMER` | Parent/link per messaging model |
| Successful operation | Operation's parent | `INTERNAL` | Status per convention |
| Failed operation | Operation's parent | `INTERNAL`/`CLIENT`/`SERVER` | `ERROR` and exception event if appropriate |
| Async callback | Captured context or link | Kind per operation | Parent/trace relation preserved |

For each test, include assertions on Resource and scope when part of the contract. Do not force every instrumentation to emit the exact same span name or attribute set if semantic conventions allow differences by framework/protocol.

## Avoiding flaky tests

The following assertions often make tests brittle without increasing confidence:

- Comparing Span ID or Trace ID against a fixed string.
- Relying on span order in the exporter instead of ID relationships.
- Asserting exact numeric duration.
- Asserting every span has status `OK`.
- Asserting every HTTP 4xx is `ERROR` without checking conventions.
- Coupling tests to full stack traces or full exception messages.
- Asserting internal agent attributes not part of semantic conventions or the application contract.
- Running tests with a random sampler and expecting identical span counts.

Instead:

- Capture the parent's ID within the same test run and compare against it.
- Check valid start/end timestamps and positive duration.
- Use a deterministic sampler in unit tests.
- Locate spans by name/kind/scope and verify counts per operation.
- Pin dependency/agent versions in integration tests.
- Wait for the receiver to receive complete batches with a bounded timeout, not overly long fixed sleeps.
- Use test request fixtures and non-sensitive data.

## Distinguishing sampler drops from missing instrumentation

If a span does not appear, check the sampler before concluding instrumentation failed. An `AlwaysOff` sampler drops root spans; a `ParentBased` sampler makes decisions based on the remote parent. In unit tests making specific assertions, use a deterministic sampler such as `AlwaysOn` or a custom test sampler.

For Java Agent integration tests, configure the sampler explicitly via agent settings and send remote sampled flags intentionally. Test both sampled and not-sampled cases if the application relies on remote parents. Do not use a raw span count alone as proof of complete instrumentation when sampling is enabled.

## Reading failures when assertions fail

| Failed assertion | Common cause | Investigation |
|---|---|---|
| Missing span | Agent/SDK not initialized, sampler dropped, or export not flushed | Check startup logs, sampler, and exporter |
| Unexpected name | Raw path route, different framework convention, or version migration | Check semantic conventions and instrumentation version |
| Wrong kind | Asserting the wrong span or custom span set wrong kind | Distinguish inbound/outbound and match by scope/parent |
| Invalid parent | Context not made current or not propagated across executor | Check `Scope`, `Context.wrap`, and propagation |
| Same Trace ID but wrong Parent ID | Span attached to wrong parent or created in another context | Compare Span ID and Parent Span ID on each span |
| Missing attribute | Unsupported instrumentation, dropped by filter/view, or framework lacks route | Check instrumentation module and pipeline |
| Wrong attribute type | Convention/version mismatch or code used wrong type | Check `AttributeKey` and semantic convention |
| Status still `UNSET` | Instrumentation does not set status or test over-expects | Clarify operation's status contract |
| Missing exception event | Exception caught and not recorded, or error not rethrown | Check exception handling and event policy |
| Duplicate spans | Java Agent and manual instrumentation both create span for one operation | Pick one layer to own instrumentation |
| Fails only in async | Context not captured or parent ended too early | Check executor wrapping and lifecycle |

When tests fail only in CI, compare JVM version, agent JAR, framework dependencies, environment variables, test parallelism, and shutdown timing. Do not fix flakiness by setting infinite timeouts or removing critical parent/status assertions.

## Instrumentation acceptance checklist

- Verify span name describes a stable operation without dynamic IDs or query strings.
- Verify `SpanKind` matches the role: `SERVER`, `CLIENT`, `INTERNAL`, `PRODUCER`, or `CONSUMER`.
- Verify Trace ID and Parent Span ID for root, local parent, and remote parent.
- Verify Resource service identity and instrumentation scope where needed.
- Verify semantic attributes have accurate keys, types, and route templates.
- Verify events, links, and exception recording per operation.
- Verify status `UNSET`/`OK`/`ERROR` per semantics rather than imposing mechanically.
- Verify no tokens, cookies, PII, or sensitive payloads are emitted.
- Test W3C `traceparent` inject/extract and context propagation across executors.
- Use `InMemorySpanExporter` for manual SDK unit tests.
- Use an OTLP test receiver for Java Agent/auto-instrumentation integration tests.
- Use deterministic samplers and dynamic IDs in assertions.
- Pin SDK/agent/framework versions to control convention migrations.
- Check shutdown/flush so test results are not read before spans finish.
- Keep test telemetry isolated; never send to production.

Span testing is valuable when it verifies the meaning of the data: stable names, accurate kinds, proper parent chains, attributes conforming to semantic conventions, and status reflecting operation outcomes. `InMemorySpanExporter` directly verifies manual SDK code; test receivers verify the Java Agent and real OTLP pipelines. Combining both layers, asserting on `SpanContext` relationships rather than fixed IDs, and explicitly testing async context will catch instrumentation defects early before they corrupt production traces.

## References

- OpenTelemetry Java, Instrumentation API: https://opentelemetry.io/docs/languages/java/instrumentation/
- OpenTelemetry Java, SDK configuration: https://opentelemetry.io/docs/languages/java/configuration/
- OpenTelemetry specification, Traces API: https://opentelemetry.io/docs/specs/otel/trace/api/
- OpenTelemetry semantic conventions: https://opentelemetry.io/docs/specs/semconv/
