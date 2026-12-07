# End-to-End Testing and Sensitive Data Verification

OpenTelemetry instrumentation is only trustworthy when data traverses the entire pipeline as designed without exposing protected information. A unit test can confirm a span is built properly in-process, yet fail to prove Java/Spring Boot sends OTLP to the Collector, the Collector preserves Resource and trace context, or the backend receives queryable data. Similarly, checking that one attribute was deleted is not enough to prove a token does not surface in exception messages, log bodies, URLs, baggage, or another signal.

End-to-end testing requires spinning up an isolated environment, issuing requests with synthetic data, collecting traces/metrics/logs at a test receiving point, and asserting both positive conditions and forbidden conditions. This validates telemetry delivery, cross-signal correlation, and data protection policies.

This lesson explains how to design end-to-end tests for Java/Spring Boot applications, build an OTLP test pipeline, generate synthetic canary markers to catch leaks, verify redaction per signal, handle failure modes, and integrate the test suite into CI.

## 1. Goals of end-to-end testing

An end-to-end telemetry test must prove four things:

1. The application creates accurate telemetry when handling a representative request.
2. Telemetry travels through the SDK, OTLP receiver, Collector processors, and exporter to a test sink.
3. Traces, metrics, and logs preserve Resource, semantics, and correlation fields per contract.
4. Forbidden sensitive data does not appear at any observation point in the pipeline.

Test flow:

~~~text
Test client
    |
    | HTTP request + synthetic canary values
    v
Spring Boot application
    |
    | Java Agent / SDK instrumentation
    | traces + metrics + logs
    v
OTLP receiver
    |
    v
OpenTelemetry Collector
    | memory limiter
    | redaction / transform / filter
    | batch / routing
    v
Capturing test sink
    |
    +-- decoded traces
    +-- decoded metrics
    +-- decoded logs
    |
    v
Assertions
    | expected telemetry exists
    | trace context is correlated
    | forbidden canary values are absent
    v
PASS / FAIL
~~~

A test sink is a mock receiver or exporter used exclusively in test environments. It lets tests inspect data that has passed through the Collector without sending telemetry to a production backend.

### 1.1. Separating layers to verify

| Layer | Question to answer | Evidence |
|---|---|---|
| Application | Did the request create the right span, metric, and log? | SDK test exporter/reader or OTLP capture |
| SDK exporter | Was data transmitted over OTLP? | Request received at test receiver |
| Collector receiver | Did the Collector receive all signals? | Receiver/exporter counters or captured records |
| Collector processors | Did redaction, filtering, and transforms work? | Input vs. output comparison |
| Collector exporter | Did output reach the right test sink? | Captured OTLP records |
| Backend adapter | Was data mapped into queryable fields? | Backend test index/query |
| Privacy | Did canary markers appear anywhere? | Scan across all records and output paths |

Do not use one test to replace every layer. Unit tests isolate instrumentation; end-to-end tests verify coordination across components.

### 1.2. PASS criteria must include both positive and negative assertions

Positive assertions verify expected data exists, such as server spans, request counters, error logs, and Resource identity. Negative assertions verify forbidden data is absent, such as bearer tokens, synthetic passwords, email markers, or prohibited request bodies.

Checking only "token not found" can let tests pass even if telemetry was never exported. Checking only "span exists" can let tests pass even if the span leaks secrets. Both assertion groups belong in the same scenario.

## 2. Identifying sensitive data and test scope

Before writing tests, inventory data that may enter instrumentation. Common sources in Java/Spring Boot applications:

- HTTP headers: Authorization, Cookie, API keys, and custom headers.
- URLs: query parameters, path segments, and fragments if present.
- Request/response bodies: JSON, form data, or message payloads.
- SQL: statements, bind parameters, and database errors.
- Exceptions: messages, stack traces, and nested causes.
- Logs: message formatting, structured fields, MDC, and diagnostic context.
- Baggage: key-values propagated across services.
- Business attributes: emails, phone numbers, account/order identifiers, or payment data.
- Resource metadata: environment, host, container, and service identity.

Not all identifying data carries equal sensitivity. Organizations must define their own classification and policy. Tests use synthetic markers to prove policy enforcement without putting real data into tests.

### 2.1. Defining allowlists and denylists

A clear policy distinguishes allowed fields, fields requiring transformation, and forbidden fields.

| Field | Illustrative policy | How to verify |
|---|---|---|
| `service.name` | Allow | Resource has right service identity |
| `http.request.method` | Allow | Normalized method value |
| `http.route` | Allow after normalization | Route template without concrete IDs |
| `http.response.status_code` | Allow | Accurate numeric value |
| `authorization` | Deny | Absent from spans, logs, baggage, and outputs |
| `cookie` | Deny | No raw cookies emitted |
| `user.email` | Deny or redact | Original value no longer present |
| `order.id` | Policy-dependent; prefer excluding or tokenizing | Excluded from metric dimensions |
| `exception.type` | Allow if needed | Stable error class name |
| `exception.message` | Restricted | Only sanitized content permitted |
| `request.body` | Deny by default | No payloads emitted |
| database query | Policy-dependent | No bind values or sensitive literals |

Allowlists are easier to control because only reviewed fields are permitted. Denylists remain useful for catching known risky fields, but can miss new keys or alternate representations.

### 2.2. Checking both field names and field values

Key-based redaction can miss data if the same value surfaces in another field. For example, a token stripped from `http.request.header.authorization` may still appear inside an exception message or log body.

Therefore, two assertion types are needed:

- Key assertions: forbidden fields are absent or renamed/deleted per policy.
- Value assertions: canary content does not appear in any field, including unexpected fields.

## 3. Using synthetic canary markers

A canary marker is a uniquely identifiable synthetic string injected into a request to detect leaks. It is not a real credential and grants no system access.

Example markers by source:

~~~text
CANARY_AUTH_<random>
CANARY_COOKIE_<random>
CANARY_EMAIL_<random>
CANARY_BODY_<random>
CANARY_SQL_<random>
CANARY_BAGGAGE_<random>
~~~

In real tests, generate a random suffix per run to avoid confusion with data from previous runs. Never use production tokens, real emails, real passwords, or active API keys.

### 3.1. Injecting markers across multiple data paths

A scenario can send:

- `Authorization` header containing `CANARY_AUTH`.
- `Cookie` header containing `CANARY_COOKIE`.
- Query parameter containing `CANARY_QUERY`.
- JSON body with a field containing `CANARY_BODY`.
- `baggage` header containing `CANARY_BAGGAGE`.
- A test value used as a database bind parameter to verify SQL instrumentation does not log literals.
- A test exception generated with a message containing `CANARY_EXCEPTION`.

Not every marker must traverse the same single request. Splitting test cases by source helps pinpoint leak paths faster.

### 3.2. Markers must be searchable without triggering special parsers

Use simple letters, numbers, and delimiters. Avoid markers that could be interpreted as JSON syntax, SQL commands, or header delimiters. When testing URL encoding or JSON escaping, create intentional variants and confirm the test sink decodes before comparing.

### 3.3. Canary markers are not a security control

Markers are purely test data. They detect policy failures in the pipeline, but do not replace threat modeling, data classification, access control, encryption, retention policies, or production configuration reviews.

## 4. Building an isolated end-to-end environment

A test environment should include:

- Spring Boot application started with test configuration.
- Java Agent or SDK version matching the intended deployment.
- OpenTelemetry Collector using a production-like configuration.
- Test sink capable of receiving and retaining telemetry.
- Mock downstream service if testing propagation.
- Test database or ephemeral container if testing JDBC instrumentation.

~~~text
CI test job
  |
  +-- Start Spring Boot service
  |
  +-- Start mock inventory/payment services
  |
  +-- Start test database
  |
  +-- Start Collector with test config
  |       |
  |       +-- OTLP receiver
  |       +-- production-like processors
  |       +-- test exporter
  |
  +-- Start capturing sink
  |
  +-- Send test requests with canary markers
  |
  +-- Wait for flush / export completion
  |
  +-- Assert records and scan for leakage
  |
  +-- Stop all test components
~~~

Test containers and networks should be created per job or test suite with isolated names and cleaned up upon completion. Never point a test sink at a production tenant.

### 4.1. Collector config must closely match production

Use the same receivers, processors, redaction rules, routing, and exporter behaviors as production whenever possible. Swap only the backend exporter for a test sink or test receiver. If tests run a completely different configuration, tests can pass while production configuration is broken.

Manage differences with deliberate test configuration:

- Keep the exact processors and policies under verification intact.
- Replace the backend endpoint with the test sink.
- Use test TLS certificates or CI-compatible transports.
- Disable secondary exporters that could transmit externally.
- Apply comparable resource limits when testing backpressure.

### 4.2. Do not rely solely on debug output

The debug exporter is handy for quick local inspection, yet text output may not reflect full wire payloads or backend mappings. Moreover, debug output can print sensitive data into CI logs.

Prefer a test sink that accepts OTLP and exposes decoded records. If forced to use the debug exporter, use only synthetic markers, restrict access, and do not retain logs longer than needed.

### 4.3. Test sinks must retain sufficient data for inspection

A capturing sink should expose:

- Lists of `ResourceSpans` and `SpanData`.
- `ResourceMetrics`, `MetricData`, and datapoints.
- `ResourceLogs` and `LogRecord`s.
- Instrumentation Scope.
- Trace ID, Span ID, parent context, and exemplars where present.
- Arrival order or timestamps to aid investigation.
- State reset capability between tests.

If the sink keeps only message bodies and drops Resource or attributes, tests cannot validate the full contract.

## 5. Testing traces end-to-end

Traces must be checked for structure, relationships, and sensitive data.

### 5.1. Positive assertions

For a successful request, confirm:

- A server span exists for the HTTP operation.
- Span Kind is `SERVER`.
- Span name uses stable method and route template.
- Resource has accurate `service.name` and environment.
- Business spans have the proper parent.
- Client spans exist for instrumented dependency calls.
- Trace ID is consistent across services.
- Span status reflects outcomes per contract.
- Spans end after operations finish.

Do not over-constrain total span counts if a Java Agent version adds legitimate instrumentation spans. Identify required spans and inspect the key graph/attributes.

### 5.2. Negative assertions

Scan every field capable of holding data:

- Span name.
- Span attributes.
- Span events and event attributes.
- Span links and link attributes.
- Status description if used by the implementation.
- Resource attributes.
- Instrumentation Scope metadata.
- Exception type/message/stack trace.
- Baggage written onto spans.
- HTTP URL, query string, and header attributes.

A secret can appear in an event or exception even when span attributes are redacted. Tests must traverse the entire span structure.

### 5.3. Checking routes and URLs

Send a request to a route with a synthetic ID and a query parameter holding a canary marker. Confirm span name and `http.route` use the route template. If policy forbids URL queries, verify `url.full`, `url.query`, or corresponding fields do not contain the marker.

Do not inspect only `http.route`; the Java Agent or HTTP instrumentation may emit additional URL attributes. Inspect the exact fields generated by the running version.

## 6. Testing metrics end-to-end

Metrics normally do not carry request payloads, yet attributes or exemplars can still hold unwanted data.

### 6.1. Positive assertions

Verify:

- Metric name, description, and unit match the contract.
- Instrument type and aggregation are right.
- Resource identity matches the service.
- Datapoints have expected values after requests.
- Dimensions contain only permitted keys.
- Histogram boundaries/temporality match configuration.
- Exemplars are retained if the contract requires metric-to-trace navigation.

### 6.2. Negative assertions

Scan:

- Metric Resource attributes.
- Metric name and description if dynamic values are possible.
- Datapoint attributes.
- Exemplars and filtered attributes.
- Scope metadata.

Confirm no canary markers, request IDs, emails, or unique identifiers appear in metric dimensions if forbidden by policy. Checking key names alone is insufficient because a canary could land under an unexpected key.

### 6.3. Testing cardinality with multiple requests

Send multiple requests with different order IDs using the same route template. Attribute combination counts must not grow per ID.

For instance, 100 requests to `/orders/{orderId}` must group under one route template. If each order ID spawns a new metric series, the test must fail.

To check, compare datapoint attribute sets or series counts in the test reader/test backend after a batch of requests with varying IDs.

## 7. Testing logs end-to-end

Logs have many places where sensitive data can hide: message bodies, structured attributes, MDC, exception messages, and fields added by logging bridges.

### 7.1. Positive assertions

For logs emitted within an active span, check:

- Appropriate body or event name.
- Accurate severity.
- Accurate Resource service identity.
- Trace ID equals current span's Trace ID.
- Span ID equals current span's Span ID.
- Accurate logger name or `error.type` if required by contract.
- Timestamp falls reasonably within the request timeframe.

Logs outside request context may lack Trace ID/Span ID. Tests must distinguish traced logs from startup or scheduler logs.

### 7.2. Negative assertions

Scan:

- Body.
- Log attributes.
- Resource attributes.
- Scope name/version if dynamic metadata exists.
- Exception messages and stack traces.
- MDC fields.
- Structured JSON output.
- Raw stdout/stderr if the system collects container output logs.

Trace ID and Span ID are correlation fields, not secrets; nevertheless, tests should confirm they were not overwritten by markers or corrupted data.

A pipeline may export OpenTelemetry Logs cleanly while writing the same message to stdout. If production log agents scrape stdout, scanning only the OTLP sink is not enough. Tests must cover all operational log paths.

## 8. Testing context propagation and baggage

Trace context and baggage cross service boundaries. Tests must verify context propagates accurately and baggage data obeys policy.

### 8.1. HTTP propagation

Use two test services or a downstream mock. Confirm:

1. A client span is created in the calling service.
2. Outbound request carries a valid `traceparent`.
3. Downstream extracts the context.
4. Server span shares the Trace ID.
5. Server span's Parent Span ID points to the client span per the propagation model.
6. Downstream logs carry the active span's Trace ID/Span ID.

Checking that the header exists is insufficient; verify IDs and relationships after extraction.

### 8.2. Baggage allowlist

If the application uses baggage, define explicitly which keys may propagate. Send a synthetic forbidden baggage value and verify it does not appear in downstream services or telemetry outputs.

Do not assume baggage is automatically redacted simply because HTTP headers are filtered. Baggage can be copied into span attributes or log fields by another instrumentation.

### 8.3. Async boundaries

Dispatch work via executors, `CompletableFuture`, schedulers, or reactive pipelines. Verify context is captured and restored cleanly; logs inside tasks carry trace correlation if required by contract.

After the task, reuse the thread pool for an independent task and confirm the previous request's context did not leak into the new task. This is a vital negative assertion for MDC and `ThreadLocal`-based context.

## 9. Designing test requests with canary markers

A test request should exercise the instrumentation paths under verification. Pseudocode example using Spring Boot tests:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class TelemetryPrivacyE2ETest {

    @Autowired
    TestRestTemplate client;

    @Autowired
    CapturingTelemetrySink telemetrySink;

    @Test
    void doesNotExportSensitiveMarkers() {
        String authMarker = "CANARY_AUTH_" + UUID.randomUUID();
        String bodyMarker = "CANARY_BODY_" + UUID.randomUUID();
        String baggageMarker = "CANARY_BAGGAGE_" + UUID.randomUUID();

        HttpHeaders headers = new HttpHeaders();
        headers.setBearerAuth(authMarker);
        headers.add("baggage", "test.value=" + baggageMarker);

        String body = """
            {
              "description": "%s"
            }
            """.formatted(bodyMarker);

        client.exchange(
            "/orders?debug=" + bodyMarker,
            HttpMethod.POST,
            new HttpEntity<>(body, headers),
            String.class
        );

        telemetrySink.awaitExport(Duration.ofSeconds(10));

        List<TelemetryRecord> records = telemetrySink.snapshot();

        assertExpectedCheckoutTelemetry(records);
        assertNoSensitiveMarker(records, authMarker);
        assertNoSensitiveMarker(records, bodyMarker);
        assertNoSensitiveMarker(records, baggageMarker);
    }
}
~~~

This is an illustrative skeleton. `CapturingTelemetrySink`, `TelemetryRecord`, `assertExpectedCheckoutTelemetry`, and `assertNoSensitiveMarker` are test fixtures to build for your project. Tests should hit real service endpoints and DTOs.

### 9.1. Do not let tests accidentally log markers into test logs

When assertions fail, test frameworks may print full requests or records to CI output. Never log raw markers or full telemetry payloads on failure. Report only signal name, field path, and test case; if debugging is needed, use synthetic fixtures and short-lived artifacts.

### 9.2. Wait for export conditionally, not with arbitrary sleeps

Batch processors have a schedule delay. The test sink should provide a wait helper until expected records arrive or a timeout expires. If the test SDK provider supports `forceFlush`, invoke it before reading the sink. Avoid long fixed sleeps that slow down CI without guaranteeing export completion.

## 10. Testing redaction at the source and in the Collector

Redaction can occur in the application, SDK instrumentation, or Collector processors. Prevent sensitive data at the source whenever possible, then use the Collector as defense-in-depth.

### 10.1. Source redaction

Advantages:

- Sensitive data never enters telemetry.
- Lower risk across network, queues, and Collector.
- Reduced exposure in debug logs or exporter retries.

Tests must confirm instrumentation does not automatically capture headers/bodies/SQL values outside policy. If framework instrumentation supports capturing request headers, configure a header allowlist instead of capturing all headers.

### 10.2. Collector redaction

The Collector can delete, rename, or transform attributes before export. End-to-end tests should send canaries into the receiver and inspect post-processor output.

Check all of:

- Span attributes, events, and Resource.
- Metric datapoint attributes and Resource.
- Log bodies, attributes, and Resource.
- Baggage/trace context if copied into fields.
- Data after transforms or routing.

A processor modifying only traces does not prove metrics and logs are also protected. Signals have independent pipelines and must be tested separately.

### 10.3. Fail closed when policy processing errors

If a redaction processor fails to process a record, policy must define behavior clearly. For forbidden data, never silently ignore transformation errors and export the raw record.

Test failure injection for processors:

- Input missing fields or holding unexpected types.
- Oversized attribute values.
- Malformed payloads.
- Transform rule fails to apply.
- Processor fails to initialize or is misconfigured.

Verify sensitive data does not proceed when mandatory redaction fails. Records may be dropped, routed to a test quarantine, or fail the pipeline per chosen policy; operational signals must exist to detect this.

## 11. Scanning canaries across all output

A telemetry scanner helper should recursively walk every string value and key name in decoded records. Never scan just a single attributes map.

### 11.1. Locations to scan

| Signal | Locations to scan |
|---|---|
| Traces | Span name, attributes, events, links, status description, Resource, Scope |
| Metrics | Metric name/description, datapoint attributes, exemplars, Resource, Scope |
| Logs | Body, attributes, Resource, Scope, structured fields, exception details |
| Propagation | Baggage values and captured headers |
| Export path | Raw OTLP test capture, exporter output, and test backend records |
| Container logs | stdout/stderr if production collects via this path |

### 11.2. Checking multiple representations

Values may be encoded or formatted before export. If tests search only the raw string, they can miss:

- URL-encoded values.
- JSON-escaped values.
- Base64 representations.
- Strings with added prefixes/suffixes.
- Different letter casing if policy is case-insensitive.

Generate known encoded variants of canary markers and scan for both raw and encoded forms. Do not try to decode every arbitrary payload in every test; identify encodings actually used by the pipeline and test targeted cases.

### 11.3. Do not scan only post-redaction output

To pinpoint where data leaked, a test environment can capture at two boundaries:

- Collector input before redaction.
- Collector output after redaction.

Input captures contain only synthetic canaries and remain inside an isolated test environment. Output captures must prove markers were removed or transformed per policy. Never retain input captures containing real data.

## 12. Checking backend mapping and queries

A record can be clean at the OTLP sink yet transformed improperly during backend ingestion. If the system relies on backend-specific mappings, run a smoke test against the adapter/test backend.

Check:

- Resource attributes map accurately to labels/fields.
- Trace ID and Span ID are queryable.
- Metric attributes are not promoted to high-cardinality dimensions unexpectedly.
- Log bodies and structured fields preserve data types.
- Redaction holds after ingestion.
- Queries return no canary markers.
- Retention/test tenants do not retain test data past deadlines.

Never run canary tests against a production backend or production tenant. If no test backend exists, stop at the test sink and document explicitly that backend mapping has not been verified.

## 13. Failure cases to test

A pipeline may work when all components are healthy yet fail when the Collector or backend hits trouble.

| Failure case | What to verify |
|---|---|
| Collector unavailable | App handles export failure per policy; business requests stay within acceptable impact |
| Collector restart | Queues and retries operate as designed |
| Backend timeout | Retries are bounded; no sensitive data dumped via debug paths |
| Queue full | Dropped/refused data is observable; no payload leaks |
| Redaction processor error | Fail-closed policy or drop/quarantine per contract |
| OTLP malformed payload | Receiver rejects safely and emits diagnostics without payload |
| Partial signal failure | One signal failing does not silently corrupt other signals |
| Shutdown | Flush completes within timeout; finished records handled per contract |
| Duplicate export | Backend/test sink does not assume exactly-once if pipeline does not guarantee it |
| Async context loss | Tests detect broken trace/log correlation or context leaks |

When testing failures, separate telemetry failures from business errors. A failing order creation request does not necessarily fail the test if the scenario is verifying how telemetry records that failure.

## 14. Integrating end-to-end privacy tests into CI

A CI suite can be tiered into three levels:

- **Pull request:** fast unit/component tests, source redaction tests, and lightweight test sink checks.
- **Merge pipeline:** Spring Boot + Collector integration, propagation, processor redaction, and canary scanning.
- **Scheduled/release pipeline:** production-like topology, fault injection, backend mapping, and retention checks.

### 14.1. Isolating configs and credentials

- Use dedicated test endpoints.
- Use test certificates or synthetic test credentials.
- Never read production secrets in CI.
- Never send test telemetry to production tenants.
- Disable unintended secondary exporters.
- Restrict access to test artifacts and logs.
- Tear down containers, volumes, and test data after suite completion.

### 14.2. Failing fast on leaks

If a canary surfaces in output, the test must fail. CI logs should report only:

~~~text
FAIL: sensitive marker detected
signal: logs
record path: ResourceLogs[0].ScopeLogs[0].LogRecords[2].Body
marker class: CANARY_AUTH
raw value: <redacted>
~~~

Never print raw markers or entire records to CI logs. If artifacts must be kept for investigation, restrict permissions and retention.

### 14.3. Using deterministic test data for reproducibility

Random canary suffixes avoid collisions across runs. When debugging a specific failure, use a fixed seed in an isolated test environment, never turning that value into a usable credential. Each test must reset sink state so it does not read records left over from earlier tests.

## 15. Comprehensive acceptance criteria

| Category | PASS condition |
|---|---|
| Request path | Test request completes with expected business outcome |
| Traces | Required spans, kinds, hierarchy, status, and Resource are accurate |
| Metrics | Name, type, unit, aggregation, and dimensions are accurate |
| Logs | Severity, body, Resource, and correlation fields are accurate |
| Propagation | Trace ID and parent relationships hold across services |
| Collector | Receivers, processors, and exporters process data properly |
| Privacy | Canary markers do not appear in controlled outputs |
| Redaction | Sensitive fields removed/transformed per policy |
| Cardinality | Unique identifiers never become metric dimensions |
| Failure handling | Processor/export failures handled and observed properly |
| CI hygiene | No production secrets/tenants; outputs never print raw markers |
| Cleanup | Test data and ephemeral resources cleaned up after runs |

A test only passes when both positive assertions and negative assertions succeed. If the sink received no data, the test cannot declare privacy PASS merely because no canary was found.

## 16. Hands-on exercise: leak testing in checkout

A Spring Boot checkout service receives order creation requests, calls inventory and payment, writes to a database, and emits logs and metrics. Set up a test environment containing the service, Collector, and capturing sink.

Steps:

1. Define allowlist/denylist policies for headers, URLs, bodies, SQL, exceptions, and baggage.
2. Start the application with the Java Agent/SDK and test-environment Resource attributes.
3. Start the Collector with production-matching processors exporting to the test sink.
4. Send a successful request containing canary markers in `Authorization`, `Cookie`, query, and JSON body.
5. Send a request triggering a payment timeout to produce exception/log records containing synthetic markers.
6. Send a request with a forbidden baggage key and verify downstream does not receive that value.
7. Wait for export completion via `forceFlush` or sink arrival condition.
8. Verify required server span, business span, client spans, request metrics, and logs exist.
9. Check Trace ID/Span ID and parent-child relationships between checkout and downstream.
10. Scan all traces, metrics, logs, Resource, Scope, events, links, and exemplars.
11. Also scan stdout/stderr if production collects container logs.
12. Confirm no canary markers appear in Collector output or test backend queries.
13. Induce a redaction processor error in the test environment and verify fail-closed policy.
14. Re-run with Collector unavailable and under queue pressure to verify failure handling.
15. Record PASS/FAIL report by signal, field path, and configuration used.

The report must not record raw canary values. Record only marker class, signal, record path, intended policy, and outcome. If a test backend is not deployed, explicitly state the test stopped at the Collector sink and backend mapping remains unverified.

## Conclusion

End-to-end testing must prove telemetry is created, propagated, processed, and received accurately across the Java/Spring Boot application, OTLP, Collector, and test sink/backend. Sensitive data checks should use synthetic canary markers, scanning the full structure of traces/metrics/logs along with baggage, Resource, Scope, and auxiliary log paths. Combining positive assertions, negative assertions, fault injection, and CI isolation catches both instrumentation bugs and redaction gaps before configurations reach production.
