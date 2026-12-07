# Testing Events, Exceptions, Links, and Span Ending

OpenTelemetry instrumentation testing needs to verify not only whether a span is created, but also the content and lifecycle of the span. A span can contain events describing key milestones, exception events recording errors, links representing causal relationships to other spans, and an end timestamp defining the measured operation duration. If any of these are wrong, the trace may still appear in the backend without enough context for investigation.

For Java/Spring Boot applications, instrumentation logic can be verified at the unit test level using the OpenTelemetry SDK and `InMemorySpanExporter`. This lets you retrieve completed `SpanData` and verify span name, attributes, events, exceptions, links, status, and end timing without sending data over the network. Integration tests then verify that instrumentation works alongside the Spring context, Java Agent, or Collector in a production-like environment.

## What to verify in a span

| Component | Meaning | Recommended assertions |
| --- | --- | --- |
| Span name/kind | Describes the operation and client/server/internal/producer/consumer role. | Accurate name, `SpanKind` matches semantics. |
| Attributes | Structured context for the operation. | Accurate key/value, no sensitive data or unnecessary dynamic IDs. |
| Events | Milestones occurring during the span's lifetime. | Accurate event name, timestamp, and attributes. |
| Exception event | Error occurring inside the span. | `exception` event present, appropriate exception attributes, and `ERROR` status when the operation fails. |
| Links | Causal relationship to another span context. | Linked `SpanContext` and link attributes are accurate. |
| End time | Moment the operation completes. | Span is ended on both success and failure; data is exported only after end. |
| Parent/context | Relationship to the active span. | Accurate parent, context restored after scope closes. |

Do not merely assert that the exporter holds one span. Verify the data that the observability system actually needs to diagnose requests.

## Adding the testing library

`InMemorySpanExporter` lives in the `opentelemetry-sdk-testing` artifact. Use the same version as the application's OpenTelemetry SDK and instrumentation artifacts. If the project manages dependencies with the OpenTelemetry BOM, import the BOM once to avoid version drift.

Maven example:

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
    <artifactId>opentelemetry-sdk</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-sdk-testing</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
```

`${otel.version}` must be the BOM version chosen by the project. Do not mix SDK testing from one version with SDK runtime from another version.

## Setting up InMemorySpanExporter for JUnit 5

`InMemorySpanExporter` holds finished spans in memory for tests to inspect. Use `SimpleSpanProcessor` so the exporter receives spans immediately when they end; this is convenient for unit tests since there is no batch interval wait.

```java
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.sdk.testing.exporter.InMemorySpanExporter;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.SimpleSpanProcessor;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;

class InstrumentationTest {
    private InMemorySpanExporter exporter;
    private SdkTracerProvider tracerProvider;
    private Tracer tracer;

    @BeforeEach
    void setUp() {
        exporter = InMemorySpanExporter.create();
        tracerProvider = SdkTracerProvider.builder()
                .addSpanProcessor(SimpleSpanProcessor.create(exporter))
                .build();
        tracer = tracerProvider.get("com.example.orders");
    }

    @AfterEach
    void tearDown() {
        tracerProvider.shutdown();
    }
}
```

Create a separate exporter/provider per test so data from a previous test does not affect the next test. If reusing an exporter, call `reset()` between tests and ensure the provider is shut down at the end. `SimpleSpanProcessor` fits small tests; production typically uses a batch processor to reduce export overhead.

## Testing events and event attributes

An event records a milestone within a span's lifetime, such as validation completing, a retry starting, or a fallback being used. An event does not create a new child span; it lives on the current span and has its own timestamp.

Example adding an event with attributes:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.Span;

Span span = tracer.spanBuilder("order.validate").startSpan();
try {
    span.addEvent("order.validation.completed",
            Attributes.of(
                    AttributeKey.stringKey("order.priority"), "standard",
                    AttributeKey.booleanKey("order.has_items"), true));
} finally {
    span.end();
}
```

After the span ends, read `SpanData` and verify the event:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.sdk.trace.data.EventData;
import io.opentelemetry.sdk.trace.data.SpanData;

SpanData data = exporter.getFinishedSpanItems().get(0);
assertEquals("order.validate", data.getName());
assertEquals(1, data.getEvents().size());

EventData event = data.getEvents().get(0);
assertEquals("order.validation.completed", event.getName());
assertEquals("standard", event.getAttributes().get(
        AttributeKey.stringKey("order.priority")));
assertTrue(event.getAttributes().get(
        AttributeKey.booleanKey("order.has_items")));
```

When testing multiple events, do not rely on order if code may emit events from multiple branches or async callbacks. Find events by name and inspect attributes. Do not put emails, tokens, request bodies, card numbers, or personal identifiers into events just to make assertions easier to write.

### Choosing an event vs. a child span

Use an event for a brief milestone inside the current operation. Use a child span when the operation has its own duration and needs an independent parent-child relationship, status, or attributes. For example, "cache fallback activated" can be an event; an HTTP call to another service should be a client span.

Do not create an event for every loop iteration or every record in a batch if the count can be very large. Excessive events bloat span payloads and increase memory, network, and backend indexing costs.

## Testing exception events and span status

When an operation throws an exception, instrumentation typically records the exception on the span and sets status `ERROR`. `recordException()` creates an event per the exception convention; recording the event should not be assumed to automatically set `ERROR` status in all cases. Explicitly set status when the operation fails.

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;

Span span = tracer.spanBuilder("inventory.reserve").startSpan();
try {
    reserveInventory();
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR, "inventory reservation failed");
    throw exception;
} finally {
    span.end();
}
```

Verify exception event and status:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.sdk.trace.data.SpanData;

SpanData data = exporter.getFinishedSpanItems().get(0);
assertEquals(StatusCode.ERROR, data.getStatus().getStatusCode());
assertTrue(data.getEvents().stream()
        .anyMatch(event -> event.getName().equals("exception")));
```

If you need to check exception attributes, verify `exception.type` and `exception.message` on the event. Avoid asserting the full stack trace because file paths, line numbers, and frames can change by compiler/runtime. Do not put exception content containing secrets into status descriptions or logs.

### Do not record the same exception multiple times

An exception may pass through multiple layers. If every layer calls `recordException()` on the same span or creates multiple spans and records the same exception, the trace will contain duplicate events and create noise. Choose the layer responsible for recording errors at the appropriate operation boundary; other layers can add context or rethrow without re-recording the same exception on the same span.

Do not swallow an exception just to give the span an `OK` status. If an exception is handled into a successful fallback, determine status based on the operation's semantics and whether the error still represents a failure to the caller.

## Testing links between spans

A span link represents a causal relationship to another `SpanContext` without making it the parent. Links are useful for batch consumers processing multiple messages, fan-in, workflows, or async tasks with multiple origins. Parent-child typically models a call tree; links allow one span to reference multiple contexts or a context unsuitable as a parent.

Links are added via `SpanBuilder` before the span starts:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.TraceFlags;
import io.opentelemetry.api.trace.TraceState;

SpanContext producerContext = SpanContext.create(
        "0123456789abcdef0123456789abcdef",
        "0123456789abcdef",
        TraceFlags.getSampled(),
        TraceState.getDefault());

Span consumerSpan = tracer.spanBuilder("orders.batch.process")
        .addLink(producerContext,
                Attributes.of(AttributeKey.stringKey("messaging.operation"), "process"))
        .startSpan();
try {
    processBatch();
} finally {
    consumerSpan.end();
}
```

In a real application, obtain `SpanContext` from propagated message metadata or from an extracted context. Do not fabricate fake Trace IDs/Span IDs in production code. The two IDs in the example merely illustrate a valid context for a unit test.

Test the link:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import io.opentelemetry.sdk.trace.data.SpanData;

SpanData data = exporter.getFinishedSpanItems().get(0);
assertEquals(1, data.getLinks().size());
assertEquals(producerContext,
        data.getLinks().get(0).getSpanContext());
assertEquals("process", data.getLinks().get(0).getAttributes().get(
        AttributeKey.stringKey("messaging.operation")));
```

When a batch processes multiple messages, test the link count and verify each link points to the right producer context. Do not assume a consumer span has only one link. Also do not use a link instead of a parent when the actual relationship is a synchronous child call.

## Verifying spans are exported only after end

A span represents an operation with a start and end time. The SDK normally exports a completed span only after `end()` is called. If you forget to call `end()`, the span may never appear in the exporter and the batch processor may hold resources longer than necessary.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.opentelemetry.api.trace.Span;
import io.opentelemetry.sdk.trace.data.SpanData;

Span span = tracer.spanBuilder("cache.refresh").startSpan();
assertTrue(exporter.getFinishedSpanItems().isEmpty());

span.end();

assertEquals(1, exporter.getFinishedSpanItems().size());
SpanData data = exporter.getFinishedSpanItems().get(0);
assertTrue(data.getEndEpochNanos() >= data.getStartEpochNanos());
```

`SimpleSpanProcessor` exports synchronously when the span ends, so assertions can read the exporter immediately after `end()`. If using `BatchSpanProcessor`, call `forceFlush()` or wait via an appropriate synchronization mechanism in the test; do not use a fixed `Thread.sleep()` to guess when batch export runs.

### Always end spans in finally

Ending the span in `finally` guarantees both success and exceptions close the span:

```java
Span span = tracer.spanBuilder("payment.authorize").startSpan();
try {
    authorizePayment();
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR, "authorization failed");
    throw exception;
} finally {
    span.end();
}
```

Do not call `end()` only on the success branch. For async work, the span must end when the async work actually completes, not immediately after a method returns an unexecuted `CompletionStage` or `Mono`.

### Ended spans are no longer mutable targets

Add events, attributes, status, and links at the proper time before the span ends. After `end()`, do not rely on adding events/attributes to update already exported `SpanData`. If you need to record an operation that happens later, create a span/event on another active span.

## Testing Scope and context restoration

When a span is made current, code running inside the scope can retrieve the span via `Span.current()`. Closing the `Scope` must restore the previous context, even if the code throws an exception.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import io.opentelemetry.api.trace.Span;
import io.opentelemetry.context.Scope;

Span previous = Span.current();
Span span = tracer.spanBuilder("request.handle").startSpan();
try (Scope scope = span.makeCurrent()) {
    assertEquals(span.getSpanContext(), Span.current().getSpanContext());
} finally {
    span.end();
}
assertEquals(previous.getSpanContext(), Span.current().getSpanContext());
```

Do not carry a `Scope` across thread boundaries. For executors, `CompletableFuture`, Reactor, or message listeners, propagate context using the corresponding mechanism. Test context on the receiving thread/callback, not only on the thread that created the span.

## Testing an operation with events, exceptions, and end

You can write a small service to test these behaviors together. In production, the tracer should be injected or obtained from the configured OpenTelemetry SDK/Java Agent; the example below illustrates manual instrumentation:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;

class InventoryService {
    private final Tracer tracer;

    InventoryService(Tracer tracer) {
        this.tracer = tracer;
    }

    void reserve(boolean available) {
        Span span = tracer.spanBuilder("inventory.reserve").startSpan();
        try {
            span.addEvent("inventory.check.started");
            if (!available) {
                throw new IllegalStateException("inventory unavailable");
            }
            span.addEvent("inventory.reservation.completed");
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR, "inventory reservation failed");
            throw exception;
        } finally {
            span.end();
        }
    }
}
```

Unit tests can invoke `reserve(true)` and verify the success event and non-`ERROR` status; invoke `reserve(false)` and verify the exception event, `ERROR` status, and that the span still appears after ending. Assert exact event counts per execution path.

Do not record `orderId`, emails, or sensitive inventory details in events just for testing. Use synthetic attributes with a small value domain such as `inventory.region` or `inventory.source` if attributes need testing.

## Testing with BatchSpanProcessor

In real applications, `BatchSpanProcessor` is typically used to reduce export frequency. Therefore, tests should not assume a span will appear immediately in the exporter after `end()`.

Flush verification example:

```java
import java.util.concurrent.TimeUnit;

import io.opentelemetry.sdk.common.CompletableResultCode;

span.end();
CompletableResultCode flushResult = tracerProvider.forceFlush();
flushResult.join(10, TimeUnit.SECONDS);

assertEquals(1, exporter.getFinishedSpanItems().size());
```

Set a bounded timeout so the test does not hang. If flush fails or times out, fail the test explicitly rather than proceeding to assert on an empty list. `forceFlush()` flushes all processors on the provider; use it only in tests or necessary lifecycle hooks, not on every production request.

## Testing Spring Boot integration

Unit tests with an in-memory exporter verify span creation logic. Integration tests must confirm instrumentation works inside the Spring context and frameworks in use:

- Start the context with `@SpringBootTest` or an appropriate test slice.
- Call a test HTTP endpoint to generate a server span.
- Perform a dependency call (HTTP client, JDBC, or messaging) to verify the client span.
- Verify context propagates and parent-child relationships are accurate.
- Check that exception handlers preserve appropriate error info without recording duplicate exception events.
- Close the context after the test so the SDK/provider shuts down cleanly.

If the Java Agent is part of production, run an integration test that starts a JVM with that agent or a smoke test in staging. Unit tests creating their own SDK provider do not prove the Java Agent is loaded in real deployments.

With Spring Boot auto-configuration, avoid creating a second global `SdkTracerProvider` just for testing if the starter/agent already owns the provider. Inject `OpenTelemetry`/`Tracer` from the context and wire a test exporter through supported test configuration. When overriding beans, ensure only one provider is active to avoid duplicate spans or inconsistent context.

## Testing OTLP and Collector separately

In-memory exporters do not test OTLP serialization, DNS, TLS, authentication, Collector processors, or backend ingestion. Those pieces require separate integration tests:

1. Start a test Collector with an OTLP receiver and a debug exporter or test backend.
2. Configure the application/SDK to send OTLP to the test endpoint.
3. Generate a canary request with known span name and attributes.
4. Verify Collector receiver accepted metrics increase.
5. Verify exporter/debug output contains the expected events, exceptions, links, and status.
6. Verify the backend can query the span and trace context properly.
7. Induce network/TLS/auth errors to confirm tests detect export failures.

Keep test endpoints and credentials isolated to the test environment. Never use a production backend or record real personal data in integration tests.

## Common instrumentation testing mistakes

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Exporter has no spans | Forgot `end()`, non-recording sampler, or provider missing processor. | Check sampler, provider wiring, and `finally` end. |
| Span exists without event | Event added after end or code path did not execute. | Add event before end and assert the specific path. |
| Exception event exists but status still `UNSET` | Called `recordException()` without setting status. | Set `StatusCode.ERROR` when the operation fails per semantics. |
| Duplicate exception events | Multiple layers record the same exception on the same span. | Pick one boundary responsible for recording exceptions. |
| Link missing | Link added after span started or invalid context. | Use `SpanBuilder.addLink()` before `startSpan()` and check IDs. |
| Span missing immediately after end | Using `BatchSpanProcessor` without flushing. | Call `forceFlush()` with a bounded timeout in tests. |
| Wrong parent/context in callback | Context not propagated across async boundary. | Use context propagation and test inside executor/reactive callbacks. |
| Tests pass but production has no spans | Unit tests do not run the Java Agent or real runtime config. | Add agent smoke/integration tests with real topology. |

## Checklist for each assertion type

**Events**

- Event name clearly describes the action.
- Event is added before the span ends.
- Attributes have accurate data types and values.
- Do not create excessive events or include sensitive data.

**Exceptions**

- Exception event is recorded exactly once at the appropriate boundary.
- Span status is set to `ERROR` when the operation fails.
- Exception type/message is useful without leaking secrets/PII.
- Span is still ended in `finally` when the exception is rethrown.

**Links**

- Link points to the right Trace ID/Span ID and `TraceFlags`.
- Link is added when building the span, before `startSpan()`.
- Use links for causal relationships that are not parent-child.
- Batch consumers may have multiple links and should be tested thoroughly.

**End/lifecycle**

- Span is ended on both success and failure.
- Scope is closed and previous context is restored.
- Batch processor is force-flushed in tests when needed.
- Async spans end only when the work actually finishes.

## Principles for maintainable tests

- Use an in-memory exporter to assert on `SpanData`, rather than fragile string matching on console logs.
- Create an isolated provider/exporter per test or reset explicitly.
- Verify key semantics and attributes, avoiding reliance on stack traces or exact timestamps.
- Do not use fixed sleeps to wait for batches; use `forceFlush()` with a timeout.
- Do not test implementation details that are not part of the instrumentation contract.
- Test success, exceptions, links, end timing, and context restoration.
- Add integration tests for Java Agent, Spring Boot, OTLP, and Collector.
- Never allow tests to send real telemetry to production backends.

Testing events, exceptions, links, and span ending ensures traces carry sufficient context to explain what happened in a Java/Spring Boot application. Use `InMemorySpanExporter` to inspect `SpanData` after spans finish; confirm events and attributes, exception events with `ERROR` status, links added before start, and `end()` running on both success and failure. Combine unit tests with Spring/Java Agent and OTLP/Collector integration tests to verify both code-level semantics and the real telemetry path.
