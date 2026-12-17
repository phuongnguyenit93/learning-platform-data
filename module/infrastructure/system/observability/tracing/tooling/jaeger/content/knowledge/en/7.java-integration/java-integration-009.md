# Adding Meaningful Business Spans with the OpenTelemetry API

In the **OBSERVABILITY_TRACING_TOOLING_JAEGER** module, this lesson focuses on creating spans at the right business boundaries in a Java application. Jaeger v2 acts as the tracing backend: ingesting traces via OpenTelemetry Protocol (OTLP), running processing pipelines, storing data, and providing query capabilities. The OpenTelemetry API enables Java code to describe what happens during a transaction so traces reflect business meaning rather than merely a sequence of technical calls.

After this lesson, you will be able to select appropriate span boundaries, assign stable names and attributes, record events and errors, preserve parent-child relationships across synchronous or asynchronous calls, send traces to Jaeger v2, and inspect common signs when traces are missing or broken.

## 1. Where Java Spans Sit in Jaeger v2 Architecture

Jaeger v2 is built on top of the OpenTelemetry Collector. Conceptually, a trace's path spans the following layers:

| Layer | Responsibility |
|---|---|
| Java code and OpenTelemetry API | Create spans, set attributes, record events and statuses for business operations |
| OpenTelemetry SDK or Java agent | Manage tracer provider, context, sampling, batch processing, and data export |
| Jaeger v2 OTLP receiver | Ingest traces via gRPC or HTTP when the corresponding protocol is enabled |
| Collector pipeline | Run processors such as batch, memory limiter, or tail sampling if configured |
| Jaeger v2 storage and query | Persist traces to the configured backend and serve queries and visualization |

Creating spans inside the application and storing traces in Jaeger are connected yet separate responsibilities. The API may create spans properly, yet operators still see no traces if the SDK fails to export, the OTLP endpoint is wrong, the pipeline does not wire the receiver to the exporter, or storage encounters errors.

A trace describes an execution journey. A trace consists of multiple spans; each span represents an operation with start time, end time, context, attributes, and optionally events or error status. Parent-child relationships help readers understand which steps an overall operation invoked and which steps consumed time.

For example, an order placement request can produce a trace like:

~~~text
checkout.submit
├── checkout.validate
├── inventory.reserve
├── payment.authorize
└── order.persist
~~~

HTTP calls or database queries may already have spans automatically created by the Java agent or instrumented libraries. Inspect actual traces before wrapping the same operation in extra manual spans; otherwise, traces will contain duplicate span layers and become harder to read.

## 2. Selecting Business Boundaries Before Writing Code

A useful span answers: what operation is happening, where did it start, when did it finish, and what was the outcome? Start from a business flow shared and understood by both development and operations teams.

For an order checkout flow, you might choose:

- Root span **checkout.submit** wrapping receiving and handling an order placement request.
- Child span **checkout.validate** representing rule and input validation if that step is significant enough for independent analysis.
- Child span **inventory.reserve** representing stock reservation, especially when calling another service.
- Child span **payment.authorize** representing the payment authorization request.
- Child span **order.persist** representing order persistence if no suitable automatic database span exists.

There is no need to create a span for every function, statement, or getter. One span per line of code inflates data volume, lengthens traces, and distracts readers. Create spans when an operation has clear timing boundaries, is meaningful to the business flow, can fail or become slow independently, or needs correlation with an external service.

Span names should be stable and describe the operation. Use **payment.authorize** instead of **payment.authorize.order-92831**; order IDs belong in attributes if truly needed and allowed by data policies. Dynamic names make query grouping and comparison difficult.

Also distinguish three data types:

- **Span** describes an operation with duration.
- **Event** records a milestone occurring within a span, such as **checkout.validation.completed** or **retry.scheduled**.
- **Attribute** describes a span or event with structured values, such as sales channel, item count, or processing outcome.

If a milestone does not need its own duration, an event is usually sufficient. If you need to know how long the step took or analyze it as an independent unit, consider creating a child span.

## 3. Preparing the OpenTelemetry API for a Java Application

The application needs the OpenTelemetry API to compile manual instrumentation code. When the application manages the SDK itself, add the corresponding SDK and OTLP exporter. Use the OpenTelemetry BOM to keep libraries aligned:

~~~xml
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

  <!-- Only needed in applications configuring the OpenTelemetry SDK directly. -->
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-sdk</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-exporter-otlp</artifactId>
  </dependency>
</dependencies>
~~~

If the application uses the OpenTelemetry Java agent for automatic instrumentation and SDK configuration, it normally only needs the API at compile time for manual instrumentation. The agent provides the SDK, exporter, and automatic instruments at runtime. Avoid initializing a second standalone SDK if the current architecture already has the agent managing the SDK.

In self-configured applications, create a single OpenTelemetry SDK for the application lifecycle, configure the OTLP exporter with a batch span processor, set the service resource, and close the tracer provider on shutdown. Do not create a new SDK or exporter per request. In applications using dependency injection, pass the **OpenTelemetry** object into services and obtain the **Tracer** once in the constructor.

Example obtaining a tracer:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Tracer;

public final class CheckoutService {
    private final Tracer tracer;

    public CheckoutService(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer(
            "com.example.checkout",
            "1.0.0"
        );
    }
}
~~~

The instrumentation scope name (**com.example.checkout**) identifies the library or component emitting telemetry. It differs from **service.name**, which is the application service name used by Jaeger to group traces. Do not use user names, request IDs, or pod names as **service.name**.

## 4. Creating Business Spans, Recording Attributes, and Handling Errors

The following code illustrates a span wrapping an order submission operation. **CheckoutCommand** and **Receipt** represent application models; business logic lives inside **validateAndCreate**:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import java.util.Locale;

public final class CheckoutService {
    private final Tracer tracer;

    public CheckoutService(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer(
            "com.example.checkout",
            "1.0.0"
        );
    }

    public Receipt checkout(CheckoutCommand command) {
        Span span = tracer.spanBuilder("checkout.submit")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute(
                "app.checkout.channel",
                safeChannel(command.channel())
            );
            span.setAttribute(
                "app.checkout.item_count",
                command.items().size()
            );

            Receipt receipt = validateAndCreate(command);

            span.setAttribute(
                "app.checkout.result",
                receipt.status()
            );
            span.addEvent("checkout.completed");
            return receipt;
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR, "checkout failed");
            throw exception;
        } finally {
            span.end();
        }
    }

    private String safeChannel(String channel) {
        // Normalize to a finite set of values defined by the application.
        return channel == null ? "unknown" : channel.toLowerCase(Locale.ROOT);
    }

    private Receipt validateAndCreate(CheckoutCommand command) {
        // Execute business rules and produce result.
        throw new UnsupportedOperationException("Implement business logic");
    }
}
~~~

Key points in the example:

1. **startSpan()** begins timing. A span does not automatically become the current context merely by being created.
2. **makeCurrent()** places the span into the current context within the **Scope**. Spans created inside this scope inherit the current span as their parent by default.
3. **try-with-resources** closes the **Scope** even when exceptions occur, restoring the thread's prior context.
4. **finally** always calls **end()** so the span has an end timestamp even if the operation fails.
5. **recordException()** records the exception on the span; **setStatus(StatusCode.ERROR, ...)** marks the operation as failed. Keep error messages concise, helpful, and free of sensitive data.

In production code, replace **UnsupportedOperationException** with real business logic and adjust types to match the application's domain model. Never swallow exceptions just to make traces look successful. If errors must be returned to callers, preserve the application's original error behavior after recording telemetry.

### Creating Child Spans

When a business step needs separate measurement, create a child span while the parent span is active in the current context:

~~~java
private InventoryResult reserveInventory(
    Tracer tracer,
    InventoryClient inventory,
    CheckoutCommand command
) {
    Span span = tracer.spanBuilder("inventory.reserve").startSpan();

    try (Scope scope = span.makeCurrent()) {
        span.setAttribute(
            "app.inventory.item_count",
            command.items().size()
        );

        InventoryResult result = inventory.reserve(command.items());
        span.setAttribute("app.inventory.reserved", result.success());
        return result;
    } catch (RuntimeException exception) {
        span.setStatus(
            StatusCode.ERROR,
            "inventory reservation failed"
        );
        throw exception;
    } finally {
        span.end();
    }
}
~~~

If this method is called inside **checkout()** while the **checkout.submit** span's scope is active, **inventory.reserve** becomes a child span. In the example, the child span marks error status and rethrows the exception; the parent span can record the exception once at the top-level handling boundary. Pick a consistent convention to avoid repeating the same exception event on multiple spans without adding new information.

Spans default to **SpanKind.INTERNAL**, which fits internal operations. For outbound calls to another system, **SpanKind.CLIENT** describes the caller; the receiver normally uses **SpanKind.SERVER**. Instrumented HTTP, RPC, and database libraries typically create those spans automatically, so leverage them and add business spans only at orchestration layers.

## 5. Setting Attributes with Analytical Value

Attributes should help operators filter or understand traces without reading separate logs. Examples:

| Suggested Attribute | Value Type | Purpose |
|---|---|---|
| **app.checkout.channel** | String from a finite value set | Compare web, mobile, or store flows |
| **app.checkout.item_count** | Integer | Identify orders with many items |
| **app.checkout.result** | Normalized status string | Analyze business outcomes |
| **app.inventory.reserved** | Boolean | Know whether stock reservation succeeded |
| **error.type** | Stable error type per active conventions | Group technical errors |

Prefer current OpenTelemetry semantic conventions for HTTP, RPC, database, and messaging attributes. Use an application-specific namespace, such as **app.checkout.***, for business data without a matching standard convention. Do not redefine standard attributes under near-identical names if instrumentation libraries already emit them.

Principles that keep traces searchable and safe:

- Span names and grouping attributes should have finite value sets. Do not embed order IDs, emails, URLs with identifiers, or arbitrary strings into span names.
- Add business identifiers to attributes only when there is a clear investigative need, data policies permit it, and access controls and retention limits are enforced.
- Do not write tokens, passwords, API keys, payment details, personal data, or sensitive request bodies into spans or events.
- Do not repeat the exact same information on every span if readers can obtain it from the parent span or resource.
- Use accurate data types: booleans for flags, numbers for counts, strings for labels. Normalize values before recording.
- Record events only at meaningful milestones. Avoid turning events into line-by-line logs or storing large payloads.

Spans can carry high-resolution attributes, but high-cardinality values still increase storage consumption and risk data leaks. In particular, do not confuse span attributes with metric labels: each telemetry signal has distinct properties and cost profiles.

## 6. Preserving Context Across Asynchronous Flows

Parent-child relationships are accurate only when context propagates across execution boundaries. For synchronous calls, **makeCurrent()** is usually enough. With executors, callbacks, or message queues, work may execute on another thread; context attached to the old thread does not appear automatically on the new thread unless propagated.

You can capture the current context before submitting work to an executor and wrap the task with that context:

~~~java
import io.opentelemetry.context.Context;

// Call while the parent business span is the current context.
Context capturedContext = Context.current();

executor.execute(capturedContext.wrap(() -> {
    processNextStep();
}));
~~~

When **processNextStep()** creates a new span, that span can inherit the captured context. With frameworks and libraries that support OpenTelemetry, prefer built-in context propagation mechanisms to avoid redundant wrapping.

Over HTTP or messaging, context is typically carried by a propagator—commonly W3C Trace Context using the **traceparent** header and optionally **tracestate**. Ensure the sender injects context into the carrier and the receiver extracts context before starting a processing span. If a consumer handles a batch containing multiple messages from different traces, the batch-processing span may need span links to associate multiple source contexts instead of forcing an artificial parent-child relationship.

When traces break into multiple independent traces across thread, queue, or RPC boundaries, inspect propagation before adding manual spans. Adding spans cannot restore parent-child relationships if the initial trace context was lost.

## 7. Connecting a Java Application to Jaeger v2 via OTLP

To send traces from Java to Jaeger v2, configure the SDK or Java agent to point to the OTLP receiver address exposed by your Jaeger v2 deployment. Example configuration for OTLP/gRPC:

~~~bash
OTEL_SERVICE_NAME=checkout-service
OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector.observability.svc.cluster.local:4317
~~~

The DNS name in this example illustrates a Kubernetes Service in the **observability** namespace. Replace it with the actual Service and port in your cluster. Jaeger v2 needs the matching OTLP receiver enabled; the gRPC port is typically **4317**, while OTLP/HTTP is typically **4318** when HTTP is configured. If using HTTP/protobuf, set the corresponding protocol and point to the HTTP endpoint. If the cluster requires TLS or authentication, configure certificates and credentials per your deployment environment.

On the Jaeger v2 side, verify the Collector configuration includes an OTLP receiver and a trace pipeline using that receiver. The pipeline must route through necessary processors to the storage exporter used by Jaeger. Storage and query components must also reference the same backend. Exact component names and storage settings depend on your distribution and deployed backend; check the running configuration rather than assuming every cluster shares the same Service names or storage types.

A minimal Kubernetes configuration for the application can pass environment variables as follows:

~~~yaml
env:
  - name: OTEL_SERVICE_NAME
    value: checkout-service
  - name: OTEL_TRACES_EXPORTER
    value: otlp
  - name: OTEL_EXPORTER_OTLP_PROTOCOL
    value: grpc
  - name: OTEL_EXPORTER_OTLP_ENDPOINT
    value: http://jaeger-collector.observability.svc.cluster.local:4317
~~~

In real deployments, consider placing endpoints in ConfigMaps or environment-specific configs, while credentials and secret keys must come from Secrets or a secret management system. Each service should have a stable **service.name** across pods; instance identifiers like pod names or container IDs should be represented via appropriate resource attributes rather than replacing the service name.

## 8. Sampling and Its Impact on Business Spans

Sampling determines which traces are recorded and forwarded. Consequently, a span created in Java code is not guaranteed to appear in Jaeger.

**Head sampling** makes decisions in the SDK when a trace starts. This reduces data volume and transmission costs directly at the application, but may drop traces before knowing whether a request became slow or failed. In a self-configured SDK, you can use a ratio sampler that keeps decisions consistent per trace, for example:

~~~java
Sampler sampler = Sampler.parentBased(
    Sampler.traceIdRatioBased(0.10)
);
~~~

This snippet illustrates a 10% rate for root traces; child span decisions follow the parent's decision. The sampler configuration API must be applied to **SdkTracerProvider** during SDK initialization. When using the Java agent, configure the sampler through the agent's supported configuration mechanism for your deployed version.

**Tail sampling** makes decisions at the Collector after receiving spans, allowing error traces or high-latency traces to be retained even when normal traces are sampled at a lower rate. For tail sampling to work accurately, the Collector must receive all spans of a trace within the decision wait window. When running multiple Collectors, route spans by trace ID to the same decision node or use an appropriate distributed architecture; if spans of the same trace split across independent Collectors, decisions may lack complete data.

Do not set head sampling too low in the SDK if the goal is using tail sampling to keep error traces, because spans dropped at the SDK never reach the Collector. Start with full sampling in development environments to verify instrumentation and propagation; in production, select policies based on traffic, capacity, investigative requirements, and Collector/storage capabilities. Monitor created spans, exported spans, dropped spans, and exporter errors to separate intentional sampling from unintentional data loss.

## 9. Verifying Traces in Jaeger

After deployment, generate a repeatable business request, such as a test order. In the Jaeger UI, select the matching service by **service.name**, set an appropriate time range, and locate the trace. Inspect in order:

1. Whether a trace exists for the generated request.
2. Whether the root span is named **checkout.submit** and has a reasonable duration.
3. Whether business steps appear as child spans with accurate parent-child relationships.
4. Whether attributes such as channel, item count, and result hold normalized values.
5. Whether error spans carry **ERROR** status and matching exception events.
6. Whether auto-instrumented HTTP/RPC or database spans link properly to the business spans.
7. Whether service names of participating components are consistent and clearly convey inter-service relationships.

The service graph is useful only when involved services send telemetry with accurate service-identifying resources and propagate context across calls. A single business span cannot depict multi-service relationships if other services are uninstrumented or do not send traces.

## 10. Diagnosing Missing Traces or Spans

| Symptom | Possible Cause | How to Check |
|---|---|---|
| No new traces visible | SDK/agent not exporting, wrong endpoint, or unreachable DNS/port | Check exporter config, app startup logs, connectivity to OTLP receiver, and Collector logs |
| Only part of the trace visible | Context not propagated across executor, queue, or RPC | Check **Scope**, context wrapping, propagator inject/extract, and **traceparent** header |
| Spans exist under wrong service | Resource missing or misconfigured **service.name** | Check SDK/agent resource and **OTEL_SERVICE_NAME** variable |
| Only error traces or a tiny fraction appear | Head sampler dropping traces | Check SDK/agent sampler and parent sampling decisions |
| Collector receives data but Jaeger cannot query it | Processor drops data, exporter fails, or storage/query references wrong backend | Check trace pipeline, exporter logs, Collector health/metrics, and storage/query config |
| Trace missing spans under tail sampling | Spans of the same trace hit different Collectors or wait window is too short | Check trace-ID routing, **decision_wait**, memory capacity, and expected traffic |
| Exports delayed or lost under high load | Batch/queue full, memory limiter triggered, slow backend, or network errors | Check SDK/Collector logs and metrics, retries, queue, batch, and storage capacity |
| No data shown even though trace exists | Wrong query time range, clock skew, or expired retention | Expand time range, check clock sync, and check backend retention |

Follow the data path from application to backend. First confirm spans are created and sampled by the SDK; next confirm the exporter sends OTLP; then check receiver, pipeline processors, storage exporter, and query. Stage-by-stage verification distinguishes intentional sampling, transit drops, and stored data that is not being queried properly.

## 11. Safe Rollout Workflow

Instrumentation can be rolled out per business flow:

1. Pick one critical operation and define the root span and child steps genuinely worth measuring.
2. Check existing Java agent or SDK setup, avoiding two tracer providers or double-exporting the same operation.
3. Add spans with stable names, well-typed attributes, and events at useful milestones.
4. Ensure **Scope** is closed and spans call **end()** across all execution paths, including exceptions.
5. Verify propagation across threads, HTTP, RPC, and messaging; use span links when business relationships associate multiple sources rather than parent-child hierarchy.
6. Send OTLP to the Jaeger v2 receiver and confirm storage and query pipelines work.
7. Correlate traces in the UI with application logs using trace IDs if logging already integrates trace context.
8. Evaluate sampling, traffic, sensitive data, capacity, and retention before expanding to additional flows.

A good span answers concrete operational questions: which business step is slow, which service caused the failure, what was the outcome, and did context flow cleanly across all components? When spans are designed around those questions, Jaeger v2 becomes a business-journey analysis tool rather than merely a viewer for technical calls.

## 12. Review Checklist

- [ ] Span names are stable, describe business operations, and contain no dynamic IDs.
- [ ] Spans sit at meaningful boundaries; no duplicate instrumentation with auto-instrumented libraries.
- [ ] Attributes have proper types, normalized values, and contain no sensitive data.
- [ ] Spans end in **finally**; scopes close via try-with-resources.
- [ ] Exceptions are recorded and error status accurately reflects technical failures.
- [ ] Context propagates across threads, HTTP, RPC, and messaging.
- [ ] **service.name** is stable and the OTLP endpoint targets an active Jaeger v2 receiver.
- [ ] Collector pipeline wires the OTLP receiver to processors and the storage exporter.
- [ ] Sampling does not inadvertently drop investigative traces; tail sampling receives full spans per trace.
- [ ] Traces are verified in the Jaeger UI from the root span down to related business steps.
