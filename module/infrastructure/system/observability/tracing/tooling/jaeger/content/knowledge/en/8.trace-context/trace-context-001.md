# Why Jaeger Can Only Stitch a Distributed Flow When Context Is Propagated Correctly

Jaeger displays a trace across multiple processes when spans are created with the same **trace ID** and accurate parent–child relationships or span links. When a service receives a request and calls another service, context information must be propagated across process boundaries so that the destination service continues the current trace. If each service creates a new trace on its own, Jaeger will display disconnected traces even though they belong to the same business request.

The information used to propagate context is called **trace context**. It typically travels in HTTP headers or message metadata. The OpenTelemetry SDK and instrumentation are responsible for injecting context into outgoing calls and extracting context from incoming calls. Jaeger v2 ingests spans that have already been created, stores them, and displays the relationships sent by instrumentation; Jaeger cannot infer the relationship between two services solely from service names, URLs, or close timestamps.

## 1. What Problem Does Trace Context Solve?

A distributed request typically traverses multiple components:

```text
Client
  |
  v
api-gateway
  |
  v
orders-service
  |              \
  v               v
inventory-service payment-service
```

Each component creates a span to describe the unit of work it performs. Without context propagation, the gateway might create trace A, orders-service trace B, inventory-service trace C, and payment-service trace D. Operators would have to open multiple separate traces to reconstruct a single request.

When trace context is propagated correctly, all components continue using the same trace ID. The calling service's span holds the current span ID; the receiving service uses that span context as its remote parent when creating the server span. Jaeger can group all spans by trace ID and build the relationship tree to display the entire journey.

Trace context helps answer the following questions:

- Which services did the initial request pass through?
- Which service called which service, and in what order?
- Which span is the parent of a downstream call?
- Which component did an error or latency originate from?
- Is an asynchronous task related to the request that initiated it?

## 2. Components of Trace Context

Trace context typically includes the following information:

| Component | Role |
|---|---|
| Trace ID | Identifies the entire trace; spans belonging to the same trace share this value |
| Span ID | Identifies a specific span |
| Parent span ID | Identifies the parent span of the current span when a parent–child relationship exists |
| Trace flags | Carries control flags; in W3C Trace Context, includes the sampled bit |
| Trace state | Carries vendor-specific extension information in the W3C format |
| Baggage | Application key/value pairs to propagate across services; this is supplementary data and does not replace trace ID/span ID |

Trace ID and span ID are used to correlate tracing data. Baggage serves a different purpose: propagating a small amount of business or routing context needed across services. You should not put sensitive information, tokens, emails, user IDs, or high-cardinality data into baggage without a clear reason and proper control mechanisms.

## 3. W3C Trace Context: traceparent and tracestate

W3C Trace Context is a widely used format for propagating context over HTTP. The `traceparent` header has the structure:

```text
<version>-<trace-id>-<parent-id>-<trace-flags>
```

Example:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=value
```

In this example:

- `00` is the version of the header format.
- `4bf92f3577b34da6a3ce929d0e0e4736` is a 128-bit trace ID, represented as 32 hex characters.
- `00f067aa0ba902b7` is a 64-bit parent span ID, represented as 16 hex characters.
- `01` is trace flags; the lowest bit is used as the sampled flag.
- `tracestate` is an optional header carrying vendor information according to W3C rules.

When service A sends a request to service B, A's instrumentation creates a client span and injects that span's context into the headers. B extracts the context and creates a server span with the same trace ID and a parent span ID pointing to A's client span. Each subsequent service can create new child spans using the same mechanism.

`tracestate` is not a place to arbitrarily store business data. Its content must conform to the W3C format and size limits of the standard. Most applications do not need to modify this header manually; the SDK propagator manages it.

### Trace flags and the sampled flag

In the example above, `01` indicates that the sampled flag is enabled. This is a signal in the trace context, not a guarantee that the trace has definitely been stored in Jaeger. The SDK may make sampling decisions per its configuration; the Collector may apply further filtering or sampling; and exporters or storage can also encounter failures. Therefore, the sampled flag must be viewed alongside logs and metrics of the entire data pipeline.

If a downstream service uses a parent-based sampler, the sampling decision from the parent context can affect span recording in that service. When services use inconsistent sampling policies, some spans may be missing even when the trace ID is propagated properly.

## 4. Injecting and Extracting Context over HTTP

The two fundamental propagation operations are:

- **Inject:** writes the current trace context into the carrier of an outgoing call, typically HTTP headers.
- **Extract:** reads the context from the carrier of an incoming call and sets it as the parent context for a new span.

With supported HTTP instrumentation, the OpenTelemetry Java agent or SDK usually performs both operations automatically. For example:

```text
Service A                                  Service B
---------                                  ---------
Current server span
      |
Create HTTP client span
      |
Inject traceparent ----------------------> Extract traceparent
      |                                           |
Send HTTP request                                 Create HTTP server span
                                                  |
                                                  Use extracted context
```

Example header transmitted on a request:

```http
GET /orders/42 HTTP/1.1
Host: orders.internal
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

You should not generate a new trace ID for every HTTP request if that request is a continuation of an existing trace. Nor should you copy `traceparent` verbatim from an incoming request to an outgoing request: instrumentation needs to create a new client span and inject that client span's span ID as the parent ID downstream.

### When do you need to inject/extract manually?

If you use a framework or HTTP client that is not automatically instrumented, the application needs to integrate the OpenTelemetry propagator into the corresponding middleware or adapter. The general idea is to use `TextMapPropagator` with the transport's carrier and getter/setter:

```text
Outgoing request:
  context = current OpenTelemetry context
  propagator.inject(context, requestHeaders, headerSetter)

Incoming request:
  extractedContext = propagator.extract(parentContext, requestHeaders, headerGetter)
  create server span using extractedContext
```

This is pseudo-code describing the processing flow. The exact API depends on the language, framework, and OpenTelemetry version. In Java, `TextMapPropagator` provides inject/extract methods; the getter/setter transfers data between the context and the headers of the HTTP library in use.

## 5. B3 Propagation in Legacy Zipkin Systems

Some systems used Zipkin or Brave before migrating to OpenTelemetry. They may propagate context using B3. B3 supports both single-header and multi-header formats.

Example of B3 multi-header:

```http
X-B3-TraceId: 4bf92f3577b34da6a3ce929d0e0e4736
X-B3-SpanId: 00f067aa0ba902b7
X-B3-Sampled: 1
```

The single-header format typically uses the `b3` header, containing the trace ID, span ID, and sampling information according to B3 syntax. Components must agree on the B3 format being used and configure the corresponding propagator.

When connecting legacy and new services, you can configure the OpenTelemetry SDK to support both W3C and B3 at transition points. However, you must define the precedence order when a request carries multiple formats simultaneously. If a gateway injects W3C while a downstream service only reads B3, or vice versa, the trace may split. Do not enable multiple formats without verifying actual extraction behavior.

| Scenario | Configuration to check |
|---|---|
| Java service calls a legacy service using Zipkin/Brave | B3 propagator on the client and destination service |
| Gateway receives B3 while new services use W3C | Gateway needs to extract B3 and inject the format supported downstream |
| A request contains both `traceparent` and B3 headers | Propagator precedence order and behavior when multiple contexts are present |
| Some services generate new trace IDs | Check extract, inject, and header-stripping middleware |

Zipkin payload and B3 propagation are two separate things. Jaeger v2's Zipkin receiver ingests spans via the data ingestion protocol; B3 is a format for propagating trace context between processes. Enabling the Zipkin receiver does not automatically configure the B3 propagator for applications.

## 6. Propagating Context Across Message Queues and Asynchronous Tasks

Not every distributed flow uses HTTP. With Kafka, RabbitMQ, or other message brokers, the producer needs to inject context into message metadata/headers. The consumer extracts context from the message before creating the processing span.

```text
HTTP request
    |
    v
orders-service
    |
    | Producer span + inject context into message headers
    v
Message broker
    |
    | Consumer extract context
    v
inventory-worker
    |
    v
Process message
```

For example, message metadata may contain:

```text
traceparent = 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate  = vendor=value
```

The consumer uses the extracted context as the parent for the consumer span if a parent–child relationship fits the processing model. When a message sits in a queue for a long time, the time between producer and consumer can be very long; the trace view will reflect the actual duration of each span, and does not imply the consumer was continuously processing while the message was waiting.

### When to use span links instead of a parent

A consumer may process a batch of multiple messages, each with its own trace context. A single span cannot have multiple parent spans. When a single unit of work aggregates multiple messages, you can create an independent consumer/process span and use **span links** to link to each message's context. Links represent causal or associative relationships without forcing all messages into a single parent–child tree.

Span links are also useful for fan-in, batch jobs, scheduled tasks, or work initiated by multiple sources. Choose parent or link based on the business model and instrumentation semantics, not merely on how you want it displayed in the UI.

## 7. Context Propagation Across Threads and Executors

In a Java process, trace context is typically stored in the current context of the execution thread. When synchronous code calls a subroutine, the current context can be used to create child spans. However, when work moves to another thread, executor, callback, or coroutine, context is not automatically preserved across all execution mechanisms.

Example problem:

```text
HTTP server span (thread A)
        |
        +-- submit task to executor
                  |
                  v
            worker thread B
            context is not forwarded
                  |
                  +-- creates new span in a separate trace
```

Instrumentation for executors or async libraries may propagate context automatically. If using a custom mechanism, you must capture context before submitting and restore context in the worker upon execution. In Java, you can use OpenTelemetry's context propagation API or corresponding instrumentation; avoid managing `ThreadLocal` manually without restoring the context after the task finishes.

When testing, issue a request that triggers an async task and compare the trace ID of the server span with the span in the worker. If they differ, check the instrumentation of the executor, callback, or messaging framework before changing Jaeger configuration.

## 8. Baggage: Controlled Propagation of Supplementary Data

Baggage is a set of key/value pairs that can be propagated across multiple services alongside trace context. For example, an application might propagate `tenant.tier=gold` so downstream services can adjust processing or add context for observability.

Baggage does not automatically become a span attribute in every SDK or Collector. If you need to use baggage as an attribute, you must explicitly configure instrumentation or a processor to convert it. You also need to control allowed keys, size, item count, and where the data is used.

Do not put the following into baggage:

- Access tokens, session cookies, passwords, or secrets.
- Email addresses, phone numbers, personally identifiable information, or payment data.
- Large payloads or values that change continuously with every request.
- Information unnecessary for downstream services.

Baggage can be forwarded across multiple network boundaries and may appear in telemetry if recorded as attributes. Only accept allowlisted keys from trusted sources; do not let external clients freely send baggage and write it directly into traces or logs.

## 9. How Does Sampling Relate to Trace Context?

Trace context carries trace flags, including the W3C sampled flag. When an SDK uses a parent-based sampler, the decision from the parent span can affect span recording in child services. This helps components within the same trace behave more consistently, though it does not guarantee that every span will be stored.

Three aspects need to be distinguished:

1. **Propagation:** Are the trace ID and parent context propagated to the next service?
2. **Recording/sampling:** Does the SDK record the span into exported data?
3. **Delivery/storage:** Are recorded spans sent via OTLP, processed, and stored in the Jaeger backend?

Identical trace IDs prove that spans share a trace identifier, but they do not prove that all spans were sampled or stored successfully. If a service uses a different sampler, or if Collector filtering/tail sampling drops spans, the trace may have missing segments.

With tail sampling in the Collector, spans belonging to the same trace need to reach the same instance or stateful processing group. If a load balancer distributes spans randomly across multiple independent Collectors, each instance may only see part of a trace and make an incomplete sampling decision. You need trace-ID-based routing or an architecture suited to the tail sampling processor.

## 10. Jaeger v2's Role in Displaying Traces

Jaeger v2 ingests spans over OTLP or an enabled compatible receiver, passes spans through the pipeline, and writes them to storage. Jaeger Query reads stored data to search and construct the trace view. Jaeger uses the trace ID, span ID, and parent span ID sent in the spans to group and display relationships.

Jaeger does not automatically join two traces just because:

- Two requests have the same URL or service name.
- Two spans have close timestamps.
- Two services appear in the same dependency graph.
- A span contains an attribute that looks like a trace ID rather than the actual trace identifier field.

If trace context is not propagated, you must fix the instrumentation/propagator at the boundary where context is lost. Changing storage or UI settings cannot accurately reconstruct a parent span ID that the application never sent.

In the Jaeger UI, open a trace and inspect:

- Whether the spans share the same trace ID.
- Whether the parent span exists and whether `parentSpanId` matches its span ID.
- Whether there are unusually many root spans in a single trace.
- Whether the service and operation match each component accurately.
- Whether the client span in the calling service and the server span in the receiving service have a logical relationship.
- Whether any spans are missing due to sampling, filtering, or export failures.

## 11. Diagnosing Split Traces or Missing Spans

| Symptom | Common cause | How to verify |
|---|---|---|
| Each service appears as a separate trace | Context is not injected or extracted; incompatible propagators | Compare trace IDs and headers at each boundary |
| Same trace ID but multiple root spans | Missing parent ID, parent span was not sent, or span was created as root | Inspect `parentSpanId`, sampling, and span data in the calling service |
| Client span exists but downstream server span is missing | Target service is not instrumented, request was blocked, or server instrumentation lacks support | Check target service logs, agent, and receiving endpoint |
| Context is lost after gateway/proxy | Proxy does not forward headers or middleware overwrites them | Check header forwarding configuration and capture requests at the boundary |
| Context is lost during async execution | Executor, callback, or consumer does not propagate context | Compare trace ID before and after switching threads or messages |
| B3 and W3C produce two different traces | Both sides use different propagators or extract the wrong format | Check propagator config, actual headers, and precedence order |
| Some spans do not appear despite a matching trace ID | Sampling, filtering, exporter, or storage drops/loses spans | Check sampled flag, sampler, processors, and receiver/exporter metrics |
| Trace has data but baggage is missing | Baggage propagator is not enabled or middleware strips headers | Check baggage configuration separately from trace context |

### Boundary-by-boundary investigation workflow

1. Pick a specific request and record the trace ID at the first service.
2. Inspect headers or message metadata before leaving that service.
3. Verify that the carrier arrives intact at the next service.
4. Confirm that the receiving service extracts the same trace ID and creates a server/consumer span with the appropriate parent.
5. Repeat at each boundary until the point where the trace ID changes or the parent is lost.
6. If the trace ID remains intact but spans are missing, inspect sampling, processor filters, exporters, and storage.
7. Open the trace in Jaeger to cross-check span ID, parent ID, service name, and timing.

Inspecting boundary by boundary helps pinpoint where context is lost. Do not start by increasing sampling if the trace ID already changed at the gateway; sampling cannot fix broken propagation.

## 12. Security When Accepting External Trace Context

Trace headers and baggage can come from external clients. You should not implicitly trust all external context, because a client can forge its own trace ID, sampled flag, or baggage. Depending on the trust boundary, the gateway may need to strip or replace untrusted context, restrict allowed baggage, and start a new trace for external requests. If you need to preserve linkage across boundaries, use an explicit policy to accept context only from authenticated upstreams.

Do not record tokens or personal data into baggage or span attributes. Limit header capture, enforce access controls on the Jaeger UI/API, and protect OTLP/Zipkin endpoints within the internal network. Trace context helps observe execution flow; it is not an authentication or authorization mechanism.

## 13. Hands-On Exercise: Testing Propagation Across Two Services

Perform this in a local or staging environment with two instrumented applications and Jaeger v2 receiving OTLP:

1. Start `orders-service` and `inventory-service`, setting distinct `OTEL_SERVICE_NAME` values for each application.
2. Configure both services to use the same propagation format, such as W3C Trace Context.
3. Send a request to `orders-service` so that it calls `inventory-service` over HTTP.
4. Open the Jaeger UI, search for traces by `orders-service`, and open the waterfall view.
5. Confirm that the client span of `orders-service` and the server span of `inventory-service` share the same trace ID.
6. Check that the server span's parent span ID matches the client span that injected the context.
7. Temporarily disable propagation middleware in a test environment and resend the request to observe two separate traces.
8. Restore propagation, verify that the trace is stitched back together, and note the headers used.
9. If services use B3, repeat the test with the B3 propagator on both sides.

The test passes when the trace ID is preserved across the call, client/server spans have the proper relationship, and Jaeger displays a unified journey. When propagation is intentionally disabled, you should observe the exact point where the trace splits; after re-enabling it, the same request must be correlated accurately.

## References

- [W3C Trace Context](https://www.w3.org/TR/trace-context/)
- [W3C Baggage](https://www.w3.org/TR/baggage/)
- [OpenTelemetry - Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [OpenTelemetry - Propagators](https://opentelemetry.io/docs/specs/otel/context/api-propagators/)
- [Jaeger - Getting Started](https://www.jaegertracing.io/docs/latest/getting-started/)
