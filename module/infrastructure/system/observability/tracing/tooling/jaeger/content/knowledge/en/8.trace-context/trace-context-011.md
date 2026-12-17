# Diagnosing Traces Split into Multiple Parts or Missing Relationships

In the **OBSERVABILITY_TRACING_TOOLING_JAEGER** module, this lesson walks through finding why a distributed request appears as multiple separate traces, lacks parent spans, or loses relationships between services in Jaeger v2. Jaeger v2 ingests traces via OpenTelemetry/OTLP, processes them through Collector pipelines, stores them, and provides querying capabilities. For Jaeger to display a unified end-to-end journey accurately, participating components must propagate the same trace context across every execution and network boundary.

A trace can consist of many spans, yet it preserves relationships only when each subsequent span receives the previous span's context. If a service fails to inject context into a request, a receiving service fails to extract context, an asynchronous task drops context, or a component unintentionally starts a new root span, Jaeger may display separate traces. This lesson covers reading W3C Trace Context, instrumenting propagation in Java, handling messaging and fan-out/fan-in, distinguishing propagation bugs from sampling or Collector data loss, and verifying with live traces.

## 1. Recognizing Signs of a Broken Trace

The Trace ID identifies a trace. Spans belonging to the same trace carry the same Trace ID; each span has its own Span ID. Child spans record their relationship to a parent span via Parent Span ID. Thus, a complete trace can be thought of as a graph of spans linked by shared Trace ID and parent–child relationships or span links.

Example of a payment journey across three services:

~~~text
Trace ID: T-123
checkout-api
└── payment.authorize (Span A)
    └── HTTP POST /authorize (Span B)
        └── payment-service
            └── payment.validate (Span C)
                └── payment-provider.request (Span D)
~~~

If **payment-service** does not receive context from **checkout-api**, it may start a new trace:

~~~text
Trace ID: T-123
checkout-api
└── payment.authorize
    └── HTTP POST /authorize

Trace ID: T-987
payment-service
└── payment.validate
    └── payment-provider.request
~~~

Both traces may occur within the same business transaction, yet Jaeger lacks enough information to stitch them into a single tree automatically. Searching by service or time range might let an operator spot both traces, but that does not restore lost causality.

Common symptoms include:

- A request traverses multiple services, yet Jaeger displays multiple different Trace IDs.
- The first span in a service has no parent in the trace the operator is inspecting.
- One trace ends at an HTTP send or message publish span while the receiving trace starts independently.
- Spans appear under the right service but with wrong parent–child hierarchy, or child spans attach to an unrelated root.
- The trace is missing only specific async branches, retries, or message consumers.
- Logs in two services both contain trace IDs, yet the two values differ for the exact same call.

Before concluding propagation is broken, check the service filter, query time range, sampling, and export path. A span excluded by sampling or dropped in the pipeline can make a trace look broken even when context propagated accurately.

## 2. W3C Trace Context: The Data Creating Relationships

OpenTelemetry commonly uses W3C Trace Context to propagate tracing context over HTTP. The two main headers are:

- **traceparent**: carries version, Trace ID, Parent ID, and trace flags.
- **tracestate**: carries supplementary state information per conventions of participating tracing systems.

A version **00** **traceparent** has the structure:

~~~text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
|  |                                |                |
|  |                                |                +-- trace flags
|  |                                +------------------- parent span ID
|  +---------------------------------------------------- trace ID
+------------------------------------------------------- version
~~~

Field meanings:

| Field | Length in version 00 | Meaning |
|---|---:|---|
| Version | 2 hex characters | Format version |
| Trace ID | 32 hex characters | Trace identifier; must not be all zeros |
| Parent ID | 16 hex characters | Span ID of the span sending context; must not be all zeros |
| Trace flags | 2 hex characters | Trace flags; lowest bit indicates sampled |

In the example above, trace flag **01** shows the sampled flag is set. This is a sampling signal in trace context, not proof that the backend persisted the span successfully. Data can still be lost during export, Collector processing, or storage writes.

**tracestate** is an optional field for vendor-specific info. Typical applications should let OpenTelemetry propagators handle this header rather than parsing, concatenating, or overwriting it manually. W3C Trace Context formatting and limits must be respected to avoid emitting invalid headers.

Trace context is not all the request's information. **Baggage** is a separate mechanism for propagating key-value pairs across components; it does not replace Trace ID, Span ID, or parent–child relationships. Baggage can leak data if it carries personal info, tokens, or internal data. Propagate only allowlisted keys with bounded size, and never place secrets in baggage.

## 3. Boundaries Where Context Is Frequently Lost

Map out the boundaries along the request path. At every handoff from one component to another, identify who creates context, who injects, who extracts, and which mechanism performs the work.

| Boundary | Required mechanism | Symptom if missing |
|---|---|---|
| HTTP client → HTTP server | Inject into headers and extract on receiving side | Two services show different Trace IDs |
| Service → message broker | Inject into message headers or metadata | Producer and consumer create independent traces |
| Consumer → downstream service | Extract message context then inject into outgoing request | Trace breaks at consumer or on downstream call |
| Thread → executor | Capture and wrap Context for tasks | Spans in worker threads become roots |
| Callback/CompletionStage → next callback | Preserve or restore context in callbacks | An async branch loses its parent |
| Retry or dead-letter queue | Preserve original context or add intentional links | Retry traces cannot be correlated with prior attempts |
| Gateway → service mesh/proxy | Proxy and application preserve trace context headers | Headers are stripped, replaced, or regenerated |

Some frameworks and libraries automatically instrument HTTP, messaging, databases, or executors. When the agent already handles propagation, avoid adding a duplicate manual inject/extract layer or duplicate spans. Determine precisely which component owns propagation before modifying code.

Proxies, API gateways, and service meshes can also sit in the header path. Check header allowlist/denylist policies, header normalization steps, proxy tracing settings, and whether the proxy mints new spans. Not every arbitrary header passes through every hop.

## 4. Propagating Context over HTTP in Java

OpenTelemetry provides **TextMapPropagator** to inject and extract context into carriers. A carrier can be a header map, request builder, or networking library metadata structure. Use the propagator configured on the **OpenTelemetry** instance to comply with current W3C settings.

Sender-side example using a map as an illustrative carrier:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapSetter;

import java.util.HashMap;
import java.util.Map;

public final class PaymentHttpClient {
    private static final TextMapSetter<Map<String, String>> SETTER =
        (carrier, key, value) -> carrier.put(key, value);

    private final OpenTelemetry openTelemetry;
    private final PaymentTransport transport;

    public PaymentHttpClient(
        OpenTelemetry openTelemetry,
        PaymentTransport transport
    ) {
        this.openTelemetry = openTelemetry;
        this.transport = transport;
    }

    public PaymentResponse authorize(PaymentRequest request) {
        Span span = openTelemetry.getTracer("checkout")
            .spanBuilder("POST /payments/authorize")
            .setSpanKind(SpanKind.CLIENT)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            Map<String, String> headers = new HashMap<>();

            openTelemetry.getPropagators()
                .getTextMapPropagator()
                .inject(Context.current(), headers, SETTER);

            return transport.post(
                "/payments/authorize",
                headers,
                request
            );
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }
}
~~~

In this example, the client span is made the current context before injection. Therefore, **traceparent** contains the current trace's Trace ID and the client span's Span ID. The receiving service can create a server span whose parent is that client span.

The **Map** carrier is solely for API illustration. In production applications, write these values into the headers of your actual HTTP client. If the Java agent or HTTP library already automatically creates client spans and injects headers, rely on automatic instrumentation instead of this manual snippet to avoid duplicate spans.

On the receiving side, extract context before creating the processing span:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapGetter;

import java.util.Map;

public final class PaymentEndpoint {
    private static final TextMapGetter<Map<String, String>> GETTER =
        new TextMapGetter<>() {
            @Override
            public Iterable<String> keys(Map<String, String> carrier) {
                return carrier.keySet();
            }

            @Override
            public String get(
                Map<String, String> carrier,
                String key
            ) {
                return carrier == null ? null : carrier.get(key);
            }
        };

    private final OpenTelemetry openTelemetry;

    public PaymentEndpoint(OpenTelemetry openTelemetry) {
        this.openTelemetry = openTelemetry;
    }

    public PaymentResponse handle(
        Map<String, String> headers,
        PaymentRequest request
    ) {
        Context extracted = openTelemetry.getPropagators()
            .getTextMapPropagator()
            .extract(Context.current(), headers, GETTER);

        Span span = openTelemetry.getTracer("payment")
            .spanBuilder("POST /payments/authorize")
            .setParent(extracted)
            .setSpanKind(SpanKind.SERVER)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            return processPayment(request);
        } finally {
            span.end();
        }
    }

    private PaymentResponse processPayment(PaymentRequest request) {
        // Perform payment processing.
        throw new UnsupportedOperationException("Implement payment flow");
    }
}
~~~

This is an API-level manual instrumentation example. In Servlet, Spring, Netty, or HTTP frameworks supported by the Java agent, the server span is normally created and context extracted automatically. Do not create a second server span for the same request when the agent already handles it. When adding business spans, create child spans inside the active server context.

### Common inject/extract mistakes

- Injecting **Context.root()** or a fresh context instead of **Context.current()**, causing the trace to restart.
- Creating a client span yet injecting context before making the client span current, causing Parent ID to point to an earlier span.
- Extracting after creating the server span, turning the server span into a root or assigning the wrong parent.
- Using incorrect header names or a carrier getter that fails to read actual headers.
- Proxy stripping **traceparent** or **tracestate** when forwarding requests.
- Manually assembling an invalid **traceparent**, all-zero IDs, or wrong length.
- Unintentionally using two different SDKs or two different propagator sets on the same request path.

## 5. Preserving Context Across Executors and Asynchronous Flows

In Java, current context is normally bound to the active execution scope. When moving work to another thread, do not assume context follows automatically. If a worker task creates a span without propagated context, the span may become a new root.

You can capture context before submission and wrap the **Runnable**:

~~~java
import io.opentelemetry.context.Context;

public void submitInventoryCheck(Executor executor) {
    Context captured = Context.current();

    executor.execute(captured.wrap(() -> {
        checkInventory();
    }));
}
~~~

When **checkInventory()** creates spans, context is restored while the task runs. The wrapper restores the prior context once the task completes, even if the task throws an exception.

Another option is wrapping the executor once upon initialization if all tasks submitted through it should preserve context. Implementation details depend on the API and framework version in use. Avoid wrapping the same executor multiple times across service layers, as that obscures execution flow and adds unnecessary overhead.

With **CompletableFuture**, pay attention to where callbacks execute. Callbacks running on the common pool or another executor may lack the context you expect. Capture context at registration time and wrap callbacks with it, or use your framework's official propagation integration. Do not inspect only the first callback; **thenApply**, **thenCompose**, **handle**, or error callbacks can all be boundaries needing verification.

In reactive frameworks like Reactor, thread switching and context management follow their own model. Prefer framework-supported instrumentation and context propagation mechanisms. Never replace Reactor Context by relying purely on `ThreadLocal`, as a reactive chain can switch threads multiple times within a single request.

Another pitfall is thread pool thread reuse. If a scope is left unclosed, the previous request's context can leak to the next request. Always use **try-with-resources** for **Scope**, never leave a scope open beyond the task's lifetime, and do not mutate context via manual thread-local operations.

## 6. Propagation Across Messaging, Retries, and Dead-Letter Queues

Message brokers introduce an asynchronous boundary. Producers must inject context into message metadata or headers; consumers must extract context from the exact message before processing. You cannot rely on the polling thread's context because consumer threads typically handle messages from many distinct traces.

Basic flow:

~~~mermaid
sequenceDiagram
    participant A as Order Service
    participant Q as Message Broker
    participant B as Payment Consumer
    participant J as Jaeger v2
    A->>A: Create producer span
    A->>Q: Publish message + traceparent
    Q-->>B: Deliver message + headers
    B->>B: Extract context, create consumer span
    B->>J: Export spans via OTLP
    A->>J: Export spans via OTLP
~~~

Producer example injecting context into a metadata map:

~~~java
TextMapSetter<Map<String, String>> setter =
    (carrier, key, value) -> carrier.put(key, value);

Map<String, String> headers = new HashMap<>();

openTelemetry.getPropagators()
    .getTextMapPropagator()
    .inject(Context.current(), headers, setter);

broker.publish(topic, headers, payload);
~~~

Consumer extracting context from message metadata:

~~~java
TextMapGetter<Map<String, String>> getter =
    new TextMapGetter<>() {
        @Override
        public Iterable<String> keys(Map<String, String> carrier) {
            return carrier.keySet();
        }

        @Override
        public String get(Map<String, String> carrier, String key) {
            return carrier == null ? null : carrier.get(key);
        }
    };

Context messageContext = openTelemetry.getPropagators()
    .getTextMapPropagator()
    .extract(Context.current(), message.headers(), getter);

Span consumerSpan = openTelemetry.getTracer("payment-consumer")
    .spanBuilder("payments.process")
    .setParent(messageContext)
    .setSpanKind(SpanKind.CONSUMER)
    .startSpan();

try (Scope scope = consumerSpan.makeCurrent()) {
    process(message.payload());
} finally {
    consumerSpan.end();
}
~~~

Broker API names, header storage, and carrier types in examples vary by client. Kafka, RabbitMQ, JMS, or other messaging libraries may already have built-in instrumentation. When using the Java agent, check its version and enabled instrumentation list before adding manual propagation.

### Batches, fan-out, and fan-in

Not every relationship between spans is parent–child. A consumer may receive a batch of multiple messages, each carrying context from a different trace. Picking one message as parent of the batch span creates false relationships for the other messages. That case suits **span links**: the batch processing span can link to multiple source contexts.

Similarly, an aggregating operation may await multiple parallel tasks. If those tasks have different parents or an aggregating span represents independent work, use span links to model the relationships rather than inventing an artificial parent–child tree.

Retries also require an explicit convention. If a retry is part of the same ongoing operation and the original context remains valid, you can continue the trace with a new span. If the message is persisted and reprocessed much later, or a dead-letter queue is handled by an independent workflow, consider starting a new trace and linking to the original context with a span link. Preserve necessary metadata across retries/DLQs while preventing stale headers from being overwritten inadvertently.

## 7. Distinguishing Propagation Bugs, Sampling, and Data Loss

A trace with missing spans has at least three distinct root-cause categories:

1. **Broken propagation:** spans in downstream services lack the right context, generating a new Trace ID or wrong parent.
2. **Intentional sampling:** the SDK or Collector drops traces/spans according to sampling policy.
3. **Export or pipeline data loss:** spans were created and possibly sampled, yet the exporter, receiver, processor, storage, or query fails to deliver them to the expected view.

Signs that help distinguish them:

| Observed symptom | Priority investigation area |
|---|---|
| Trace ID differs between logs of two services for the same request | Inject/extract, proxy headers, root context |
| Trace ID matches yet some spans are missing | Sampling, exporter, Collector processors, storage |
| Server span has matching Trace ID yet Parent ID does not match client span | Wrong extraction, client span not current during inject, header replaced |
| Traces vanish under high load | Exporter queue, batching, memory limiter, network, storage capacity |
| Traces drop only in consumers or background tasks | Message headers, executors, callbacks, reactive context |
| Only error traces or slow traces are missing | Head sampling dropped early, or tail sampling did not receive complete spans |

Head sampling in the SDK decides early, before the full journey finishes. If the SDK does not record the trace, the Collector cannot recover dropped spans. Tail sampling in the Collector can select traces based on overall properties such as errors or latency, provided the Collector receives all relevant spans within its decision window.

When running tail sampling across multiple Collectors, route spans with the same Trace ID to the same sampling instance or use a distributed architecture that guarantees it. If spans of one trace scatter across independent Collectors, each Collector sees only part of the trace and sampling decisions can misfire. Verify trace-ID-based load balancing, decision wait times, memory limits, and tail sampling processor metrics.

In Jaeger v2, the OTLP receiver and Collector processors do not automatically repair an erroneous Trace ID or Parent ID sent by applications. Pipelines can filter, transform, or drop data per configuration, yet cannot infer lost parent–child relationships. Inspect both application instrumentation and the pipeline.

## 8. Diagnostic Workflow in Jaeger v2

Select a reproducible test request and record its timestamp, non-sensitive business identifiers, Trace ID at each service, and expected steps. Follow this order:

1. **Identify Trace ID at the entry point.** Grab the Trace ID from the initial server span or trace-correlated logs.
2. **Compare at every hop.** Cross-check Trace IDs in logs or telemetry of the calling and receiving services. A Trace ID changing immediately after a hop usually indicates lost or overwritten propagation.
3. **Verify Parent Span ID.** If Trace IDs match, compare the receiving span's Parent ID against the Span ID of the span that injected context. Mismatched parents can result from injecting too early, extracting from the wrong carrier, or creating spans outside the expected scope.
4. **Inspect headers in transit.** Observe headers at client, proxy, and server in a safe test environment. Confirm **traceparent** is not stripped, overwritten, or turned into an invalid value.
5. **Inspect asynchronous paths.** Verify messages carry trace context metadata and consumers extract from the right message. For executors, verify context is captured at submission and restored when the task runs.
6. **Check sampling.** Inspect SDK/agent samplers, sampled flags in context, and Collector tail sampling settings. Do not assume sampling solely because one trace did not appear in the UI.
7. **Check the export path.** Review application logs, exporter metrics, OTLP receiver, processor drop counters, storage exporter, and backend health.
8. **Open the trace in the Jaeger UI.** Filter by the exact service and time range, open the trace by the recorded Trace ID, and inspect the span tree, durations, kinds, parents, and span links.

If Trace IDs differ, focus on propagation first. If Trace IDs match yet gaps exist, check sampling and export before changing span-creation code. If Jaeger shows zero traces even though application logs state spans were created, inspect the OTLP endpoint, receiver, pipeline, and storage.

## 9. Automatic vs. Manual Instrumentation: Avoiding False Relationships

The OpenTelemetry Java agent can instrument many HTTP client/server libraries, databases, messaging systems, and frameworks. For those components, the agent normally creates spans and propagates context automatically. Manual instrumentation is suited for adding business semantics where the agent does not know an operation's business meaning.

When a trace shows two server spans for the same request or two client spans for a single call, check whether the application manually creates spans duplicating the agent. Also check whether both the agent and an application-initialized SDK are exporting identical telemetry over two separate paths.

Useful principles:

- Let the agent handle technical boundaries it supports.
- Create manual spans for uninstrumented business steps.
- Use events for milestones inside a span if an independent duration is unnecessary.
- Use span links for multi-source relationships or time-detached work.
- Inject/extract manually only when libraries lack support or when a controlled custom carrier is required.

Never patch Trace ID or Parent Span ID by assigning fabricated values. Relationships must derive from extracted context or intentional links. Concatenating IDs in application code violates the data model and can yield inconsistent traces.

## 10. Security and Trust Boundaries

Trace context typically crosses many services and can originate from external clients. **traceparent** is correlation metadata, not proof of sender authentication. Never use Trace ID to grant permissions, identify users, or drive security decisions.

At trust boundaries, decide whether to accept trace context from external sources. You may allow propagating trace context for request correlation, while capping header sizes, handling malformed values, and controlling baggage. Do not trust client-supplied baggage if the application uses it for internal decisions. Avoid logging entire headers or baggage.

If a gateway proactively starts a new trace at a public boundary, preserve linkage to the external context per your chosen tracing policy—such as using a link if correlation is needed without directly inheriting parentage. Exact implementation depends on system security requirements and observability design; what matters is consistent, well-documented behavior.

## 11. Trace Relationship Verification Checklist

- [ ] Trace ID is preserved across HTTP hops that belong in the same trace.
- [ ] **traceparent** is injected after the sending span has become the active context.
- [ ] Receiving services extract context before creating server or consumer spans.
- [ ] Propagators and carrier getters/setters read and write the right headers or message metadata.
- [ ] Proxies, gateways, and service meshes preserve permitted headers.
- [ ] Executors, callbacks, and reactive streams preserve context using framework mechanisms.
- [ ] Message consumers extract context from the exact message, not the polling thread's context.
- [ ] Batch/fan-in workloads use span links when multiple origin parents exist.
- [ ] Retries and dead-letter queues have clear policies for preserving context or linking origin traces.
- [ ] No two instrumentation layers emit duplicate spans for the same boundary.
- [ ] Sampling is verified on SDK/agent and Collector; tail sampling receives complete spans per Trace ID.
- [ ] OTLP pipeline and storage do not drop spans unexpectedly.
- [ ] Traces are verified in the Jaeger UI by Trace ID, Parent Span ID, and related spans.

An end-to-end trace is the result of creating, propagating, and restoring context accurately at every boundary. By checking Trace ID, Parent Span ID, carriers, sampling, and export paths in order, operators can pinpoint exactly where a trace splits or spans go missing and fix the responsible component.
