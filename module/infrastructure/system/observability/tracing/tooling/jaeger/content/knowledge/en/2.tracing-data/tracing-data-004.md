# Span Kind and Distinguishing Sender, Receiver, and Internal Processing

In a distributed trace, multiple spans can describe the same business request while being created in different services and components. One span records calling a service from the sending application's side; another records receiving the request at the target service; remaining spans describe processing inside each service. Looking only at span names or durations makes it easy to confuse their roles and misread relationships between components.

OpenTelemetry defines **span kind** to indicate the role of the recorded operation. Jaeger v2 ingests trace data over OTLP and preserves this information in span data so operators can analyze call flows, messaging activities, and internal processing. Understanding span kind helps identify sender and receiver sides, distinguish synchronous from asynchronous communication, and pinpoint why a trace breaks.

## 1. What Does Span Kind Describe?

A span represents an operation with a start time, end time, and context within a trace. Besides its name, a span has a trace ID, span ID, parent-child relationships or links, attributes, events, and status. **Span kind** adds the answer to the question: what role does the component creating this span play in this operation?

OpenTelemetry defines five primary kinds:

| Span Kind | Role | Common Examples |
|---|---|---|
| **INTERNAL** | Processing inside a component, not representing a remote call boundary | Permission checks, price calculation, applying business rules, in-memory data processing |
| **SERVER** | Receiving and handling a request from another component | HTTP handler, RPC server, request-receiving endpoint |
| **CLIENT** | Sending a request to a remote component and waiting for the result | HTTP/RPC call, database query, calling an external service |
| **PRODUCER** | Creating or sending a message to a messaging system | Publishing an event to Kafka, sending a message to a queue |
| **CONSUMER** | Receiving or processing a message from a messaging system | Consuming a message, handling an event from a topic or queue |

They can be grouped by general role:

- **Sender side:** CLIENT in synchronous calls; PRODUCER in message-sending flows.
- **Receiver side:** SERVER in synchronous calls; CONSUMER in message-receiving flows.
- **Internal processing:** INTERNAL.

Span kind describes the role of a **specific operation**, not a fixed label for an entire service. A service can create a SERVER span when receiving an HTTP request, a CLIENT span when calling another service, and an INTERNAL span when performing calculations. Likewise, a single process can be a PRODUCER in an event-publishing flow and a CONSUMER in an event-handling flow.

Span kind also does not indicate success or failure. A CLIENT span remains CLIENT whether the request succeeds, times out, or returns an error. Outcomes are recorded using status and appropriate attributes or events. Do not use ERROR to infer whether a span is on the sender or receiver side.

## 2. Distinguishing CLIENT and SERVER in Synchronous Calls

For an HTTP or RPC call, the two sides typically create two complementary spans:

1. The calling service creates a **CLIENT span** before sending the request and ends the span after receiving the response or encountering an error.
2. The called service creates a **SERVER span** when receiving the request and ends it when processing finishes and the response is sent.
3. Trace context is propagated across the network boundary so the span at the destination service connects to the same trace.

Example: the checkout service receives an order creation request, then calls the inventory service to reserve stock.

~~~text
Trace: POST /checkout
checkout
└── SERVER  POST /checkout
    ├── INTERNAL  validate order
    └── CLIENT  POST /inventory/reservations
        inventory
        └── SERVER  POST /inventory/reservations
            └── INTERNAL  reserve stock
~~~

The CLIENT span belongs to the checkout service because checkout initiates the call. The SERVER span belongs to inventory because inventory receives the request. When context is propagated properly, the SERVER span in inventory typically has checkout's CLIENT span as its remote parent span. From a trace perspective, this relationship traces the request's path across service boundaries.

| Question When Reading a Trace | Interpretation |
|---|---|
| Unusually long CLIENT span | The calling service spent a long time waiting for a response, or there is a network/communication issue |
| Unusually long SERVER span | The receiving service took a long time to process the request |
| CLIENT present without a corresponding SERVER | The request may not have reached the destination, was blocked in transit, or the receiver is uninstrumented |
| SERVER present but starts a new trace | Context may not have been propagated or extracted on the receiving side |

A database query operation is typically represented by a CLIENT span in the application because the application sends the query to the database. If the database itself is also instrumented and exports traces, it can create receiving-side spans depending on the technology and instrumentation capabilities in use. Do not manually create a SERVER span inside the application just because the application is "serving" a request; kind must accurately describe the operation the span represents.

### Parent-Child Relationships Cannot Be Inferred from Span Kind Alone

Span kind helps interpret roles, while trace structure is determined by trace ID, span ID, parent span ID, and span links. CLIENT and SERVER do not automatically pair up just because they have complementary kinds. If context propagation is lost, the two spans can appear in different traces even if their operation names and timestamps are close.

In HTTP, W3C Trace Context typically propagates context using the **traceparent** header and optionally **tracestate**. Sender-side instrumentation must inject context into the request; receiver-side middleware must extract context before creating the SERVER span. Proxies, gateways, and custom HTTP libraries must preserve or forward these headers properly.

## 3. Distinguishing PRODUCER and CONSUMER in Messaging

With Kafka, RabbitMQ, or another message broker, communication usually lacks a direct request and response like HTTP. The application publishing a message and the application receiving it may run at different times in different processes.

- **PRODUCER** records the operation of creating or sending a message to the broker. The span usually sits within the trace of the business flow that decided to emit the event.
- **CONSUMER** records the operation of receiving or processing a message. The span belongs to the message-consuming process.

Example of an order-creation API emitting an OrderCreated event:

~~~text
Order creation trace
orders-api
└── SERVER    POST /orders
    ├── INTERNAL  persist order
    └── PRODUCER  publish OrderCreated

Event processing trace (when context is not linked)
inventory-worker
└── CONSUMER  process OrderCreated
    └── INTERNAL  update inventory projection
~~~

To connect the asynchronous flow into the same trace, the producer injects trace context into message metadata or headers. The consumer extracts that context before creating the processing span. How headers are stored depends on the broker and client library; ensure metadata is preserved across serialization, publishing, storage, and consumption.

For a single message, the consumer span can use the context propagated from the producer as a remote parent. However, not all messaging flows fit a parent-child relationship. When a consumer processes a batch of multiple messages from different traces, a single span cannot have multiple parents. In that case, **span links** are more suitable: the consumer span can link to each message's context without forcing all messages into an artificial parent-child tree. Links are also useful for aggregation or fan-in flows.

Do not assign CLIENT/SERVER simply because producers and consumers connect to a broker over the network. Choose the kind based on the semantics of the instrumented operation: sending a message is PRODUCER; receiving or processing a message is CONSUMER. Synchronous API calls inside a consumer can still create CLIENT spans, while business processing inside a worker can create INTERNAL spans.

## 4. When Should INTERNAL Be Used?

INTERNAL fits a unit of processing that occurs within a process and does not represent sending a request to or receiving a request from another component. Examples:

- Validating input data and checking permissions.
- Calculating shipping fees or applying pricing rules.
- Transforming formats, normalizing, or encrypting data.
- Computing results, handling local cache, or building projections.
- Running an internal processing step in a workflow.

Within a SERVER span, child INTERNAL spans can show which business step consumed time. If an INTERNAL span performs an HTTP request, database query, or message publish, that communication operation should have its own span with the corresponding kind. This separation distinguishes CPU processing time from time waiting on external services or brokers.

There is no need to create spans for every function or line of code. Instrument boundaries and processing steps that are meaningful when investigating latency, errors, or business flows. Too many tiny spans make traces hard to read, increase ingest and storage overhead, and may cause sampling to discard important data.

## 5. Examples of Creating Spans and Propagating Context

HTTP, RPC, database, and messaging instrumentation libraries usually set the appropriate span kind automatically. Prefer standard instrumentation to avoid missing attributes or duplicate spans. When writing manual instrumentation, select the kind at span start time.

The Go example below illustrates a remote service call span:

~~~go
ctx, span := tracer.Start(
    ctx,
    "POST inventory reservation",
    trace.WithSpanKind(trace.SpanKindClient),
    trace.WithAttributes(
        attribute.String("server.address", "inventory"),
    ),
)
defer span.End()

// Perform the HTTP/RPC call using ctx so context is propagated onward.
~~~

On the receiving side, middleware or server instrumentation creates a SERVER span from the extracted context:

~~~go
ctx, span := tracer.Start(
    ctx,
    "POST /inventory/reservations",
    trace.WithSpanKind(trace.SpanKindServer),
)
defer span.End()
~~~

For message brokers, the producer injects context into a carrier attached to the message:

~~~go
carrier := propagation.MapCarrier{}
otel.GetTextMapPropagator().Inject(ctx, carrier)

// Attach carrier to message headers/metadata and publish.
~~~

The consumer extracts context from headers/metadata before starting its span:

~~~go
ctx := otel.GetTextMapPropagator().Extract(
    context.Background(),
    propagation.MapCarrier(messageHeaders),
)
ctx, span := tracer.Start(
    ctx,
    "process OrderCreated",
    trace.WithSpanKind(trace.SpanKindConsumer),
)
defer span.End()
~~~

These are API illustrations; exact carrier names and header attachment mechanisms must be adapted to your broker client library. For batch processing, consider creating a consumer span with links to the message contexts rather than arbitrarily picking one message as the parent.

## 6. Reading Span Kind in Jaeger v2

Jaeger v2 receives traces through an OpenTelemetry Collector-based pipeline. At a high level, data flows from the application through an OTLP receiver, through configured processors, and to an exporter or storage component. Span kind is part of the span data in OTLP; the receiver does not need to infer kind from operation names.

When investigating in Jaeger:

1. Select a trace by trace ID or search by service, operation, and time range.
2. Open each span and inspect service, operation, timing, parent, and span kind.
3. Compare CLIENT and SERVER across the two services in a synchronous call.
4. Compare PRODUCER and CONSUMER in a message flow; check context or links to confirm the relationship.
5. Inspect INTERNAL spans to find time-consuming processing steps.
6. Check status, exception events, and attributes to determine the root cause of errors.

Span kind should be read alongside resource attributes and span attributes. **service.name** identifies the service generating the span. Attributes such as **server.address**, **server.port**, **rpc.system**, **rpc.service**, **http.route**, and relevant messaging attributes help identify the call target or operation type. The exact attribute set depends on the semantic conventions version and instrumentation in use.

To analyze inter-service relationships, use stable service names and consistent call destination info. CLIENT/SERVER spans with valid context make it possible to follow request relationships; the pipeline can supplement service graph metrics if the observability architecture and configuration support it. Dependency visualization depends on the pipeline, metrics storage, and enabled UI features; span kind alone does not guarantee Jaeger draws every service edge automatically.

### Span Kind and Sampling

Sampling determines which traces or spans are retained. Span kind does not cause a span to be sampled on its own. With SDK head sampling, the decision is usually made early when the trace starts and propagated via context. With collector tail sampling, the decision can be based on complete trace data received, such as error status, latency, or attributes; span kind can be used as a condition if the deployed processor and policies support it.

If one side of a trace is missing, check sampling policies at both the application and collector. Inconsistent sampling across services can leave a trace with only CLIENT or SERVER spans. Tail sampling also needs spans of the same trace to reach the same collector instance or a stateful processing mechanism capable of assembling the trace; if spans are scattered or arrive outside the wait window, the trace may be incomplete.

### Notes for Kubernetes Deployments

In Kubernetes, multiple replicas can emit spans for the same service. Set a stable **service.name** based on the logical service name rather than using the pod name as the service name. You can add service namespace, deployment environment, and service instance ID to distinguish environments or replicas. OTLP endpoint, protocol, TLS, and authentication must be configured consistently between workloads and Jaeger v2.

Ensure workloads use compatible propagators, typically W3C Trace Context, and that middleware does not strip headers. If a request traverses an ingress, service mesh, or gateway, verify context propagation at each boundary. System clocks across nodes must also be synchronized; clock skew can make span order or duration look unusual even when span kind is set accurately.

## 7. Diagnosing Missing Traces or Incorrect Roles

| Symptom | Priority Checks |
|---|---|
| Span present in caller service, missing in receiving service | Request target, network errors, middleware instrumentation, receiver's OTLP export, and sampling |
| Both services have spans, but in separate traces | `traceparent` header, propagator, context inject/extract, and proxies/gateways |
| PRODUCER present without CONSUMER | Whether message was published/consumed, whether headers were preserved and forwarded, whether consumer exports OTLP |
| Batch consumer linked to only one message | Review parent and span link model; a span can have only one parent |
| All spans are INTERNAL | Check instrumentation library, manual instrumentation, and where spans are started |
| CLIENT span created twice for one request | Check for simultaneous auto-instrumentation and manual instrumentation |
| Spans exist, but trace has missing segments | Check sampler, filter/drop processors, memory limits, export errors, and storage |
| Kind is correct, but duration or cross-service order looks unusual | Check timestamps, clock synchronization, retries, and how start/end times are measured |

When Jaeger does not display data, trace the pipeline stage by stage: is the application creating spans; is the exporter sending OTLP to the right endpoint; is the receiver accepting data; are processors dropping or discarding spans; are exporters/storage reporting errors; and has data been stored for querying. Checking logs and metrics of each component isolates where data disappears.

If CLIENT is present without SERVER, do not immediately conclude the target service did not process the request. The request may not have arrived, the server may lack instrumentation, server export may have failed, or the sampler may have dropped the span. If SERVER appears in a new trace, prioritize checking context propagation. If both spans exist but durations do not align, check retries, timeouts, and system clocks.

## 8. Quick Check Workflow

When inspecting a multi-service trace, answer in order:

- Does the span represent an internal operation, outgoing request, incoming request, message send, or message processing?
- Does the kind match the perspective of the component creating the span?
- For synchronous calls, are CLIENT and SERVER in the same trace with the right parent relationship?
- For asynchronous messages, is context injected/extracted; if handling multiple messages, are links more appropriate than a parent?
- Are `service.name` and call target attributes sufficient to identify the involved services?
- Are sampling, processors, or storage dropping part of the trace?

When span kinds are classified accurately, operators can read traces along exact communication boundaries: CLIENT/PRODUCER represent the initiating sender side, SERVER/CONSUMER represent the receiving side, and INTERNAL represents work happening inside a component. Combining this information with context propagation, span relationships, and the Jaeger v2 OTLP pipeline pinpoints where latency, errors, or lost trace data originate.
