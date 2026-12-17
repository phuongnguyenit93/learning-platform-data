# Span Status, Events, and Exception Information

In Jaeger v2, each span describes a unit of work in a distributed trace. Beyond the operation name and start/end timestamps, a span carries execution status, events occurring during processing, and attributes explaining failure causes. These three data types answer three different questions: how did the operation finish, what happened at a specific moment, and what exception caused the operation to fail?

Jaeger v2 ingests trace data following the OpenTelemetry model. Applications use the OpenTelemetry API/SDK to create spans, attach statuses and events, and export traces over OTLP. Jaeger receives, processes, stores, and provides a UI to query that data. Consequently, Jaeger does not infer every error automatically from application logs: the quality of status and exception information depends first on how the application is instrumented, and then on Jaeger's pipeline and storage configuration.

## 1. Reading the Components of a Span

A span typically contains the following components:

- **Resource** describes the entity emitting telemetry, typically including **service.name**, deployment environment, and instance identifier.
- **Span context** includes **trace_id**, **span_id**, and relationship info linking to a parent span. These IDs connect operations belonging to the same trace.
- **Span name and kind** describe the operation, such as **POST /orders**, **inventory.reserve**, or a database call.
- **Timing** includes start and end timestamps, from which operation duration is derived.
- **Attributes** are key/value pairs describing context for the entire operation, such as dependency name, HTTP method, or error type.
- **Events** are timestamped milestones occurring inside the span.
- **Status** indicates the outcome of the operation.
- **Links** connect the span to other span contexts when processing relationships cannot be fully described by parent-child hierarchy.

Resource and span attributes have different scopes. **service.name** usually belongs on Resource because it identifies the service generating many spans. **http.request.method** or **db.system.name** usually belongs on the span because it describes a specific operation. Status and events also attach to individual spans, not as a global state of the entire service.

| Component | Scope | Question Answered | Example |
| --- | --- | --- | --- |
| Status | Outcome of the span | Did the operation fail? | **ERROR** |
| Attribute | Context of the span | Which target or dependency is the operation handling? | **db.system.name=postgresql** |
| Event | A point in time within the span | What just happened during execution? | **retry.scheduled** |
| Exception event | A specific exception | Which unhandled exception caused the operation to fail? | **exception.type=TimeoutError** |

Jaeger v2 displays data using OpenTelemetry terminology. When reading documentation or data from Jaeger v1, remember that **span tags** correspond to **span attributes**, and **span logs** correspond to **span events**. An event remains part of the span; it is not an independent span and has no duration of its own.

## 2. Span Status

Status is the outcome of the unit of work represented by a span. OpenTelemetry defines three status codes:

| Code | Meaning | How to Use |
| --- | --- | --- |
| **UNSET** | Default status; no success or error conclusion has been attached to the span | Leave unchanged when the operation finishes without error |
| **OK** | Application or operator explicitly confirmed the operation completed successfully | Set only when intentionally confirming a successful outcome |
| **ERROR** | Operation encountered an error | Set when the operation genuinely failed per operation semantics |

A common misconception is that **UNSET** means an undetermined error. It is simply OpenTelemetry's default value. Error recording conventions recommend leaving status at **UNSET** when an operation completes without error; instrumentation generally does not need to set **OK** on every successful span. If business logic needs to explicitly indicate a verified success, **OK** can be set by application code or an operator.

When an operation fails, instrumentation should set status to **ERROR** and attach the **error.type** attribute to classify the error. A status description may be added if it provides useful, stable information without sensitive data. Avoid repeating raw error codes or **error.type** verbatim in the description.

Status **OK** takes precedence over **ERROR**, and **ERROR** takes precedence over **UNSET**. Per the OpenTelemetry API, **OK** should be treated as final: once **OK** is set, subsequent attempts to set **ERROR** may be ignored. Therefore, do not set **OK** prematurely while the operation can still fail in a later step. Without a specific requirement, leaving status at default and only setting **ERROR** upon failure follows standard instrumentation conventions.

Status is evaluated by the semantics of the operation, not solely by an isolated protocol code. For instance, HTTP 404 may be an error if the application expects a resource to exist, yet a normal result when the application is merely checking resource existence. Apply protocol semantic conventions and business context rather than marking every non-2xx response as an error.

Status also does not propagate automatically between spans. If a database call span fails, the parent span should carry **ERROR** only if the higher-level operation itself actually failed in the outcome it is responsible for. A service might catch a dependency failure, fall back to backup data, and complete the request successfully; in that case, the parent span may not be an error.

## 3. Events Within a Span

An event is a structured record tied to a point in time during a span's lifecycle. In the OpenTelemetry model, an event consists of:

1. Event name.
2. Timestamp when the event occurred.
3. A set of attributes describing the event; this set may be empty.

If instrumentation does not pass a custom timestamp, the SDK records the time the event was added to the span. Events typically appear in the order recorded. Because events have no duration, use a child span for any operation requiring its own timing measurement, such as an RPC call or database query.

Events are suited for recording notable milestones inside an operation: scheduled retries, switching to a fallback mechanism, receiving a message, or finishing an internal step. Event names should be short, stable, and describe the event type; per-execution details belong in attributes.

For example, a span calling an inventory service can record a retry attempt:

~~~python
span.add_event(
    "retry.scheduled",
    {
        "retry.attempt": 2,
        "retry.delay_ms": 250,
        "dependency.name": "inventory",
    },
)
~~~

When inspecting a trace in Jaeger, events place concrete milestones on the span's timeline. Analysts can compare retry timing against dependency wait time, exception timestamps, and span end time. This helps determine whether an error occurred before or after a key action.

Do not turn every log line or tight loop iteration into an event. Events attached to traces increase exported and stored data size. For high-volume, detailed, or independently searchable logs, use a dedicated logging system and correlate logs with traces via trace ID/span ID when appropriate. For operations with clear boundaries and duration, create child spans.

## 4. Recording Exceptions

In OpenTelemetry, an exception on a span is represented by an event named exactly **exception**. This event typically has three attributes:

| Attribute | Content | Example |
| --- | --- | --- |
| **exception.type** | Exception type; prefer fully qualified type name if language supports it | **builtins.TimeoutError** |
| **exception.message** | Exception message | **inventory request timed out** |
| **exception.stacktrace** | Stack trace in the runtime's native format | Sequence of call frames |

Not every exception raised in code needs to be recorded as an exception event. OpenTelemetry conventions recommend recording this event when an exception remains unhandled at the time the span ends and causes the span's status to become **ERROR**. If an exception is handled or a retry succeeds so the operation finishes normally, do not mark the operation as failed just because an intermediate exception occurred. You may record a business event such as **retry.scheduled** if the retry milestone aids diagnosis.

Distinguish **error.type** and **exception.type**:

- **error.type** is a span attribute used to classify the operation's error. It is also useful when aggregating error rates and latencies by error category.
- **exception.type** is an attribute on the exception event describing the type of the specific exception object.
- An operation that fails via an error code or error return without throwing an exception can still carry **ERROR** status and **error.type**, without fabricating a synthetic exception event.
- When an unhandled exception causes failure, the span usually has **error.type**, **ERROR** status, and an exception event with detailed info.

Avoid recording the same exception multiple times across nested instrumentation layers. Choose the layer with sufficient context to record it once, and let the exception propagate up the call flow. Duplicate recording can make a single failure look like multiple independent errors when reading a trace.

### Protecting Sensitive Data

**exception.message** can contain input data, account details, connection strings, or query content. Stack traces can also expose internal paths, class names, or implementation details. Before exporting telemetry:

- Avoid putting tokens, passwords, API keys, cookies, personal data, or full request payloads into messages and attributes.
- Use a normalized description if the raw message contains sensitive data.
- Limit stack trace size and attributes that can inflate trace size.
- Use pipeline processors to remove or redact sensitive attributes when needed, and verify post-processing output.
- Restrict Jaeger access and trace retention according to your system's data policies.

## 5. Application Instrumentation

Applications create statuses and events via the OpenTelemetry API/SDK. The Python example below records an unhandled timeout error on a span calling the inventory service:

~~~python
from opentelemetry.trace import Status, StatusCode

with tracer.start_as_current_span("inventory.reserve") as span:
    try:
        reserve_inventory()
    except TimeoutError as exc:
        exception_type = (
            f"{type(exc).__module__}.{type(exc).__qualname__}"
        )
        span.set_attribute("error.type", exception_type)
        span.record_exception(exc)
        span.set_status(
            Status(StatusCode.ERROR, "Inventory reservation timed out")
        )
        raise
~~~

In this example:

- **record_exception** creates an **exception** event and records exception details per OpenTelemetry conventions.
- **error.type** classifies the error on the span itself.
- **set_status** marks the operation as failed. The status description uses a controlled message rather than blindly outputting raw exception text.
- **raise** propagates the exception to the caller; the context manager ends the span as execution exits the **with** block.

If an error is returned as a code or result rather than an exception, set **error.type** and **ERROR** status according to operation semantics. Do not call **record_exception** if there is no actual exception to record.

If an exception is handled successfully, do not set **ERROR** status merely to note that an exception occurred. For example, if a first retry fails and the next succeeds, the operation span can remain **UNSET**; a **retry.scheduled** event can record the retry and delay. If each dependency call attempt needs separate timing, create a child span for each attempt.

## 6. How Data Flows Through the Jaeger v2 Pipeline

Jaeger v2 is built on the OpenTelemetry Collector framework. In default configurations, OTLP typically receives traces over:

- gRPC on port **4317**.
- HTTP on port **4318**, endpoint **/v1/traces**.

Ports can vary by configuration. Jaeger stores only trace data; ingesting metrics or logs requires corresponding telemetry systems.

High-level data flow:

~~~text
Application + OpenTelemetry SDK
        |
        | OTLP trace (span, status, attributes, events)
        v
Jaeger v2 / OTLP receiver
        |
        v
Processors (batch, memory limit, attributes, filter, sampling...)
        |
        v
Jaeger storage exporter
        |
        v
Trace storage
        |
        v
Jaeger Query API and Web UI
~~~

Statuses and events are created in the application and travel with spans over OTLP. The receiver ingests data; processors can batch, memory-limit, enrich, or drop data per configuration; the exporter writes spans to storage. The query service reads stored traces for UI display. If a processor is configured to filter spans or span events, events can vanish before reaching storage. If a processor modifies or deletes attributes, displayed exception details can also differ from initial SDK data.

The Jaeger v2 UI uses OpenTelemetry terms like attributes and events. On the trace screen, the Gantt chart shows span durations; select a span to open details and inspect status, attributes, and timestamped events. You can view the same trace as a graph, flame graph, statistics table, or JSON depending on analysis needs.

## 7. Analyzing Errors in the Jaeger UI

When investigating a trace with errors, move from the big picture down to the specific span:

1. Search for the trace by service, operation, time range, or a provided trace ID.
2. Open the trace and locate spans with **ERROR** status. Check the span's position on the timeline to see which processing branch failed.
3. Open the failing span and read **error.type**, status description, and relevant attributes such as dependency name, endpoint, or operation type.
4. Inspect the **exception** event at the time of failure. Compare its message and stack trace with preceding/following events, such as **retry.scheduled** or **fallback.started**.
5. Follow parent-child relationships to determine which service originated the failure and how it propagated up to higher-level operations. With span links, inspect linked relationships as well if the trace involves asynchronous processing.
6. Compare the failing span's duration with neighboring spans. A timeout often appears as a child span stretching nearly to the full timeout limit before the parent span ends with an error.

For example, a **POST /checkout** request calls **inventory.reserve**, which calls the inventory service. If the inventory call times out, the **inventory.reserve** span can carry **ERROR** status, **error.type** as the timeout type, and an **exception** event containing the stack trace. The **POST /checkout** span should carry **ERROR** only if checkout itself actually failed; if the application switched to backup inventory and still completed the request, the parent span's status should reflect that actual outcome.

Do not conclude root cause from a single exception line. Combine status, duration, attributes, events, span relationships, and application logs sharing the same trace context. An exception may be a symptom at an upper call layer, while a child span or dependency points to where the issue first started.

## 8. Sampling and Causes of Missing Status/Events

An unsampled trace will not appear completely in Jaeger, even if the application created statuses or exception events in memory. With head-based sampling, the sampling decision is made when the span starts; statuses and events are usually added later and therefore cannot rescue a trace already dropped upstream.

Jaeger v2 supports head-based and tail-based sampling. If operational requirements call for retaining error traces, tail sampling can be configured in the Collector pipeline with a suitable policy for error traces. Tail sampling must buffer trace data long enough to make a decision after spans reach the Collector; policies, memory buffers, and actual traffic must be sized carefully. Do not assume that merely setting **ERROR** status guarantees a trace will be stored.

When opening a trace and not seeing expected status or events, check in order:

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| Trace not found | SDK did not export trace, context propagation broke, or sampling dropped trace | Check exporter, propagation, and upstream sampling |
| Span present without **ERROR** status | Instrumentation did not set status, error was handled successfully, or error classification rules do not match | Check handling branches and operation semantic conventions |
| Error status present without **exception** event | Failure did not raise an exception, or instrumentation did not call **record_exception** | Check error return type and exception recording code |
| Event present in app but missing in Jaeger | Processor filtered span events, data was transformed, or exporter/storage failed | Check processor config and receiver/exporter metrics |
| Span present but missing some attributes | SDK did not attach attributes, processor deleted/renamed attributes, or data hit limits | Compare data before and after the pipeline |

Useful Collector metrics when tracing the span path include:

- **otelcol_receiver_accepted_spans**: number of spans accepted by the receiver.
- **otelcol_receiver_refused_spans**: number of spans refused by the receiver.
- **otelcol_exporter_sent_spans**: number of spans successfully sent by the exporter.
- **otelcol_exporter_send_failed_spans**: number of spans that failed to send in the exporter.

If accepted spans and successfully sent spans diverge significantly, identify which receiver, processor, or exporter caused the discrepancy. These metrics narrow down transport and storage issues; they do not by themselves prove a specific exception event was created properly in the application.

## 9. Hands-On Exercise

Suppose the checkout service calls the inventory service. The first call times out, the application retries, and the retry also fails, causing checkout to return an error. Use OpenTelemetry to create spans for the checkout request and inventory call; record a **retry.scheduled** event for the retry; record an exception event on the inventory span when the exception remains unhandled; set **error.type** and **ERROR** status on failed operations.

Once the trace appears in Jaeger:

1. Open the checkout request trace and identify the first failing span along the processing chain.
2. Check the statuses of the inventory span and checkout span. Explain why both failed or why only one failed based on business outcomes.
3. Read the **retry.scheduled** and **exception** events to verify the chronological order between the retry and final exception.
4. Compare **error.type**, **exception.type**, and the stack trace. State which attribute classifies the operation and which describes the exception.
5. Try handling the timeout via a successful fallback. Observe how the checkout span's status changes and decide whether to keep an intermediate exception or only record a fallback event.
6. Configure a test event-filtering processor in a test environment, then compare source data with Jaeger data to observe pipeline impact.

The expected outcome is being able to explain status, events, and exception events using concrete trace data; distinguish final failures from handled exceptions; and determine whether missing information stems from instrumentation, sampling, or the Jaeger v2 pipeline.

## 10. References

- [Jaeger v2.23 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/): collector/query roles, pipelines, and architectural options.
- [Jaeger v2.23 – Features](https://www.jaegertracing.io/docs/2.23/features/): OpenTelemetry data, trace UI, and sampling modes.
- [Jaeger v2.23 – APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/): OTLP ports and formats for sending traces.
- [OpenTelemetry – Tracing API](https://opentelemetry.io/docs/specs/otel/trace/api/): span structure, events, and status.
- [OpenTelemetry – Exceptions](https://opentelemetry.io/docs/specs/otel/trace/exceptions/): rules for recording exception events and exception attributes.
- [OpenTelemetry – Recording errors](https://opentelemetry.io/docs/specs/semconv/general/recording-errors/): rules for identifying errors and setting status/error type.
- [OpenTelemetry – Exception attributes](https://opentelemetry.io/docs/specs/semconv/registry/attributes/exception/): semantics of **exception.type**, **exception.message**, and **exception.stacktrace**.
