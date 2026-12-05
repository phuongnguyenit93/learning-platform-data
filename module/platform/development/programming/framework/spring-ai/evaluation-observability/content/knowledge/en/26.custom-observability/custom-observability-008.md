# Testing Metrics, Spans, and Redacted Data with a Test Registry or Exporter

Custom observability is only trustworthy when it is testable. An Observation might record a Timer with wrong tags, a span might lose its parent context, a metric might accidentally carry a case ID as a label, or HTTP instrumentation might export an API key inside a header. These bugs rarely break functional business unit tests, yet they corrupt dashboards or leak data once telemetry leaves the process.

This lesson belongs to the **Custom Observability** chapter of the `SPRING_AI_EVALUATION_OBSERVABILITY` module. The module evaluates Spring AI application quality with datasets, relevance criteria, fact checking, and RAG/tool-calling tests; while measuring metrics, traces, cost, and latency to detect degradation across prompt, model, and pipeline versions. Therefore, observability tests must verify both the mechanics of recording and the semantics of the data: logical call counts, dependency attempts, token usage, verdicts, trace relationships, and privacy.

After this lesson, you will be able to:

- Use `SimpleMeterRegistry` and Observation handlers to test metrics.
- Use `TestObservationRegistry` to verify Observation lifecycles and metadata.
- Use the OpenTelemetry SDK with `InMemorySpanExporter` to test span data.
- Verify that low-cardinality values go into metrics while high-cardinality details stay only in traces.
- Verify trace IDs, parent span IDs, span kinds, statuses, attributes, and events.
- Test redaction/allowlists using canary secrets before telemetry is exported.
- Distinguish unit tests, integration tests, and smoke tests running with a Java agent or Collector.
- Catch duplicate instrumentation, cardinality explosions, and metric double-counting.

## 1. Why Must Observability Be Tested as a Contract?

A business test can confirm an API returns the right answer without proving that:

- One logical request increments the request counter only once.
- Each outbound model request emits exactly one client span.
- Child spans preserve the right trace ID and parent ID.
- Prompt version is recorded on traces without creating unbounded metric series.
- Raw prompts, tool arguments, API keys, or emails never appear in telemetry.
- Evaluation PASS/FAIL is kept separate from span status ERROR.
- Tracing samplers do not reduce metric counts or evaluation result counts.

Therefore, observability tests must verify the telemetry **contract**, not just that code invokes an instrumentation API.

### 1.1. Layers to Test

| Layer | Data to verify | Testing tool |
|---|---|---|
| Observation API | Name, lifecycle, key-values, error state | `TestObservationRegistry` |
| Metrics handler | Timers, Counters, tags, counts | `SimpleMeterRegistry` |
| Tracing bridge/SDK | Span names, parents, statuses, attributes | In-memory span exporter |
| Redaction/allowlist | No secrets or raw content | Exported data assertions |
| Collector pipeline | Transforms, filtering, routing, export | Collector integration test |
| Java agent | Auto-instrumentation boundaries | Forked JVM with `-javaagent` |
| Production behavior | Cardinality, drops, sampling, latency | Staging smoke/load test |

### 1.2. Do Not Use One Test to Substitute for Every Layer

- Observation handler unit tests are fast and isolated, but do not prove a Java agent instrumented the right library.
- An in-memory exporter verifies SpanData in SDK tests, but does not prove Collector redaction rules are running.
- A Collector integration test verifies post-pipeline output, but does not replace business-result tests.
- Production metrics reflect real traffic, but are not enough to catch every per-span privacy leak.

Combine test layers according to risk and telemetry ownership.

## 2. Setting Up Test Dependencies and Registries

Examples here use standard Micrometer and OpenTelemetry APIs. Dependency versions must match your project's Spring Boot and Spring AI versions. Do not add an extra standalone production SDK solely for testing; test fixtures can instantiate test-scoped registries and exporters.

### 2.1. Micrometer Test Dependencies

In Gradle, typical test-scope dependencies:

```kotlin
dependencies {
    testImplementation("io.micrometer:micrometer-observation-test")
    testImplementation("io.micrometer:micrometer-core")
}
```

`micrometer-observation-test` provides `TestObservationRegistry` and assertion helpers in supported versions. `SimpleMeterRegistry` lives in Micrometer core. When Spring Boot dependency management already governs versions, do not arbitrarily pin a different version.

### 2.2. OpenTelemetry SDK Testing

To inspect spans with an in-memory exporter:

```kotlin
dependencies {
    testImplementation("io.opentelemetry:opentelemetry-api")
    testImplementation("io.opentelemetry:opentelemetry-sdk")
    testImplementation("io.opentelemetry:opentelemetry-sdk-testing")
}
```

`opentelemetry-sdk-testing` provides `InMemorySpanExporter` in matching SDK versions. Use the same version family as the application's OTel API/SDK.

### 2.3. Creating an Explicit Test Registry

Not every unit test needs a Spring context. You can create registries directly:

```java
SimpleMeterRegistry meters = new SimpleMeterRegistry();
ObservationRegistry observations = ObservationRegistry.create();
observations.observationConfig().observationHandler(
        new DefaultMeterObservationHandler(meters));
```

When testing with Spring Boot, inject `ObservationRegistry` and `MeterRegistry` from the application context to verify real auto-configuration. The two styles verify different things:

- Standalone registry: verifies the semantics of instrumentation code.
- Registry in Spring context: verifies application wiring, handlers, filters, and properties.

### 2.4. A Test Must Know Which Handler It Is Exercising

An Observation can be processed by multiple handlers. If you create an `ObservationRegistry` without attaching a metrics or tracing handler, calling `observe()` will not create Timers or spans automatically. When an assertion fails, check which handlers are registered before concluding the instrumentation code is broken.

## 3. Testing the Observation Lifecycle with TestObservationRegistry

`TestObservationRegistry` checks that an Observation starts, opens scopes, records events, and stops as expected. Exact assertion APIs can vary across Micrometer releases; lock your dependency version and consult the matching Javadoc.

### 3.1. Creating a Simple Observation

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import io.micrometer.observation.tck.TestObservationRegistry;
import io.micrometer.observation.tck.TestObservationRegistryAssert;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class AnswerObservationTest {

    @Test
    void recordsAnswerObservation() {
        TestObservationRegistry registry =
                TestObservationRegistry.create();

        Observation.createNotStarted("app.ai.answer", registry)
                .lowCardinalityKeyValue(
                        "app.ai.feature", "policy_assistant")
                .lowCardinalityKeyValue(
                        "app.ai.mode", "rag")
                .observe(() -> {
                    // Execute a deterministic fake pipeline.
                });

        TestObservationRegistryAssert.assertThat(registry)
                .hasObservationWithNameEqualTo("app.ai.answer");
    }
}
```

The imports and assertion methods above reflect common `micrometer-observation-test` APIs; if your pinned version uses a different package or fluent assertion, adjust to that version's Javadoc. What matters is verifying the observation name and lifecycle.

### 3.2. Testing the Error Lifecycle

Have a fake operation throw a controlled exception:

```java
Observation.createNotStarted("app.ai.tool.execute", registry)
        .lowCardinalityKeyValue(
                "app.ai.tool.name", "getOrderStatus")
        .observe(() -> {
            throw new IllegalStateException("simulated failure");
        });
```

Tests must verify:

- The Observation still stops even when the callback throws an exception.
- The error is delivered to handlers per API/lifecycle rules.
- Tool outcome is classified as `error`.
- Raw exception messages are not attached to attributes if they could contain sensitive data.

Do not merely assert that the exception was thrown; verify the Observation lifecycle and the data received by handlers.

### 3.3. Testing Scopes and Context

If custom code calls `observation.openScope()`:

- The scope must be closed via `try-with-resources`.
- The previous current observation must be restored when the scope closes.
- An exception must never leak the current context into subsequent operations.
- Async tasks must use proper context propagation mechanisms rather than custom ThreadLocals lacking cleanup.

For async integrations, verify with tests executing on the application's actual executor.

## 4. Testing Metrics with SimpleMeterRegistry

Metrics tests should verify both **measured values** and **tag schemas**. A Timer with the right count that carries `caseId` as a tag is still a severe observability bug.

### 4.1. Wiring Observation to MeterRegistry

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;

import static org.assertj.core.api.Assertions.assertThat;

class AnswerMetricTest {

    @Test
    void recordsOneTimerWithLowCardinalityTags() {
        MeterRegistry meters = new SimpleMeterRegistry();
        ObservationRegistry observations = ObservationRegistry.create();
        observations.observationConfig().observationHandler(
                new DefaultMeterObservationHandler(meters));

        Observation.createNotStarted("app.ai.answer", observations)
                .lowCardinalityKeyValue(
                        "app.ai.feature", "policy_assistant")
                .lowCardinalityKeyValue(
                        "app.ai.mode", "rag")
                .highCardinalityKeyValue(
                        "app.ai.evaluation.case_id", "case-017")
                .observe(() -> {
                    // Deterministic work; do not sleep in this test.
                });

        var timer = meters.find("app.ai.answer")
                .tag("app.ai.feature", "policy_assistant")
                .tag("app.ai.mode", "rag")
                .timer();

        assertThat(timer).isNotNull();
        assertThat(timer.count()).isEqualTo(1);
        assertThat(timer.getId().getTags())
                .noneMatch(tag ->
                        tag.getKey().contains("case_id"));
    }
}
```

`DefaultMeterObservationHandler` lives in Micrometer core in supported versions. Timer names and tag mappings depend on Observation conventions and configuration; tests should assert your application's actual metric name/tag contract. Never use `Thread.sleep` to test duration; if timing must be checked, inject a clock or assert only counts and tags in unit tests.

### 4.2. Testing Outcome Counters

If the application records Counters directly:

```java
Counter.builder("app.ai.evaluation.cases")
        .tag("verdict", "PASS")
        .tag("feature", "policy_assistant")
        .register(meters)
        .increment();

assertThat(meters.get("app.ai.evaluation.cases")
        .tag("verdict", "PASS")
        .counter()
        .count()).isEqualTo(1.0);
```

This is an aggregate metric. Never add run IDs, case IDs, trace IDs, prompt text, or document IDs as tags.

### 4.3. Verifying Metric Counts Are Independent of Trace Sampling

In an application-context test, send multiple requests through real instrumentation with the tracing sampler configured to drop spans (if supported by your test harness). Counters and Timers must still record every logical operation per the meter handler's semantics.

Never derive metrics from exported span counts. The meter handler and tracing handler are separate consumers of an Observation.

### 4.4. Checking the Tag Allowlist

You can iterate over `MeterRegistry.getMeters()` and assert:

- Only allowlisted tag keys appear.
- Tag values belong to the enum/allowlist set.
- No `trace_id`, `case_id`, `user_id`, raw query, or email exists.
- The number of Meter IDs does not grow with request or case count.

This catches cardinality leaks directly in automated tests.

## 5. Testing Spans with OpenTelemetry InMemorySpanExporter

Metric tests verify Timers and Counters; span tests inspect `SpanData` after spans end. `InMemorySpanExporter` captures spans in memory without running a Collector or backend.

### 5.1. Setting Up an Isolated Test SDK

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.data.SpanData;
import io.opentelemetry.sdk.trace.samplers.Sampler;
import io.opentelemetry.sdk.trace.export.SimpleSpanProcessor;
import io.opentelemetry.sdk.testing.exporter.InMemorySpanExporter;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;

class SpanExportTest {

    @Test
    void exportsParentAndChildSpans() {
        InMemorySpanExporter exporter =
                InMemorySpanExporter.create();
        SdkTracerProvider provider = SdkTracerProvider.builder()
                .setSampler(Sampler.alwaysOn())
                .addSpanProcessor(SimpleSpanProcessor.create(exporter))
                .build();
        OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
                .setTracerProvider(provider)
                .build();
        Tracer tracer = openTelemetry.getTracer("answer-test");

        Span parent = tracer.spanBuilder("app.ai.answer")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();
        String parentSpanId = parent.getSpanContext().getSpanId();
        String traceId = parent.getSpanContext().getTraceId();

        try (Scope ignored = parent.makeCurrent()) {
            Span child = tracer.spanBuilder("app.ai.model.generate")
                    .startSpan();
            child.setAttribute("app.ai.prompt.version", "answer-v7");
            child.end();
        } finally {
            parent.end();
        }

        List<SpanData> spans = exporter.getFinishedSpanItems();
        assertThat(spans).hasSize(2);

        SpanData childData = spans.stream()
                .filter(span -> span.getName()
                        .equals("app.ai.model.generate"))
                .findFirst()
                .orElseThrow();

        assertThat(childData.getSpanContext().getTraceId())
                .isEqualTo(traceId);
        assertThat(childData.getParentSpanContext().getSpanId())
                .isEqualTo(parentSpanId);
        assertThat(childData.getAttributes().get(
                io.opentelemetry.api.common.AttributeKey.stringKey(
                        "app.ai.prompt.version")))
                .isEqualTo("answer-v7");

        provider.close();
    }
}
```

This is a standalone SDK test illustrating the OTel API. In applications using a Micrometer Tracing bridge or Java agent, integration tests must pull spans from the actual provider/bridge used by the process; never spin up a parallel test SDK and conclude the agent was tested.

### 5.2. Always Use a Deterministic Sampler in Unit Tests

`Sampler.alwaysOn()` keeps tests free from sampling randomness. A probabilistic ratio sampler makes tests flaky even when code is unchanged. Sampling policy logic should have its own dedicated test suite.

### 5.3. Checking Span Kind, Status, and Events

Beyond name and parent:

- Span kind: SERVER, CLIENT, INTERNAL, PRODUCER, or CONSUMER matching the operation.
- Status: UNSET/OK/ERROR per semantics.
- Attributes: keys, types, and values.
- Events: event names and attributes.
- Links: linked contexts.
- Resource: service name/version/environment.

An HTTP client span must not be recorded as SERVER; an answer quality FAIL verdict must not automatically turn the model generation span into ERROR.

## 6. Verifying Low/High Cardinality Across Both Metrics and Traces

In Micrometer Observation, low-cardinality key-values can feed both metrics and traces, while high-cardinality key-values belong to trace detail. This distinction is vital when testing prompt and case metadata.

### 6.1. One Observation, Two Metadata Tiers

```java
Observation.createNotStarted("app.ai.evaluation.case", observations)
        .lowCardinalityKeyValue(
                "app.ai.feature", "policy_assistant")
        .lowCardinalityKeyValue(
                "app.ai.evaluation.verdict", "PASS")
        .highCardinalityKeyValue(
                "app.ai.evaluation.case_id", "case-017")
        .highCardinalityKeyValue(
                "app.ai.prompt.version", "answer-v7")
        .observe(() -> evaluator.evaluate(testCase));
```

Contract to verify:

| Field | Metrics | Trace |
|---|---|---|
| Feature | May be present | Yes |
| Verdict enum | May be present | Yes |
| Case ID | No | Allowed per privacy policy |
| Prompt version | Only when version set is strictly bounded | Allowed |
| Raw prompt/answer | No | No by default |

Do not push high-cardinality values into metric tags merely for filtering convenience. If you need trends by prompt version, use a bounded set of variants/versions with an explicit series budget.

### 6.2. Testing That Cardinality Does Not Grow with Case Count

Run 100 or 1,000 distinct case IDs sharing the same low-cardinality tags:

- Metric series for feature/verdict stay within the expected set.
- No meter tag contains case ID.
- Spans may contain an opaque case ID if permitted.
- Total span count growing with tested operations is normal; metric series count must not grow per case.

Conceptual assertions:

```text
assert meterSeriesCount == expectedFeatureVerdictCombinations
assert noMetricTagKey("case_id")
assert traceFor("case-017") contains caseId when policy allows
assert traceFor("case-018") contains caseId when policy allows
```

Do not hardcode a universal series count across every registry/backend; compute the expected count from the allowed tag combinations in the test.

### 6.3. Cardinality and Privacy Are Separate Checks

An opaque case ID may not identify a person yet still cause high cardinality. Conversely, a tag like `feature=policy_assistant` has low cardinality yet might expose sensitive internal info depending on the system. Tests need both key/value allowlists and privacy policy checks.

## 7. Testing Redaction and Forbidden Data Exports

Redaction tests should use synthetic, unique, easy-to-search **canary values**. Never use real secrets in tests.

### 7.1. Creating Canary Values

Example:

```text
question = "CANARY_PROMPT_7f31"
toolArgument = "CANARY_TOOL_ARG_2a90"
apiKey = "CANARY_API_KEY_91bc"
email = "canary-user-4d21@example.invalid"
sqlValue = "CANARY_SQL_VALUE_0e42"
```

Send canaries through input paths at risk of being recorded:

- User prompts and conversation metadata.
- Retrieved document content.
- Tool arguments and results.
- HTTP authorization and headers.
- SQL parameters.
- Exception messages.

After the request runs, inspect exported telemetry across all relevant layers.

### 7.2. Inspecting Attributes, Events, Links, and Resource

Do not inspect only span attributes. Canaries can leak into:

- Span names.
- Span attributes.
- Event names and attributes.
- Link attributes.
- Resource attributes.
- Status descriptions and exception events.
- Metric tag values.
- Log messages and structured fields.

An assertion checking only `span.getAttributes()` can miss a leak in an exception event or log line. Write a helper that gathers all observable fields in tests.

### 7.3. Allowlists Beat Blacklists

When instrumentation attaches only explicitly permitted keys, a new dependency is unlikely to accidentally dump the entire request. Blacklists frequently miss new keys introduced by library upgrades.

Example allowlist:

```text
ALLOWED_SPAN_ATTRIBUTES:
  - app.ai.feature
  - app.ai.mode
  - app.ai.prompt.version
  - gen_ai.provider.name
  - gen_ai.request.model
  - app.rag.search.top_k
  - app.ai.tool.name
  - error.type

FORBIDDEN:
  - raw.prompt
  - raw.answer
  - authorization
  - cookie
  - user.email
  - tool.arguments
  - sql.bind.parameters
```

Your real list must align with data classification and application semantic conventions. Allowlists should not accidentally strip standard attributes required for diagnostics; review them whenever adding instrumentation.

### 7.4. Checking Data at the Exporter Boundary

With an SDK in-memory exporter, inspect `SpanData` after spans finish. If redaction runs inside a custom exporter wrapper, test that wrapper directly and assert the forwarded payload is sanitized.

If redaction runs inside a Collector processor, SDK exporter unit tests are insufficient. Send telemetry through a Collector test pipeline and inspect output after the processor, because sensitive data would otherwise have already left the process before redaction.

### 7.5. Do Not Confuse UI Masking with Redaction

A backend UI might hide a field while the raw value remains stored and queryable via API. Tests must inspect payloads at the export boundary or post-collector/backend output, not rely on UI screenshots.

## 8. Testing Span Status, Events, and Exception Data

A span can succeed technically even when the answer fails the rubric. Conversely, a judge timeout is an operational error even if the earlier answer was good. Tests must verify status and event semantics.

### 8.1. Testing ERROR Status

Example creating a failed child span in an SDK test:

```java
import io.opentelemetry.api.trace.StatusCode;

Span toolSpan = tracer.spanBuilder("app.ai.tool.execute")
        .startSpan();
try {
    toolSpan.setAttribute("app.ai.tool.name", "getOrderStatus");
    throw new IllegalStateException("simulated dependency failure");
} catch (RuntimeException error) {
    toolSpan.setAttribute("error.type", "dependency_unavailable");
    toolSpan.setStatus(StatusCode.ERROR);
    toolSpan.addEvent("tool_execution_failed");
} finally {
    toolSpan.end();
}
```

Tests must assert:

- Status code is ERROR.
- `error.type` is a standardized enum value.
- The event has a stable name.
- No raw tool arguments or sensitive exception messages appear.

Do not duplicate the same exception text across status description, event attributes, and custom attributes. Keep enough diagnostic context while avoiding redundant payloads.

### 8.2. Quality Verdict Is Not Span Status

Suppose an answer is generated cleanly yet scored FAIL by the evaluator:

| Operation | Span status | Evaluation verdict |
|---|---|---|
| Model generation succeeded | UNSET/OK per convention | Not yet assigned |
| Judge finished, answer ungrounded | Judge operation succeeded | FAIL |
| Judge timed out | Judge span ERROR | No valid verdict / ERROR |
| Judge output violated schema | Validation operation error or invalid | INVALID |

Tests must prevent code from setting the model span to ERROR merely because the evaluation verdict was FAIL. Likewise, never assign a FAIL verdict when the judge times out or returns INVALID output.

### 8.3. Testing Event and Exception Recording

If instrumentation calls `recordException`, verify that exception events contain no secrets or canaries. Exception messages and stack traces can contain:

- URLs with query parameters.
- SQL statements and bind values.
- Prompt fragments.
- Tool arguments.
- Headers or tokens.

Record exception data only with proper redaction/allowlists in place. For deep debugging, store a sanitized error type and a reference to a protected artifact instead of raw payloads.

## 9. Testing Redaction in the Collector

When redaction is implemented in the OpenTelemetry Collector, tests must route telemetry through the same processor chain used in real environments. An in-process in-memory exporter shows only what left the process; it does not prove the Collector stripped forbidden fields.

### 9.1. Minimal Pipeline Test

```text
Test application
  |
  | OTLP traces + metrics
  v
Test Collector
  ├── receiver
  ├── redaction/transform processor
  ├── batch (if used in production)
  └── test exporter / capture sink
          |
          v
Assertions:
  - allowed attributes remain
  - canary secrets are absent
  - trace and parent IDs are preserved
  - expected spans are still present
```

### 9.2. Testing Before and After the Processor

Send a span containing:

- Allowed attribute `app.ai.feature=policy_assistant`.
- A canary secret in a forbidden field.
- Another canary inside an event.
- Valid resource attributes.

Verify:

1. Test input confirms the canary is present before the processor, proving the test actually exercises redaction.
2. Post-processor output has no canaries in span attributes, events, or links per policy.
3. Allowed fields remain intact.
4. Span name, trace ID, parent span ID, and timestamps remain accurate.
5. No processor accidentally dropped the entire span to make the test “pass”.

### 9.3. Testing Metrics and Logs Separately

A trace redaction processor does not automatically protect metrics or logs. If the Collector runs separate pipelines:

- Test metric labels/attributes on the metrics pipeline.
- Test log bodies/attributes on the logs pipeline.
- Verify exporters and routing per signal.
- Verify canaries never appear in any signal output.

A secret stripped from traces yet left in logs or metric labels is still a privacy leak.

### 9.4. Catching Broken Collector Configurations

Tests should fail if:

- The redaction processor is not wired into the pipeline.
- A configuration option is unrecognized by the current Collector version.
- An export pipeline bypasses the processor.
- The output exporter receives unredacted data.
- The processor drops valid spans instead of stripping only sensitive fields.

Validate Collector startup and configuration in integration tests. Do not merely check that a YAML file exists.

## 10. Testing the Java Agent and Auto-Instrumentation

Unit tests using a test-created SDK do not exercise a Java agent's bytecode instrumentation. The agent must be loaded at JVM startup, so you need an integration or smoke test running in a separate process with `-javaagent`.

### 10.1. Running a Test JVM with the Agent

In your build/test harness:

1. Pin the agent artifact and version.
2. Launch the test application in a forked JVM with `-javaagent:<path-to-agent>`.
3. Set a deterministic sampler in tests (e.g., always-on).
4. Point the OTLP endpoint to a test Collector or capture receiver.
5. Send an HTTP request to the test server.
6. Exercise HTTP client, JDBC, or messaging operations supported by the agent.
7. Collect output and assert span boundaries and parent relationships.

Do not try to attach the agent to an already-running JVM if the agent does not support dynamic attach for that purpose. Never cite standalone SDK tests as proof that the agent works.

### 10.2. Assertions for Agent Spans

For a single inbound request:

- Exactly one SERVER span exists for the chosen boundary.
- CLIENT spans match actual outbound requests.
- DB spans match actual database operations.
- Trace context propagates across downstream services.
- Instrumentation scope identifies the agent/library that produced each span.
- No duplicate spans come from Micrometer or custom instrumentation.

### 10.3. Testing Agent Options

If a test disables a specific instrumentation:

- Verify startup diagnostics report that the module is disabled.
- Verify the corresponding spans no longer appear.
- Verify other instrumentations continue working.
- Verify propagation still works if another HTTP client boundary owns inject/extract.
- Verify metrics are not dropped unexpectedly.

Do not merely assert that an environment variable was set; test the agent's actual runtime behavior.

### 10.4. Upgrade Tests

When upgrading the Java agent or Spring Boot:

- Run the same smoke request before and after.
- Compare span counts by operation.
- Compare instrumentation scopes and attributes.
- Compare request counts at mock server and database fixtures.
- Compare metric IDs/tags and Collector drops.
- Verify canary secrets are still stripped.

## 11. Testing Inside a Spring Boot Application Context

Unit tests with standalone registries do not verify auto-configuration. An integration test should boot the Spring Boot context, inject the real registries, and exercise an endpoint or service through real wiring.

### 11.1. Verifying Configured ObservationRegistry and MeterRegistry

Example skeleton:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.actuate.observability.AutoConfigureObservability;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@AutoConfigureMockMvc
@AutoConfigureObservability
class AnswerObservabilityIntegrationTest {

    @Autowired MockMvc mockMvc;
    @Autowired MeterRegistry meters;
    @Autowired ObservationRegistry observations;

    @Test
    void requestRecordsMetricsAndUsesConfiguredRegistry()
            throws Exception {
        assertThat(observations).isNotNull();
        assertThat(meters).isNotNull();

        mockMvc.perform(post("/api/answers")
                        .contentType("application/json")
                        .content("""
                                {"question":"What is the policy?","mode":"rag"}
                                """))
                .andExpect(status().isOk());

        var requestTimer = meters.find("http.server.requests").timer();
        assertThat(requestTimer).isNotNull();
        assertThat(requestTimer.count()).isEqualTo(1);
    }
}
```

This skeleton should be adapted to your project's endpoints, responses, metric names, and Spring Boot test version. `@AutoConfigureObservability` is available in Spring Boot versions supporting observability test auto-configuration; verify the package and behavior in your pinned version. Inject fake model/vector store beans so tests never call live providers.

### 11.2. Verifying Metrics Handlers Still Work When Tracing Does Not Export

In a test profile:

1. Keep the Observation metrics handler active.
2. Configure the tracing sampler to drop spans or use a controllable test tracing handler.
3. Call the endpoint once.
4. Assert the request Timer and business Counter increment as expected.
5. Assert the trace exporter receives no spans when the sampler is configured to drop.

This test proves metrics are not coupled to trace sampling.

### 11.3. Never Assert Metric Names Blindly

Metric names can differ across Spring Boot/framework versions, conventions, and registries. Pull exact names from your project's contract or dashboards. Do not alter production code solely to match an illustrative metric name in this guide.

### 11.4. Cleaning State Between Tests

`SimpleMeterRegistry` and test registries can retain meters and observations across operations. Give each test its own registry or clear/reset state using supported APIs. When sharing a singleton registry in a Spring context, avoid running tests in parallel that mutate the same meters if assertions rely on absolute counts.

## 12. Testing Instrumentation in a Spring AI Evaluation Flow

A realistic test exercises the key operations using fake dependencies:

```text
POST /api/answers
  app.ai.answer
    app.rag.retrieve
      vectorStore.fakeSearch
    app.ai.model.generate
      fake ChatModel
    app.ai.tool.execute
      fake tool callback

evaluation worker
  app.ai.evaluation.case
    judge.fakeModel
    evaluation.result.persist
```

### 12.1. Fake Dependencies to Verify Semantics

Fake `ChatModel`, `VectorStore`, tool callbacks, and judges let tests verify:

- Model calls are instrumented once per invocation.
- Vector search records accurate `topK` and hit counts.
- Tool spans appear only when the callback actually executes.
- A judge timeout creates an operation ERROR without turning the answer verdict into FAIL.
- Result persistence is invoked the exact expected number of times.

You do not need to call live providers to verify Observation names, tags, or span parentage.

### 12.2. Testing RAG Attributes

A retrieval test can assert:

- Strategy is `semantic` or `hybrid`.
- `topK` is an integer/value normalized per convention.
- Hit count matches the number of fake documents returned.
- Index and filter versions are accurate.
- Raw queries and document contents are absent from exported attributes.

If source IDs are saved in the result artifact, trace tests must verify they do not slip into metric labels.

### 12.3. Testing Model Usage

Use a fake model returning deterministic usage metadata:

- Input token count and output token count are recorded once.
- Each model turn has a corresponding invocation span.
- HTTP retry attempts are not counted as logical model turns.
- No raw prompts or answers appear in traces.
- Cost metrics use defined pricing/version policies rather than inferring cost from span counts.

### 12.4. Testing Tool Calling

Test two scenarios:

1. Policy deny: dispatch span/event has outcome denied; callback and downstream HTTP spans do not appear.
2. Policy allow: callback executes; tool execution span and exactly one downstream client span appear.

If the tool has side effects, test idempotency and duplicate execution separately from trace assertions.

### 12.5. Testing Evaluation Results

With a small test dataset, verify:

- Every case gets a result record with the right run/case/variant/rubric versions.
- PASS/FAIL/INVALID/ERROR are classified accurately.
- Judge execution ERROR is never recorded as quality FAIL.
- Verdict metric counts match exact case counts.
- Trace sampling never drops result records.

## 13. Testing Duplicate Spans and Instrumentation Ownership

When an application uses both Micrometer and a Java agent, tests must verify that each operation boundary has a single primary owner.

### 13.1. Boundary Assertions

| Boundary | Assertion |
|---|---|
| Inbound HTTP | One SERVER span per request |
| Business answer | One `app.ai.answer` span |
| Logical model call | One logical span if provided by framework/instrumentation |
| Outbound HTTP | One CLIENT span per actual request |
| JDBC | One DB span per SQL execution |
| Tool callback | One execution span per actual callback |

Parent-child spans representing distinct semantic layers are valid. Avoid brittle assertions on exact total span counts if framework upgrades add useful child spans.

### 13.2. Distinguishing Duplicate Spans from Real Retries

One logical model call making two HTTP attempts due to retry represents two real transport requests, not duplicate instrumentation. To distinguish them:

- Count requests received at the mock provider.
- Inspect attempt indexes and retry events.
- Compare span IDs and instrumentation scopes.
- Verify timestamps show two sequential requests rather than two overlapping spans for the same request.

### 13.3. Checking Exporter Duplicates

If the same Span ID reaches the backend twice:

- Check whether the SDK has two exporters sending to the same backend.
- Check whether the Collector routes or fans out twice.
- Check retries and replays in the ingestion pipeline.
- Check backend deduplication behavior.

Testing the exporter path against a capture sink shows how many routes delivered the data.

## 14. Testing Cardinality and Budgets

Cardinality should be tested with controlled datasets, not just checked visually.

### 14.1. Testing 100 Case IDs

Run 100 cases with:

- The same feature.
- The same operation.
- One of a few verdict enums.
- Distinct case IDs.
- Prompt versions within a bounded set.

Assert:

- No metric tag key contains `case_id`.
- Meter IDs do not grow across the 100 case IDs.
- Trace details may carry an opaque case ID if policy permits.
- No raw inputs or user identifiers appear.

### 14.2. Setting a Tag-Combination Budget

If a metric has 3 features, 4 outcomes, and 2 environments, the theoretical maximum series from these three dimensions is:

\[
3 \times 4 \times 2 = 24
\]

This covers only the listed dimension combinations, excluding histogram buckets, other tags, or registry-specific series expansion. Tests should compute budgets from the actual schema and enforce deliberate limits.

### 14.3. Cardinality Regression Tests

Whenever a new tag is added:

1. Update the metric catalog and assign an owner.
2. Add allowlisted values.
3. Run tests across many IDs and versions.
4. Assert series count remains within budget.
5. Confirm queries and dashboards genuinely need that dimension.

Never put request IDs, trace IDs, case IDs, document IDs, or user-supplied raw model names into labels.

## 15. Testing Redaction with Helpers and Log Capture

A thorough redaction test searches for canaries across many fields rather than checking only one attribute.

### 15.1. Helper for Inspecting SpanData

Example helper searching the main sections of `SpanData`:

```java
import io.opentelemetry.sdk.trace.data.SpanData;

static String searchableSpanData(SpanData span) {
    return String.join(" ",
            span.getName(),
            span.getAttributes().toString(),
            span.getEvents().toString(),
            span.getLinks().toString(),
            span.getResource().getAttributes().toString(),
            span.getStatus().getDescription());
}

for (SpanData span : exporter.getFinishedSpanItems()) {
    assertThat(searchableSpanData(span))
            .doesNotContain("CANARY_API_KEY_91bc")
            .doesNotContain("CANARY_PROMPT_7f31")
            .doesNotContain("CANARY_TOOL_ARG_2a90")
            .doesNotContain("CANARY_SQL_VALUE_0e42");
}
```

This helper is for tests, not production sanitization. `toString()` is a convenient substring check inside fixtures; for strict contracts, inspect each `AttributeKey`, event, link, and resource field by type and schema.

### 15.2. Inspecting Metric Tags

Across all Meter IDs:

```java
for (var meter : meters.getMeters()) {
    for (var tag : meter.getId().getTags()) {
        assertThat(tag.getValue())
                .doesNotContain("CANARY_API_KEY_91bc")
                .doesNotContain("canary-user-4d21@example.invalid")
                .doesNotContain("CANARY_PROMPT_7f31");
    }
}
```

Also validate tag keys against an allowlist. Absence of canaries does not replace an allowlist: a new sensitive field might not match the chosen canary strings.

### 15.3. Inspecting Logs with a Test Appender

If the application uses Logback, attach a `ListAppender` in tests to capture log events:

```java
ListAppender<ILoggingEvent> appender =
        new ListAppender<>();
appender.start();
Logger logger = (Logger) LoggerFactory.getLogger(
        AnswerOrchestrator.class);
logger.addAppender(appender);

// Execute the test request with canary values.

String capturedLogs = appender.list.stream()
        .map(ILoggingEvent::getFormattedMessage)
        .collect(java.util.stream.Collectors.joining("\n"));

assertThat(capturedLogs)
        .doesNotContain("CANARY_API_KEY_91bc")
        .doesNotContain("CANARY_PROMPT_7f31")
        .doesNotContain("CANARY_TOOL_ARG_2a90");
```

Logback test appender imports depend on your logging backend. If using Log4j2 or another backend, pick the corresponding test appender. Check structured arguments and MDC as well if loggers write fields outside the formatted message.

### 15.4. Testing Exception Paths

Canaries leak on error paths far more often than on happy paths. Test:

- HTTP client exceptions containing URLs with query strings.
- SQL exceptions that might include statements or parameters.
- Tool callback exceptions containing arguments.
- Model provider error bodies echoing prompt fragments.
- Judge parser exceptions echoing raw output.

Verify that exception events, logs, and metric labels contain no raw payloads.

## 16. Testing Custom ObservationConvention and Naming

If the application uses `ObservationConvention` for names and metadata, test the convention as an independent contract.

### 16.1. What to Verify

- Observation name is stable per operation.
- Context is classified with the right feature and mode.
- Low-cardinality keys hold only allowlisted values.
- High-cardinality keys never leak into metric tags.
- Versions or case IDs are never embedded into span names.
- Error and outcome mappings follow semantics.

### 16.2. Never Let Raw Values Dictate Span Names

Avoid names like:

```text
app.ai.answer.user-123
app.ai.answer.prompt-v7
app.ai.answer.query-what-is-policy
```

Use a stable span name like `app.ai.answer` and schema-governed attributes. Tests can run multiple requests with varying raw inputs and assert that the count of distinct span names does not grow with request content.

### 16.3. Testing Custom Conventions with Varying Inputs

Run the same operation with:

- Two prompt versions.
- Two feature modes.
- Multiple case IDs.
- Inputs containing canary secrets.

Assert:

- Span name stays constant.
- Feature/mode tags stay within the allowlist.
- Case ID appears only in trace detail when permitted.
- Raw input never appears in attributes, events, or logs.

## 17. Observability Testing Matrix by Scope

Not every change requires running the entire stack. Pick tests matching the code and pipeline layers touched.

| Test level | Verifies | When to run |
|---|---|---|
| Unit: Observation | Names, lifecycle, tags, errors | Every custom instrumentation change |
| Unit: MeterRegistry | Timers/Counters, tag allowlists, cardinality | Every metric change |
| Unit: in-memory exporter | Span tree, attributes, status, events | Every tracing change |
| Unit: redaction helper | Canaries absent, allowlist retained | Every privacy policy change |
| Spring context integration | Auto-config, handlers, actual registries | Spring Boot/Actuator changes |
| Spring AI integration | ChatClient/RAG/tool/judge spans | Spring AI or pipeline changes |
| Collector integration | Redaction/transform/routing/export | Collector config changes |
| Agent smoke test | Servlet/HTTP/JDBC auto-instrumentation | Java agent or client library upgrades |
| Staging load test | Cardinality, exporter drops, overhead | Major sampling/volume/config changes |

### 17.1. Minimum Test Set for a Pull Request

For a custom Observation change:

1. Unit test for name and low/high cardinality.
2. Meter test for counts and tags.
3. Span test for parent, attributes, and status.
4. Redaction test with canaries.

If Spring Boot, the agent, or the Collector changes, add the corresponding integration suite. Do not force every PR to spin up an agent container when no instrumentation runtime code changed.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Testing only business responses | Telemetry bugs go unnoticed | Test observations, metrics, and spans |
| Creating an ObservationRegistry with no handlers | No Timers or spans produced | Attach handlers or use Spring context registry |
| Sharing a singleton registry across tests | Accumulated counts, flaky tests | Isolated registries or proper reset |
| Using sleep to test durations | Slow, flaky tests | Inject a clock/scheduler or assert lifecycle only |
| Testing spans with a random sampler | Flaky results | Deterministic sampler in unit tests |
| Checking only span attributes | Misses event/resource/exception leaks | Check all telemetry fields |
| Checking only that UI hides data | Raw data still exported/stored | Inspect exporter/Collector output |
| Testing only SDK when Collector redacts | Collector pipeline leaks go unseen | Collector integration tests |
| Testing only SDK and assuming Java agent works | Bytecode instrumentation untested | Forked JVM with agent |
| Testing high cardinality with one case | Series explosion goes undetected | Run many case IDs and versions |
| Asserting fixed total span counts | Tests break when framework adds valid spans | Assert per operation boundary |
| Counting evaluations from sampled traces | Wrong coverage/pass rates | Sampling-independent result store |
| Skipping exception-path tests | Secrets leak in exception events/logs | Inject canaries in failure scenarios |
| Relying on a fixed blacklist of keys | New dependencies introduce sensitive fields | Allowlists and schema reviews |
| Skipping metric tag assertions | Case/user IDs explode cardinality | Tag allowlists and series budgets |
| Testing Observation without Spring context | Wiring/auto-config bugs missed | Version-matched integration tests |

## 19. Hands-On Exercise: Building a Test Suite for Custom Observability

**Scenario:** A Spring AI answer service uses Spring Boot Actuator, Micrometer Observation, an OpenTelemetry exporter, RAG via VectorStore, and an order-lookup tool. An evaluation worker runs a judge model asynchronously. The team wants to verify metrics, spans, and redaction before rollout.

### Part A — Metrics

1. Create an isolated `SimpleMeterRegistry` for unit tests.
2. Attach `DefaultMeterObservationHandler`.
3. Run an answer observation with feature/mode and a case ID.
4. Assert Timer count equals 1.
5. Assert case ID does not appear in meter tags.
6. Run 100 case IDs and verify series count does not grow per case.

### Part B — Spans

1. Create an OTel test SDK with `InMemorySpanExporter`.
2. Use an always-on sampler.
3. Create parent `app.ai.answer` and child `app.ai.model.generate`.
4. Assert trace ID and parent span ID.
5. Assert prompt version and model attributes are accurate.
6. Assert a model quality FAIL does not turn the span into ERROR.

### Part C — Redaction

1. Create canary prompt, tool argument, API key, email, and SQL values.
2. Pass canaries through both happy and failure paths.
3. Collect span attributes, events, links, and resource fields.
4. Collect metric tags and log events.
5. Assert canaries never appear in output.
6. If the Collector handles redaction, send through a test Collector and assert post-processor output.

### Part D — Integration and Agent

1. Boot the Spring Boot test context with fake `ChatModel`/`VectorStore`/tools.
2. Call the endpoint once and verify the real registry is used.
3. Run a smoke JVM with the Java agent if auto-instrumentation changed.
4. Verify each HTTP/JDBC boundary has exactly one instrumentation owner.
5. Verify context propagation and confirm metrics are unaffected by trace sampling.
6. Save versions and configuration for test reproducibility.

### Self-Check Questions

**1. What does `SimpleMeterRegistry` verify?**  
It lets you verify Timers, Counters, tags, and meter identities in memory. It does not prove that a Collector or production Prometheus server is working.

**2. Why is `TestObservationRegistry` useful?**  
It lets you inspect Observation lifecycles and metadata without needing a live tracing or metrics backend.

**3. Does `InMemorySpanExporter` test a Java agent?**  
Not automatically. It tests spans emitted by the SDK/provider configured in the test. A Java agent requires launching a JVM with `-javaagent` and a separate capture/export path.

**4. Where is a high-cardinality case ID allowed to appear?**  
In trace detail if permitted by policy; never as a metric tag. Check both privacy and cardinality rules.

**5. Why must redaction tests run through the Collector when the Collector performs redaction?**  
Because an in-process exporter sees data before it reaches the Collector. Only post-processor output proves the Collector removed the forbidden fields.

**6. Can `span.isRecording()` be used to decide whether to persist an evaluation result?**  
No. Trace sampling controls telemetry only. Evaluation results must be persisted per the run contract regardless of whether the span was sampled.

## 20. Key Takeaways

- **Observation tests** verify operation names, lifecycles, scopes, tags, and error mappings.
- **`SimpleMeterRegistry`** checks Timers/Counters, tag schemas, and cardinality in unit tests.
- **`TestObservationRegistry`** lets you test Observations without a backend.
- **`InMemorySpanExporter`** asserts `SpanData`, parent-child relationships, attributes, events, statuses, and resources.
- **Low-cardinality values** may enter metrics; **high-cardinality values** belong only in traces per policy.
- **Redaction tests** use canary values and inspect span names/attributes/events/links/resources, metric tags, and logs.
- **Collector redaction** requires post-processor integration tests; SDK tests alone are insufficient.
- **Java agents** require smoke tests in a forked JVM with the agent attached and cannot be verified by standalone SDK tests.
- **Spring Boot context tests** verify auto-configuration and handler wiring.
- **Spring AI fake dependencies** let you test RAG/model/tool/judge instrumentation without calling live providers.
- **Duplicate spans and metrics** must be checked per operation boundary against real request counts.
- **Trace sampling must never alter metrics or evaluation result coverage.**
- **Test cardinality with many case IDs and versions** and enforce series budgets.
- **Test privacy on failure paths**, because exceptions, events, and logs frequently carry sensitive data.

Testing metrics, spans, and redacted data with a test registry or exporter turns custom observability into a verifiable contract. When registries, exporters, Collectors, and Java agents are tested at the right layer, teams can trust request counts, latencies, tokens/costs, trace relationships, and evaluation provenance without risking cardinality explosions or leaking prompts, tool arguments, and secrets into telemetry.
