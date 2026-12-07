# Custom Spans and the OpenTelemetry API with the Datadog SDK

Automatic instrumentation typically shows requests passing through the HTTP server, databases, caches, and supported libraries. However, a business step such as pricing calculation, policy selection, or transaction preparation may not appear as an easily understandable block of time. Custom spans help name and measure that missing step.

In Java/Spring Boot, you can write custom instrumentation using the OpenTelemetry Tracing API and let the running Datadog Java SDK handle creating, processing, and shipping telemetry. This lesson uses a JVM loaded with `dd-java-agent.jar` sending APM through the Datadog Agent; it does not require migrating the entire application to a new OTLP pipeline.

## 1. Create Spans to Answer a Specific Question

Before adding code, write down the question the span should answer. For example:

| Question | Appropriate instrumentation |
| --- | --- |
| How long does order pricing take? | A span wrapping one pricing calculation |
| Did the request come from web or mobile? | A classification attribute on the appropriate span |
| Why did the request make a slow database call? | Inspect existing JDBC spans; add business context if needed |
| Was this utility method called? | A log/metric or profiling tool may suffice |
| Which request owns an asynchronous task? | Proper context propagation and span lifecycle |

Not every method needs a span. Pick boundaries meaningful to investigations, such as `orders.price.calculate`, instead of adding a span around every addition or every item in a large loop.

A desired trace tree:

```text
HTTP POST /orders                 ← auto instrumentation
└─ orders.price.calculate         ← custom span
   ├─ HTTP pricing-service        ← auto instrumentation if supported
   └─ JDBC query                  ← auto instrumentation if supported
```

If an HTTP call already has an automatic span, adding an identical manual HTTP span clutters the trace tree and inflates volume. The custom span in the example represents the business pricing boundary, not a duplicate of HTTP integration.

## 2. Distinguish API, SDK, Java Agent, and Exporter

| Component | Role |
| --- | --- |
| OpenTelemetry Tracing API | Interfaces to obtain a tracer, create spans, attach attributes, and manage context |
| Datadog Java SDK | Implementation handling instrumentation and telemetry per Datadog configuration |
| `dd-java-agent.jar` | Artifact loaded by the JVM to enable the SDK/instrumentation in this lesson's model |
| Datadog Agent | Receives APM data per deployment topology and forwards it to Datadog |
| Exporter/transport | Data shipping path; chosen by runtime/pipeline configuration |

The application depends on the API to compile code, while the runtime supplies the implementation. Datadog instructs using the OpenTelemetry API for custom instrumentation and depending only on the API, without adding a standalone OpenTelemetry SDK into this same bridge model. [Server-side custom instrumentation guide](https://docs.datadoghq.com/tracing/trace_collection/custom_instrumentation/server-side/).

Do not manually instantiate `OpenTelemetrySdk`, `SdkTracerProvider`, or exporters in code just to make an example run when the Datadog agent is already the intended implementation. Two implementations or two agents owning instrumentation can create duplicate data, split context, or ship over two separate pipelines.

This is the lesson's architectural choice. If a system intentionally uses a separate OpenTelemetry SDK/Collector, design that pipeline per its documentation rather than mixing configuration snippets from both models.

## 3. Prepare Dependencies and Enable API Support

The application needs the dependency with coordinates:

```text
io.opentelemetry:opentelemetry-api
```

Maven example, with property `otel.api.version` defined in build configuration as a chosen compatible version:

```xml
<dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-api</artifactId>
    <version>${otel.api.version}</version>
</dependency>
```

If the project already manages versions with an appropriate BOM/dependency management setup, use that mechanism consistently. Do not add two API versions or copy the agent JAR into Spring Boot's dependency directory in place of JVM configuration.

API and tracer versions must be compatible; pin them in your build and deployment process. Identical package names do not prove every new API feature is supported by an older tracer.

In this custom tracing API model, enable the bridge per Datadog's Java guide:

```bash
DD_SERVICE=orders-api \
DD_ENV=dev \
DD_VERSION=1.4.0 \
DD_TRACE_OTEL_ENABLED=true \
DD_TRACE_AGENT_URL=http://127.0.0.1:8126 \
java -javaagent:/opt/datadog/dd-java-agent.jar \
  -jar /opt/orders/orders-api.jar
```

You can use the corresponding JVM system property `-Ddd.trace.otel.enabled=true` before `-jar`. Verify the appropriate setting for your running SDK version. Enabling `DD_TRACE_OTEL_ENABLED` enables OpenTelemetry Tracing API support; this flag alone does not select OTLP trace export. [Java SDK configuration documentation](https://docs.datadoghq.com/tracing/trace_collection/library_config/java/).

Loopback in the example only holds when the trace receiver is reachable there from the JVM. In a separate container, use the endpoint for your actual topology.

## 4. Five Concepts in a Custom Span

| Concept | Practical meaning |
| --- | --- |
| Tracer | API object used to create spans for an instrumentation scope |
| Span | Time interval of an operation |
| Parent context | Causal relationship/parent span used when creating a span |
| Scope | Interval during which a span's context becomes current on the running execution thread |
| End | Marks that the span's operation has finished |

The name passed to `getTracer(...)` identifies the instrumentation scope, not a way to change `DD_SERVICE`. One service can have multiple libraries or instrumentation layers creating spans.

When creating a span, the current context is used as parent unless explicitly overridden. Creating a span does not automatically make that span current. You must manage scope so inner operations get the right relationship. [OpenTelemetry Java API documentation](https://opentelemetry.io/docs/languages/java/api/).

Distinguish the two closing actions:

```text
Close scope → restore previous current context
end span    → finish the operation's time interval
```

Doing only one leaves the lifecycle incomplete. An un-ended span may not be reported properly; an unclosed scope can cause subsequent work on the thread to use the wrong context.

## 5. Complete Example for a Synchronous Operation

The class below wraps a synchronous pricing calculation. `Supplier<BigDecimal>` represents existing application logic; any exception escaping the supplier is treated as a failed pricing operation per this example's contract.

```java
package example.orders.observability;

import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import java.math.BigDecimal;
import java.util.function.Supplier;

public final class PricingTelemetry {
    private static final Tracer TRACER =
            GlobalOpenTelemetry.getTracer("example.orders.pricing");

    public BigDecimal calculate(
            String channel,
            int lineCount,
            Supplier<BigDecimal> operation) {

        Span span = TRACER.spanBuilder("orders.price.calculate")
                .setSpanKind(SpanKind.INTERNAL)
                .setAttribute("orders.channel", normalizeChannel(channel))
                .setAttribute("orders.line_count", (long) lineCount)
                .startSpan();

        try (Scope ignored = span.makeCurrent()) {
            BigDecimal result = operation.get();
            span.setAttribute("orders.result", "calculated");
            return result;
        } catch (RuntimeException failure) {
            span.setAttribute("orders.result", "failed");
            span.recordException(failure);
            span.setStatus(StatusCode.ERROR, "pricing operation failed");
            throw failure;
        } finally {
            span.end();
        }
    }

    private static String normalizeChannel(String channel) {
        if ("web".equals(channel) || "mobile".equals(channel)) {
            return channel;
        }
        return "other";
    }
}
```

Usage from a service currently handling a request:

```java
BigDecimal total = pricingTelemetry.calculate(
        "web",
        3,
        () -> pricingEngine.calculateCurrentOrder());
```

In the usage snippet, `pricingTelemetry` and `pricingEngine` are objects already created or injected by the application. Existing pricing logic stays inside the supplier; the telemetry class neither alters pricing nor swallows exceptions.

`SpanKind.INTERNAL` fits an internal business step in this example. Do not set `CLIENT` just because an HTTP call runs inside; a separate HTTP client span can already be created by integration and serves a different purpose.

## 6. Reading the Lifecycle in the Example

Sequence of a successful call:

```text
Request span is current
    ↓ startSpan
Creates orders.price.calculate with parent from request context
    ↓ makeCurrent
Makes custom span current within scope
    ↓ operation.get()
Runs business logic; child instrumentation uses matching context
    ↓ close scope
Restores previous context
    ↓ finally / end
Ends custom span
```

If the supplier throws an exception, try-with-resources still closes the scope. Catch records info onto the created `span` variable, then rethrows the error. `finally` ends the span for both success and failure branches.

Do not call `Span.current().end()` to end a span that your code does not own. The current span may be an HTTP span managed by auto-instrumentation. Only the owner of a span's lifecycle should decide to end it.

If the method is invoked outside a request or context-bearing task, the custom span can become a root. That is not automatically a bug: compare against design. If it was expected to be a child yet became a root, check context propagation instead of altering trace IDs manually.

Per the Tracing API, ending a span and detaching the active context are separate operations; ending a parent also does not automatically end still-running children. [OpenTelemetry Tracing API specification](https://opentelemetry.io/docs/specs/otel/trace/api/).

## 7. Attach Attributes to the Current Span When No Extra Timing Is Needed

If you only need to classify a step that already has a suitable span, you can add attributes without creating a new custom span:

```java
import io.opentelemetry.api.trace.Span;

Span current = Span.current();
current.setAttribute("orders.flow", "checkout");
current.setAttribute("orders.priority", "normal");
```

This snippet must execute where the intended span is current. If it runs inside a JDBC span or a child custom span, the attributes attach to that current span and are not automatically copied up to the HTTP entry span.

Before setting attributes, identify where you will query them:

| Question | Span to consider placing attributes on |
| --- | --- |
| Find requests by business flow | Entry span or the span request queries actually target |
| Analyze the pricing step | Custom pricing span |
| Determine provider call outcome | Matching provider operation span |

Do not store a request's `Span` in a singleton field and reuse it on a later request. A span represents a single operation execution; a tracer or telemetry helper can be shared, whereas current context must be retrieved inside the active execution flow.

## 8. Controlled Naming, Attributes, and Error Data

Span names should be stable:

```text
Recommended:
  orders.price.calculate
  orders.policy.evaluate
  orders.reservation.prepare

Avoid putting dynamic values in names:
  orders.price.calculate.order-984321
  evaluate.customer-alice@example.test
```

Use attributes with clear types and bounded value sets to describe differences. For example, `orders.channel` has `web`, `mobile`, `other`; `orders.line_count` is numeric; `orders.result` is a defined outcome set.

Do not serialize entire orders, request bodies, or customer objects onto spans. They can contain sensitive data, inflate payload size, and be hard to query. A group code or controlled classification usually suffices for investigation.

The keys in this lesson are an illustrative business namespace, not attributes Datadog automatically generates for every application. For standard HTTP, database, or messaging operations, review semantic conventions and existing integrations before inventing a parallel key set.

## 9. Distinguish Exceptions, Error Status, and Business Outcomes

`recordException(...)` records exception details; marking a span as errored is a separate decision. When an operation fails, also use `setStatus(StatusCode.ERROR, ...)`, for instance. Do not treat recording an exception alone as fulfilling all error classification needs. [OpenTelemetry exception recording guide](https://opentelemetry.io/docs/specs/otel/trace/exceptions/).

Three situations to distinguish:

| Situation | Representation matching operation contract |
| --- | --- |
| Pricing service timeout prevents calculating price | Pricing span fails; record exception and error status |
| Customer is ineligible for promotion | Business outcome can be `not_eligible`, not automatically a technical error |
| First call fails yet retry finishes pricing | Attempt span can error; overall span reflects final outcome per design |

If business logic uses exceptions for expected rejections, do not mechanically catch every `RuntimeException` as in the example. Separate exception types or return domain outcomes for accurate classification.

Use short, stable status descriptions. Exception messages/stacks can contain input data or external system details; audit how the application builds exceptions before emitting them to telemetry. Do not put real payloads into error descriptions.

Do not unconditionally set `OK` at the end to "mark completion," as doing so can override an error status recorded earlier. Normal success can keep the default status per the API and applicable instrumentation conventions.

## 10. Context When Crossing to an Executor

Having a current context on the calling thread does not mean every thread automatically sees the same context. For executors, `CompletableFuture`, `@Async`, or reactive pipelines, verify SDK automatic support and the actual execution path before adding manual code.

When explicit propagation is needed, the principle is capturing context where work is submitted, then activating and closing scope on the worker thread executing the work. Example synchronous pricing invoked inside an async task:

```java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import java.math.BigDecimal;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public CompletableFuture<BigDecimal> calculateAsync(
        Executor executor,
        PricingTelemetry telemetry,
        java.util.function.Supplier<BigDecimal> calculation) {

    Context captured = Context.current();

    return CompletableFuture.supplyAsync(() -> {
        try (Scope ignored = captured.makeCurrent()) {
            return telemetry.calculate("web", 3, calculation);
        }
    }, executor);
}
```

This illustrative method lives in an application class with access to `PricingTelemetry`; executor and supplier are provided by the caller. The custom span starts when the worker actually runs. Hence, this span's duration measures work inside the worker, excluding prior queue wait time.

Do not open a scope on the submitting thread and try to close it on the worker. Each scope must close on the exact thread/context where it was activated. Do not cache one request context to reuse across unrelated requests.

If the SDK already propagates context properly for your executor, do not add another context-management wrapper just to achieve the same result. Use actual parent/child test cases to decide.

## 11. Measure Async and Reactive Against Real Completion

The following code means something different from measuring the entire task:

```text
start span
try:
    return startAsyncWork()
finally:
    end span
```

If `startAsyncWork()` returns a future before work finishes, the span only measures submission/scheduling. It does not automatically extend until the future completes.

Before creating an async span, decide what to measure:

| Goal | Time interval to represent |
| --- | --- |
| Submission/scheduling time | From submit start until submit returns |
| Queue wait time | From task acceptance until worker starts |
| Processing time | From worker start until processing completes |
| Full task | From async contract start until completion/failure/cancellation |

To measure the full task, bind span lifecycle to completion—including exceptions and cancellations—while avoiding double-ending across competing callbacks. Individual execution scopes must still close properly rather than staying open on a thread throughout the async wait.

With Reactor, a method returning `Mono` or `Flux` does not mean the pipeline has been subscribed to and completed. The synchronous scope pattern in this lesson is not a recipe for measuring an entire reactive pipeline. Use integrations and context/lifecycle mechanisms appropriate for Reactor and the running SDK, then verify subscription and completion with real data.

## 12. Datadog @Trace Is Another Option for Method Boundaries

For a simple synchronous method, Datadog provides `@Trace` via dependency `com.datadoghq:dd-trace-api`. When the JVM has a compatible `dd-java-agent.jar`, the annotation can create a span for the method. [Annotation-based custom instrumentation example](https://docs.datadoghq.com/tracing/guide/tutorial-enable-java-container-agent-host/).

Example declaration:

```java
import datadog.trace.api.Trace;

@Trace(
    operationName = "orders.policy.evaluate",
    resourceName = "OrderPolicy.evaluate")
public PolicyResult evaluate(OrderInput input) {
    return evaluateRules(input);
}
```

`PolicyResult`, `OrderInput`, and `evaluateRules` are existing business types and logic in the example. To compile, use a `dd-trace-api` version compatible with the tracer in your application dependencies.

Pick one span-creation method for the same boundary. Wrapping `evaluate` in an OpenTelemetry span and also adding `@Trace` to the same method can create two spans with duplicate meaning. The OpenTelemetry API fits when you need explicit control over a code block, attributes, and lifecycle; the annotation is convenient for SDK-supported method boundaries.

Do not use options that detach parents or force new roots just to make custom spans easier to spot. The relationship to the calling request is crucial data for investigation.

## 13. Verify Custom Spans Link Properly into Traces

A verification run should start with a request carrying a non-sensitive test identifier and a clear timestamp. Sequence:

1. Confirm the JVM actually loaded the Datadog Java agent and OpenTelemetry API support is active.
2. Call the endpoint exercising the exact business branch with the custom span.
3. Locate the request in APM by service, environment, and time.
4. Open the trace and verify the custom span appears as a child in the expected position.
5. Check whether duration covers the intended work.
6. Check whether attributes sit on the right span with the right types.
7. Run the failure case and confirm status/exception and application output remain valid.
8. Re-run via executor/reactive branches if present to verify context propagation.

Do not check span count alone. A custom span that exists yet stands alone as an unintended root, has near-zero duration from premature ending, or puts attributes on the wrong span still fails the goal.

Cases to include in your test suite:

| Case | Expectation |
| --- | --- |
| Synchronous success | Child span under request with fitting outcome and duration |
| Synchronous failure | Span ends, error classified, exception still propagates per contract |
| Expected business rejection | Outcome described accurately without turning every rejection into a technical error |
| Async worker | Correct context, scope does not leak to next task |
| Sequential requests on same thread pool | Does not accidentally inherit previous request's parent |
| Intentionally parentless by design | New root span is intentional behavior |
| SDK/bridge inactive in test env | Recognizes missing telemetry rather than assuming the API ships data on its own |

## 14. Valid Span Context Does Not Equal Retained Span

Three distinct questions:

```text
Is there a valid span context?
Is the span actively recording data?
Was the final data ingested and indexed for historical search?
```

Having context preserves trace relationships. It does not guarantee the span is kept at every stage. `isRecording()` also is not end-to-end confirmation that a span reached Datadog or was indexed for retention.

If a custom span is missing, triage by layer:

| Layer | What to check |
| --- | --- |
| Code | Did the branch execute; did the span start/end? |
| Runtime | Are agent and bridge active; is API version compatible? |
| Context | Was current parent right; did scope leak? |
| Transport/ingestion | Does tracer reach Agent and is data ingested? |
| Retention/search | Is the span indexed in the queried source and window? |

A span may be visible inside a trace without automatically becoming independently searchable in every dataset. If you want to filter by `orders.channel` or `orders.result`, check queries targeting the span holding those attributes and the applicable retention policy.

Do not change sampling to keep everything just to mask instrumentation bugs. Prove the span is created properly first, then pick retention matching operational goals and cost.

## 15. Monitor Volume and Operational Effort After Adding Custom Spans

One business span per request can add significant data volume under high traffic. A span inside a loop scales with both traffic and element count.

Example:

```text
100 requests/sec
1 pricing span/request
→ ~100 custom spans/sec before sampling decisions

100 requests/sec
200 line-item spans/request
→ ~20,000 custom spans/sec before sampling decisions
```

These numbers model span count, not exact ingestion, indexing, or billing formulas. Attribute sizes, sampling, and retention also determine actual usage.

After deployment, measure:

- Ingested spans and bytes per request across comparable traffic.
- Indexed spans within the intended retention scope.
- Application latency and resources after an appropriate warmup.
- Share of investigations gaining useful evidence from the custom span.

If a span does not help form hypotheses, distinguish outcomes, or isolate a meaningful block of time, revisit that boundary. An explainable trace is usually more useful than one packed with tiny boxes.

## 16. Common Errors

| Symptom | Causes to check | How to verify |
| --- | --- | --- |
| Code compiles yet no custom span appears | API-only present; runtime bridge/agent inactive | Startup config and actual SDK |
| Auto spans appear yet OTel custom spans are missing | API support disabled or version incompatible | OTel API config and dependencies |
| Custom span stands alone as root | Lost parent context or parent explicitly cleared | Context at `startSpan` time |
| HTTP/JDBC spans do not nest under custom span as expected | Custom span not made current | Scope around business block |
| Requests link together mistakenly | Scope/context kept past lifecycle | Sequential requests on same thread pool |
| Async span is too short | Ended on future return instead of work completion | Start/end points and completion callbacks |
| Exception recorded yet not flagged as error as expected | Only recorded exception without setting status per contract | Error branch and API convention |
| Two spans measure the same method | Annotation combined with manual span or duplicate instrumentation | Inventory of span-creating mechanisms |
| Span name changes per request | Dynamic IDs/inputs placed in span name | Stable naming rules |
| Attribute query returns nothing despite visible in trace | Wrong target span or retention dataset | Attribute, span ID, and query source |

## 17. Lab Exercise

In a test Spring Boot service that already has HTTP tracing:

1. Pick a synchronous business step lacking a clear boundary in the trace.
2. Write the investigative question the custom span will answer.
3. Add a compatible OpenTelemetry API dependency and enable API support via the Datadog Java SDK.
4. Create a span with a stable name, two classification attributes, and a fully closed lifecycle.
5. Run success, technical failure, and expected business rejection cases.
6. Verify parent/child relationships, status, exceptions, and actual duration.
7. Move one call onto an executor and verify context is neither lost nor leaked to another request.
8. Test querying the attributes on the custom span directly in the appropriate dataset.
9. Measure added data per request and explain why that span boundary is useful.

Results must prove both business correctness and telemetry correctness: which operation the custom span measures, which request it belongs to, where it ends, and what extra evidence it gives operators.