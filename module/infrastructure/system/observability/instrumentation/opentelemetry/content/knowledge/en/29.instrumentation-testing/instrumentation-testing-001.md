# Acceptance Criteria for Telemetry Structure and Semantics

An OpenTelemetry pipeline is only useful when the collected data has the right structure and accurately describes what happened in the application. A trace may be exported successfully and still be wrong if a span lacks a parent, has the wrong Span Kind, or ends too early. A metric may appear in the backend and still be unusable if its unit, aggregation, or attributes are inconsistent. A log may contain an error message yet fail to help with investigation if it lacks Resource identity and trace context.

For Java/Spring Boot applications, instrumentation must be tested as part of the service's observable contract. This contract defines which spans, metrics, logs, and Resource attributes must appear; which values must be accurate; how signals relate to one another; and which data must never be emitted.

This lesson establishes acceptance criteria for telemetry structure and semantics, how to write automated tests using OpenTelemetry SDK testing utilities, how to test propagation and the Collector pipeline, and a checklist to avoid tests that merely assert "data exists" without verifying that the data is correct.

## 1. What does telemetry testing verify?

A good instrumentation test must answer four groups of questions:

1. **Structure:** Are there the right record types, the right Resource, the right Scope, the right span hierarchy, and the right metric/log fields?
2. **Semantics:** Do operation names, Span Kind, status, attributes, units, and aggregation accurately describe the business/technical behavior?
3. **Correlation:** Does context propagate across services and async boundaries? Are logs linked to the right trace/span? Do metrics retain exemplars if required?
4. **Safety and operations:** Are there no secrets or sensitive payloads; is cardinality controlled; and do export and shutdown behave appropriately?

Simply checking that the exporter returns success is not enough. Export success proves that a data transmission hop completed according to the exporter's contract; it does not prove that the telemetry content is accurate.

### 1.1. Testing layers

| Layer | Scope | Goal |
|---|---|---|
| Instrumentation unit test | A single method or operation | Verify spans, attributes, events, and status |
| Component test | A Spring bean or adapter | Verify instrumentation alongside component logic |
| Integration test | HTTP, JDBC, messaging, executor | Verify auto-instrumentation and context propagation |
| Collector pipeline test | OTLP receiver, processors, exporters | Verify data is retained, transformed, or filtered properly |
| End-to-end test | App to Collector and test backend | Verify the full path and queryability |
| Regression/contract test | Multiple application versions | Detect unintended schema and semantic changes |

You do not need an end-to-end test for every assertion. Unit tests are faster and easier to isolate; integration tests confirm framework wiring; end-to-end tests confirm components work together in a production-like topology.

## 2. Defining a telemetry contract before writing tests

A telemetry contract is the set of criteria that instrumentation must satisfy. The contract should describe critical operations, expected signals, required fields, and data rules.

Example for an order creation request:

~~~text
HTTP POST /orders
  |
  +-- Server span: POST /orders
        |
        +-- Business span: checkout.create-order
              |
              +-- Client span: inventory.reserve
              |
              +-- Client span: payment.authorize
              |
              +-- DB span: INSERT orders
~~~

A contract may require:

- An HTTP server span appears for requests selected for tracing.
- The business span is a child of the server span.
- Client spans have the proper parent within the business operation.
- The Resource identifies the checkout service and deployment environment.
- Payment failures are recorded with appropriate status/error attributes.
- Error logs include the Trace ID and Span ID of the active span.
- The request duration metric uses seconds as its unit and has bounded-cardinality dimensions.
- No tokens, request bodies, or sensitive payment data appear in telemetry.

### 2.1. Writing verifiable acceptance criteria

Criteria should describe what can be observed, not just general intent.

| Component | Acceptance criterion | Verification method |
|---|---|---|
| Server span | A span exists for the selected HTTP operation; has appropriate Span Kind | In-memory span exporter |
| Parent-child | Business span is a child of the server span | Compare Trace ID and parent Span ID |
| Client span | Dependency call is recorded with appropriate peer/service | HTTP client integration test |
| Resource | Stable service name and environment identity exist | Inspect Resource on SpanData/MetricData/LogRecord |
| Status | Technical errors are represented consistently with service policy | Test success and failure paths |
| Metrics | Instrument, unit, type, and attributes match contract | In-memory metric reader |
| Logs | Severity, body, and correlation fields are correct | In-memory log exporter or log appender test |
| Propagation | Trace context crosses HTTP/async boundaries | Two services or test server/client |
| Privacy | No secrets or forbidden payloads are emitted | Assertions across all attributes/body |
| Cardinality | No unique identifiers in metric dimensions | Inspect set of attribute keys/values |

### 2.2. Distinguishing required and optional fields

Not every span needs the exact same set of attributes. Classify them:

- **Required:** missing causes the test to fail.
- **Conditional:** required when a specific business or technical condition occurs.
- **Optional:** useful, but does not affect the core contract.
- **Forbidden:** must never be emitted.

Example:

| Field | Classification | Rule |
|---|---|---|
| service.name | Required | Stable per logical service |
| http.request.method | Required for HTTP spans | Standardized value |
| http.route | Required when framework resolves route | Route template, not a URL containing an ID |
| error.type | Conditional | Present when a classified error occurs |
| exception.message | Conditional/Restricted | Record only when policy allows |
| authorization header | Forbidden | Must not appear in any signal |
| user email | Forbidden or Restricted | Per system data policy |

The contract must clearly state which fields are allowed to be present. If you only check required fields and skip forbidden ones, tests may still pass even when telemetry leaks sensitive data.

## 3. Acceptance criteria for Resource and Instrumentation Scope

Resource describes the entity producing telemetry. Instrumentation Scope describes the library or instrumentation component emitting the data. These two concepts must be tested separately.

### 3.1. Resource identity

Resource attributes that typically need to be consistent:

- service.name
- service.namespace
- service.version
- deployment.environment.name
- cloud.region or k8s.cluster.name where applicable

Acceptance criteria:

1. `service.name` has a value and is stable across replicas of the same service.
2. `service.version` reflects the running build/release.
3. Environment is set according to a shared convention across environments.
4. Instance identity is placed in its own field, not replacing `service.name`.
5. The same Resource identity appears consistently across traces, metrics, and logs.

Do not use hostname, Pod UID, or request ID as `service.name`. If instances of one service each set a different `service.name`, dashboards and queries will fragment.

### 3.2. Instrumentation Scope

Scope typically holds the instrumentation library name and version. For example, a business library that creates custom spans can use its own scope name to distinguish them from spans created by the Java Agent.

Acceptance criteria:

- Scope name is stable and meaningful.
- Scope version reflects the instrumentation library version when available.
- Do not merge different instrumentations into a single scope of unclear origin.
- Do not use Scope instead of Resource to represent service identity.

When testing, check Scope on `SpanData` or metric/log data if the API and exporter test utilities expose it. Avoid hard-coding versions unrelated to the test's behavior.

## 4. Acceptance criteria for traces

A trace contract should verify span identity, hierarchy, timing, kind, status, and attributes.

### 4.1. Span name and Span Kind

Span names should describe a stable operation. For HTTP, prefer method and route template; avoid naming spans with URLs containing IDs or query strings.

Span Kind must reflect the role of the operation:

| Operation | Typical Span Kind |
|---|---|
| Receiving an HTTP request | SERVER |
| Sending an HTTP request | CLIENT |
| Receiving a message | CONSUMER |
| Sending a message | PRODUCER |
| Internal work within a service | INTERNAL |

Acceptance criteria:

- Span name is stable and contains no request ID or user ID.
- Span Kind matches the role.
- Server/client spans do not have swapped roles.
- Business spans have names describing the business operation.
- No duplicate spans describe the same operation simply due to having both auto and manual instrumentation.

### 4.2. Trace and parent relationship

Key assertions:

- Span has a valid Trace ID.
- Span ID is valid and unique within the same trace.
- Child span has the same Trace ID as its parent.
- Child's parent Span ID points to the proper parent span.
- Root span has no internal parent span.
- Remote parent context is marked and handled properly when the span starts from an external request.

Do not just count total spans. Two spans with the same name but different parents may be two valid operations; two spans describing the same call may indicate duplicate instrumentation. Tests should inspect the graph rather than only comparing counts.

### 4.3. Timing and lifecycle

Criteria:

- End time is not earlier than start time.
- Span ends when the operation actually finishes.
- Span ends even when an exception occurs.
- Async spans do not end immediately after submitting a task if the task is still running.
- No spans are left open indefinitely due to missing cleanup.
- Duration accurately reflects the chosen operation boundary.

Tests should not assert a fixed duration if the scheduler or system has variable latency. Check relational conditions instead, such as non-negative duration and span presence after task completion.

### 4.4. Status and exception semantics

Status should represent the operation outcome according to the defined policy. Do not mark every 4xx response as a system error if business logic treats it as a valid rejection; likewise, do not ignore a technical exception just because the final HTTP response was mapped to a different status.

A good contract clearly defines:

- Which errors set span status to `ERROR`.
- Which business errors only require a business result attribute.
- Whether exceptions are recorded.
- Which stable error classification `error.type` uses.
- Which stack traces/messages are allowed to be emitted.

Example:

~~~java
Span span = tracer.spanBuilder("checkout.create-order").startSpan();

try (Scope scope = span.makeCurrent()) {
    orderService.createOrder(command);
    span.setAttribute("checkout.result", "created");
} catch (PaymentTimeoutException error) {
    span.recordException(error);
    span.setAttribute("error.type", "payment_timeout");
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
~~~

This is an illustrative example. Specific status rules must match the operation's semantics and service policy.

### 4.5. Attributes and events

Verify:

- Keys follow semantic conventions when standard attributes exist.
- Values have the right type and meaning.
- Routes use templates.
- Status codes use numeric types per convention.
- No secrets, tokens, payloads, or forbidden identifiers are present.
- Attributes do not contain unbounded dynamic values in the span name.
- Events are added only at meaningful points in time.
- Exception events are not recorded repeatedly by accident.

Do not snapshot an entire `SpanData` and compare it byte-for-byte. Some fields such as timestamps and IDs change between runs. Assert the properties belonging to the contract.

## 5. Acceptance criteria for metrics

A metric contract must describe the name, instrument type, unit, aggregation, temporality, and dimensions.

### 5.1. Instrument type suited to the question

| Question | Typically suited instrument | Example |
|---|---|---|
| Total requests processed | Counter | `checkout.request.count` (custom example) |
| Request processing duration | Histogram | `checkout.request.duration` (custom example) |
| Number of currently running tasks | UpDownCounter or Observable Gauge depending on lifecycle | `worker.active` |
| Current observed value | Observable Gauge | `jvm.memory.used` |
| Cumulative total bytes | Counter | `checkout.db.bytes.read` (custom example) |

Counter fits monotonically increasing cumulative values. UpDownCounter fits values that can increase and decrease. Gauge reflects a value observed at a point in time. Histogram describes a distribution.

Do not use a Gauge instead of a Counter just because you want to see a single number. Instrument choice affects how the SDK aggregates and how the backend interprets data.

### 5.2. Name and unit

Criteria:

- Metric name describes the measured quantity.
- Unit is declared properly, e.g., `s`, `By`, or `{request}`.
- Do not encode the unit into the name if conventions require a separate unit field.
- Measured values use the right unit; do not mix milliseconds and seconds.
- Metric has a description helping operators understand how to read it.

For example, request duration is recorded in seconds. If code records milliseconds while the metric declares seconds, dashboards will be off by three orders of magnitude.

### 5.3. Attributes and cardinality

Metric attributes must be dimensions with a controlled set of values. The contract must forbid request ID, Trace ID, Span ID, user ID, order ID, and URL paths containing real IDs.

Example of reasonable dimensions:

~~~text
service.name = checkout
http.request.method = POST
http.route = /orders
http.response.status_code = 201
deployment.environment.name = production
~~~

Acceptance criteria:

- No unique identifiers in metric attributes.
- Route is a template.
- Error category uses a finite set of values.
- Do not use exception messages as a dimension.
- Number of attribute combinations stays within the defined budget.

### 5.4. Aggregation and temporality

For Counter/Sum, specify whether the metric is monotonic or non-monotonic and whether the backend expects cumulative or delta temporality. For Histogram, specify whether the aggregation and bucket boundaries match SLOs.

Tests should inspect the metric type and data after collection, rather than only checking that the metric name appears in the registry.

## 6. Acceptance criteria for logs

Logs need a stable structure, proper severity, and sufficient context to correlate with traces.

### 6.1. Log record structure

Fields commonly checked:

- Timestamp or event time.
- Observed time if used by the pipeline.
- Severity number/text.
- Body.
- Resource attributes.
- Instrumentation Scope.
- Log attributes.
- Trace ID and Span ID when the log is emitted inside a span context.

Not every log needs a Trace ID. Startup, scheduler, or system logs outside a request context may not belong to a trace. Tests must distinguish between cases with context and cases without context.

### 6.2. Severity and content

Severity must reflect the event level per application conventions. Do not log every business error at `ERROR` if the system considers it a valid outcome; likewise, do not downgrade the severity of an error that caused a request failure.

Body should be meaningful and avoid containing sensitive data. Attributes should have stable fields such as `error.type`, logger name, or controlled business outcomes.

### 6.3. Trace correlation

When a log is emitted inside an active span:

- The log's Trace ID equals the current span's Trace ID.
- The log's Span ID equals the current span's Span ID.
- Logs do not carry context from a previous request on a reused thread.
- Async logging does not lose or misassign context if the integration promises support.

When there is no active span, do not assign fabricated IDs. Test this negative case to prevent context leakage.

## 7. Acceptance criteria for context propagation

Propagation ensures services participating in the same request can be linked into a single trace.

### 7.1. HTTP propagation

For W3C Trace Context, verify:

- Client injects `traceparent` into outbound requests.
- Server extracts `traceparent` from inbound requests.
- Server span uses the same Trace ID as the client context.
- Server span has a parent corresponding to the remote Span ID.
- Trace flags are handled according to the sampler/propagator.
- `tracestate` is preserved per propagator rules when used.

Do not just check that the header exists. Verify the Trace ID and parent relationship after extraction.

### 7.2. Async propagation

Boundaries to check:

- `ExecutorService` and thread pools.
- `CompletableFuture`.
- Schedulers and background tasks.
- Message producers/consumers.
- Callbacks or reactive pipelines.

Tests must confirm that context is captured at submission and restored when the task runs, and that context is closed/restored after the task so it does not leak to subsequent work on the same thread.

### 7.3. Baggage and sensitive data

If using baggage, define which keys are propagated and across which services. Do not put credentials, personal data, or business payloads into baggage without a clear policy.

Acceptance tests should verify the baggage allowlist, size limits, and behavior when receiving disallowed keys.

## 8. Testing with OpenTelemetry SDK testing utilities

In unit tests, use in-memory exporters/readers to retrieve data directly in-process instead of sending it to a real backend. These utilities live in the corresponding testing artifact of the OpenTelemetry Java SDK; package names and APIs must match the project's dependency version.

### 8.1. Checking spans with InMemorySpanExporter

Illustrative example:

~~~java
InMemorySpanExporter exporter = InMemorySpanExporter.create();

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .addSpanProcessor(SimpleSpanProcessor.create(exporter))
    .build();

OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .build();

Tracer tracer = openTelemetry.getTracer("checkout-instrumentation");

Span span = tracer.spanBuilder("checkout.create-order")
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    orderService.createOrder(command);
} finally {
    span.end();
}

List<SpanData> spans = exporter.getFinishedSpanItems();

assertThat(spans).hasSize(1);
assertThat(spans.get(0).getName()).isEqualTo("checkout.create-order");
assertThat(spans.get(0).getKind()).isEqualTo(SpanKind.INTERNAL);

tracerProvider.close();
~~~

This is a testing skeleton; provide appropriate command and service fixtures. When using a Spring context, ensure the test SDK provider is injected into the bean under test and shut down after the test.

### 8.2. Checking parent-child relationships

Create a parent span, make it current, then invoke the operation that creates the child span. Verify:

~~~java
assertThat(child.getTraceId()).isEqualTo(parent.getTraceId());
assertThat(child.getParentSpanId()).isEqualTo(parent.getSpanId());
~~~

Accessor names depend on the data object type and version. The semantic assertion to verify is that the child shares the Trace ID and its parent Span ID points to the right parent.

### 8.3. Checking metrics with InMemoryMetricReader

The Metrics SDK provides an in-memory reader in its testing utilities to collect `MetricData` without a backend. A test should:

1. Create a `MeterProvider` with the test reader.
2. Create an instrument matching production.
3. Record input values.
4. Collect `MetricData`.
5. Assert metric name, description, unit, type, attributes, and aggregation.

Logic example:

~~~java
LongCounter requests = meter.counterBuilder("checkout.request.count")
    .setDescription("Number of checkout requests")
    .setUnit("{request}")
    .build();

requests.add(1, Attributes.of(
    AttributeKey.stringKey("http.request.method"), "POST"
));

MetricData data = metricReader.collectAllMetrics().stream()
    .filter(metric -> metric.getName().equals("checkout.request.count"))
    .findFirst()
    .orElseThrow();

assertThat(data.getName()).isEqualTo("checkout.request.count");
assertThat(data.getUnit()).isEqualTo("{request}");
~~~

The snippet illustrates the API; verify the exact package and methods of `InMemoryMetricReader` for the SDK version in use. Assert both datapoint values and attributes, not only metric metadata.

### 8.4. Checking logs

If using the OpenTelemetry Logs SDK, you can attach an in-memory log exporter in tests. If the application uses a Logback/Log4j2 bridge or Java Agent log instrumentation, test the appender/MDC at the actual integration layer running.

Assertions should check:

- Body and severity.
- Resource and Scope.
- Trace ID/Span ID inside an active span.
- Absence of fabricated correlation fields when outside a span.
- Absence of secrets in body or attributes.

Do not assume a Logback appender test and an OTLP log exporter test validate the same layer. Identify whether the test is verifying the logging framework, bridge, SDK, or export.

## 9. Testing Spring Boot integration

Instrumentation may work in unit tests yet fail to initialize properly in Spring Boot due to auto-configuration, bean lifecycle, or Java Agent settings.

### 9.1. Testing HTTP server spans

Use Spring Boot tests and an HTTP client to call the endpoint. After the request completes, read `SpanData` from the in-memory exporter and confirm:

- A server span exists for the request.
- The span name uses the route template.
- Span Kind is `SERVER`.
- HTTP method and status attributes are appropriate.
- Resource service identity is correct.
- Business spans sit under the server span if required by the contract.

### 9.2. Testing HTTP client spans

Mock or stand up a test downstream server. Call the client from the service under test and confirm:

- A client span exists.
- Span Kind is `CLIENT`.
- Context is injected into outbound headers.
- Downstream receives the same Trace ID.
- Timeout errors are represented according to the contract.
- No duplicate spans exist due to having both auto and manual instrumentation.

### 9.3. Testing database instrumentation

Use a test database instance or an appropriate mock layer. Verify that JDBC spans have accurate peer/database attributes as supported by the instrumentation. Do not assert literal SQL containing input values; prefer checking operation, database system, and sanitization policy.

### 9.4. Testing async context

Submit a task through an instrumented executor, record a span or log inside the task, and verify that the Trace ID matches the original trace and the parent relationship follows the design. After the task finishes, submit another independent task on the same pool and verify that the old context did not leak into the new task.

## 10. Testing the Collector pipeline and OTLP contract

Application unit tests do not verify that the Collector retains data. Separate integration tests are needed for the deployed Collector configuration.

### 10.1. Verifying receiver and export

Send a deterministic set of telemetry to the OTLP receiver in a test environment. Verify that the Collector receives all signals and that the test exporter or test backend receives the expected records.

### 10.2. Verifying processor behavior

For each processor, define inputs and expected outputs:

| Processor behavior | Input | Expected output |
|---|---|---|
| Resource normalization | Resource missing environment | Resource has environment per policy |
| Attribute redaction | Attribute containing synthetic secret | Secret removed or replaced with a safe value |
| Filter | Span belonging to an excluded operation | Span does not appear in output |
| Transform | Legacy attribute needing rename | Output has new key/value per rule |
| Batch | Multiple small records | Exporter receives batches per config |
| Tail sampling | Error traces and normal traces | Retained/dropped per defined policy |

Tests should not only verify record counts after a processor. Inspect transformed values and ensure the processor does not accidentally strip Resource, trace context, or exemplars that must be kept.

### 10.3. Verifying signals independently

Traces, metrics, and logs have separate pipelines. A passing traces configuration does not prove metrics/logs also pass. Create dedicated test data for each signal and test its corresponding receiver, processor, and exporter.

## 11. Testing sampling and export behavior

Sampling changes the set of spans recorded. Tests need to identify explicitly which sampler is under test.

### 11.1. Head sampling

Use a deterministic sampler in unit tests, such as `AlwaysOnSampler` or `AlwaysOffSampler`, to verify recording behavior. For ratio samplers, avoid testing with a tiny sample and expecting an exact ratio; statistical results require a sufficiently large sample size.

Verify parent-based behavior so child spans respect the parent sampling decision according to the contract.

### 11.2. Tail sampling

Tail sampling must be tested at the Collector integration layer because decisions occur after spans are received. Create sample traces with status `ERROR`, slow traces, and normal traces; verify the policy retains or drops them correctly.

Test complete traces spanning multiple spans and services, including cases where spans arrive late or are missing. Verify routing so spans of the same trace reach the same decision point when required by the architecture.

### 11.3. Batching, retry, and shutdown

Verify:

- Batch processor exports when the batch is full or the schedule delay expires.
- Queue overflow emits warning metrics/logs or drops data as designed.
- Retries apply only to recoverable errors per policy.
- Permanent errors do not cause infinite retry loops.
- Force flush/shutdown in tests completes within the timeout.
- No finished spans are lost during normal shutdown tests.

Do not use long fixed sleeps to wait for batches if the SDK provides `forceFlush` or test synchronization. Tests should be deterministic and avoid unnecessary timing dependencies.

## 12. Testing privacy, cardinality, and invalid data

Telemetry can contain sensitive information or generate high costs if attributes are uncontrolled. This is an acceptance criterion, not an optional review.

### 12.1. Forbidden data assertions

Create a test request containing synthetic secret markers in the authorization header, query string, or payload. After collecting telemetry, scan all:

- Span attributes and events.
- Metric attributes.
- Log bodies and attributes.
- Baggage.
- Resource attributes.

Verify the marker does not appear in any forbidden location. Use synthetic data; never put real secrets into test fixtures.

### 12.2. Cardinality guard

Send multiple requests with different IDs but the same route template. Verify that metric series/dimensions do not grow with request ID or entity ID.

For example, 1,000 order IDs on the same `/orders/{orderId}` route must still produce the same route dimension group, not 1,000 route values.

### 12.3. Attribute type and size

Verify attributes use the right types, do not exceed internal size limits, and do not contain unintended object serialization. If a truncation or drop policy exists, test boundary values to verify consistent behavior.

## 13. Comprehensive acceptance criteria checklist

The table below can serve as a review checklist prior to releasing instrumentation:

| Category | Required criterion | PASS condition |
|---|---|---|
| Resource | `service.name` and environment identity | Accurate and consistent across signals |
| Scope | Instrumentation library identity | Meaningful, does not replace Resource |
| Trace | Span name, kind, IDs, and hierarchy | Accurate operation and parent-child |
| Trace | Timing and lifecycle | Spans end on time, no leaks |
| Trace | Status/exception | Reflects outcome per policy |
| Trace | Attributes/events | Semantically valid, no forbidden data |
| Metrics | Name, type, unit, description | Matches contract |
| Metrics | Aggregation/temporality | Fits the question and backend mapping |
| Metrics | Dimensions/cardinality | No unique identifiers |
| Logs | Timestamp, severity, body, Resource | Accurate structure and content |
| Logs | Trace correlation | Trace ID/Span ID accurate with active context |
| Propagation | HTTP and async context | Continuous Trace ID/parent relationship |
| Collector | Processors and pipelines | Retains/transforms/filters per policy |
| Export | Retry, batch, flush | Meets reliability contract |
| Privacy | Secrets and sensitive payloads | No forbidden fields emitted |
| Operations | Queue, drop, error visibility | Signals exist to detect telemetry loss |

A release may accept missing optional criteria, but should not skip mandatory criteria for identity, semantics, privacy, and context propagation.

## 14. Organizing the test suite and avoiding brittle tests

Layer tests for fast feedback and easy diagnosis:

- Unit tests: verify manual instrumentation, attributes, status, and metric semantics.
- Spring component tests: verify dependency injection and lifecycle.
- Integration tests: verify HTTP/JDBC/messaging/async instrumentation.
- Collector tests: verify OTTL, sampling, routing, and exporters.
- End-to-end smoke test: confirm a single request produces correlated trace, metric, and log in a test backend.

Avoid:

- Comparing entire `SpanData` byte-for-byte.
- Asserting timestamps down to the nanosecond.
- Relying on span ordering when ordering is not part of the contract.
- Using long sleeps to wait for exporters.
- Coupling tests to unstable internal attribute names of a specific agent version.
- Only asserting span counts without checking parent, kind, and attributes.
- Running tests against a production backend or sending test telemetry to a real tenant.

Prefer asserting fields belonging to the semantic contract and using helpers to locate spans by stable name/attributes. When upgrading the Java Agent or OpenTelemetry SDK, run the contract suite to catch changes.

## 15. Hands-on exercise: testing checkout telemetry

A Spring Boot service has an order creation endpoint that calls inventory, payment, and a database. Build acceptance tests following these steps:

1. Define the Resource contract for `checkout` and the test environment.
2. Send a successful order creation HTTP request.
3. Verify the server span, business span, HTTP client spans, and DB span according to actual instrumentation topology.
4. Check Trace ID and parent Span ID across spans.
5. Check span kind, operation name, status, and semantic attributes.
6. Verify the request count metric increments by one and duration is recorded in seconds.
7. Verify metric attributes only use approved service, route, method, and status dimensions.
8. Emit a log inside the business span and check Trace ID/Span ID.
9. Send a request failing with payment timeout and verify exception/status per contract.
10. Send a request with a synthetic secret marker and verify the marker does not appear in telemetry.
11. Run an async test to confirm context propagates and does not leak to subsequent tasks.
12. Send telemetry through a test Collector pipeline and verify Resource/correlation fields remain intact.
13. Run sampling and shutdown tests to verify flush behavior.

The test report should record:

- Test case and contract verified.
- Signals/records collected.
- Key assertions.
- PASS/FAIL result.
- SDK/Agent/Collector versions.
- Unsupported or untested scenarios.

Do not mark a contract PASS merely because the exporter received records. Verify structure, semantics, relationships, and absence of forbidden data.

## Conclusion

Telemetry acceptance criteria must cover structure, semantics, Resource/Scope, span hierarchy, metric type/unit/aggregation, log structure, context propagation, privacy, and Collector/exporter behavior. Unit tests with in-memory exporters allow fast inspection of record content; Spring integration tests verify framework and async context; Collector/end-to-end tests verify data stays accurate through the pipeline. When the contract is expressed as clear assertions and run in CI, instrumentation changes or SDK/Agent upgrades can be evaluated on actual telemetry quality rather than merely on whether data was sent.
