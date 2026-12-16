# Tracing Failures Across Asynchronous Boundaries

## Lesson Objectives

In **Dataflow Programming**, an event may traverse many operators, threads, executors, queues, processes, and external services. When an error surfaces at the sink, the stack trace at that moment rarely shows the full story of where the event originated, which branch ran, which retry attempt is executing, or which context was lost across thread hops.

Debugging asynchronous pipelines requires following a single logical operation across execution boundaries. Distributed tracing models an operation with traces and spans; context propagation passes trace identity across callbacks, executors, and message headers; structured logging provides event details; and metrics show trends and blast radius.

After this lesson, you will be able to:

- Distinguish traces, spans, parent-child relationships, and correlation IDs.
- Follow an event across multiple operators and services.
- Preserve trace context across `CompletableFuture`, executors, and Reactive Streams.
- Propagate context through message brokers using W3C Trace Context.
- Handle fan-out/fan-in, retries, batches, and asynchronous callbacks when building traces.
- Combine traces, structured logs, and metrics to pinpoint failure boundaries.
- Spot broken traces, missing spans, wrong contexts, or nonsensical timestamps.
- Use OpenTelemetry to instrument pipelines.
- Debug timeouts, duplicates, backpressure, and failures appearing only after reconnects.
- Avoid high cardinality or leaking sensitive data into telemetry.

## 1. Why Stack Traces Are Insufficient for Async Dataflows

In sequential processing, a call stack usually shows the call chain leading to a failure. In an asynchronous graph, callbacks may run after the task-creating method has already returned; work may resume on another thread or another process.

~~~mermaid
flowchart LR
    A["HTTP request"] --> B["Validate"]
    B --> C["CompletableFuture"]
    C --> D["Executor worker"]
    D --> E["Message broker"]
    E --> F["Consumer"]
    F --> G["External API"]
    G --> H["Database sink"]
~~~

When the database sink fails, the stack trace may contain only the final worker or callback. It does not necessarily show:

- Which initial request triggered the graph?
- Which partition or offset produced the event?
- Did parallel branches run and finish earlier?
- Is the consumer processing the initial attempt or a retry?
- Was context propagated across executors and brokers?
- Did the sink fail before or after the remote system committed?
- Was the queue already slow upstream, or did only the sink slow down?

### Four Complementary Signal Sources

| Signal | Question Answered | Example |
|---|---|---|
| Distributed trace | Which steps did an operation pass through? | Source → transform → broker → sink |
| Structured log | What happened at a specific step? | Timeout, event ID, retry attempt |
| Metrics | How widespread is the issue? | Error rate, p95 latency, queue age |
| Profiles/thread dumps | Where are resources being spent? | CPU hotspots, blocked threads, lock contention |

Never conclude the whole system is healthy from a single trace. Traces show one specific execution; metrics reveal workload-wide trends; logs and profiles supply the granular detail needed to explain them.

## 2. Traces, Spans, and Context

### Trace

A trace represents one logical operation spanning one or more components. A Trace ID identifies the entire journey.

### Span

A span represents an operation or unit of work with start and end times. A span typically includes:

- Trace ID and Span ID.
- Parent Span ID or link relationships.
- Operation name.
- Start time and end time.
- Structured attributes.
- Events at significant milestones.
- Status and exception information.

~~~mermaid
flowchart TD
    T["Trace: order-42"]
    T --> A["Span: receive order"]
    A --> B["Span: validate"]
    A --> C["Span: fetch inventory"]
    A --> D["Span: fetch price"]
    B --> E["Span: persist order"]
    C --> E
    D --> E
~~~

In fan-out, multiple child spans can run concurrently under one parent span. The parent span should remain open long enough to cover the overall operation; if work outlives the parent, design span lifecycles and relationships accordingly.

### Trace Context

Trace context is the metadata propagated so downstream components know which trace the current operation belongs to. Context typically contains trace ID, span ID, trace flags, and baggage state if used.

Context can be propagated:

- In-process via the instrumentation's context API.
- Across threads/executors via context capture and restore.
- Across message headers when publishing/consuming.
- Across HTTP headers when calling other services.

### Correlation ID vs. Trace ID

A Correlation ID is a business or application-generated identifier grouping related logs/events. A Trace ID is the distributed trace identifier defined by the tracing protocol.

The two may be linked, but should not be assumed identical:

- One correlation ID can appear across multiple traces due to retries or separate executions.
- One trace can span multiple events or service operations.
- Traces may be sampled, so not every correlation ID has a stored trace.

Keep event ID, business operation ID, and trace ID as distinct fields with clear semantics.

## 3. Parent-Child, Span Links, and Fan-Out/Fan-In

Child spans describe work directly spawned by a parent span. For instance, an HTTP server span spawns a validation span, which then spawns a database client span.

### Fan-Out

~~~mermaid
flowchart TD
    P["Parent: evaluate order"] --> I["Child: inventory"]
    P --> R["Child: pricing"]
    P --> C["Child: customer"]
    I --> J["Fan-in"]
    R --> J
    C --> J
~~~

Each branch should get its own span so independent latencies and errors stay visible. Creating one coarse span hides which branch was slow. When branches finish, create a join/combine span recording expected, succeeded, and failed branch counts along with aggregation policy.

### Span Links

Not every data relationship is a simple parent-child tree. Span links are useful when an operation is triggered by multiple contexts, when processing a batch spanning many source traces, or when work is decoupled from the originating request's lifecycle.

Examples:

- A batch consumer processing 100 messages from different traces.
- A scheduled job aggregating data across many independent events.
- A workflow resuming hours later or upon a user returning.

Do not arbitrarily pick one parent for every message. Choose parent or link based on operation semantics and tracing backend limits.

### Batches and Multiple Source Traces

When a batch merges multiple events, a batch span can represent the flush operation. Each message retains its original event ID and trace context. Link the batch span to source contexts if instrumentation supports it. Do not assign the first message's trace context to the entire batch as if it were every event's parent.

## 4. Context Propagation Across Threads and Executors

A common bug occurs when trace context exists on the task-creating thread but disappears when callbacks run on a different worker.

### ThreadLocal Does Not Propagate Automatically Across Executors

Many logging/tracing frameworks store the active context in thread-local storage. When work hops to another thread, the worker's thread-local may be empty or hold stale context from a prior task.

~~~mermaid
sequenceDiagram
    participant R as Request thread
    participant Q as Executor queue
    participant W as Worker thread
    R->>R: Set trace context
    R->>Q: submit(task)
    R->>R: return
    Q->>W: execute(task)
    Note over W: ThreadLocal may lack the request context
    W->>W: Log without trace ID
~~~

As a result, initial request logs contain the trace ID while callback or sink logs lack it or carry a different task's trace ID.

### Capturing and Restoring Context

Principle:

1. Capture context when creating the asynchronous task.
2. When the worker starts, make that context current.
3. Execute the callback.
4. Close the scope in `finally`/try-with-resources to restore prior context.

Example using the OpenTelemetry Java API:

~~~java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import java.util.concurrent.CompletableFuture;

Context captured = Context.current();

CompletableFuture<Result> future = CompletableFuture.supplyAsync(() -> {
    try (Scope scope = captured.makeCurrent()) {
        return performWork();
    }
}, executor);
~~~

The task captures context before submission and makes it current on the worker. The scope is closed even if `performWork` throws an exception.

### Avoid Holding Scopes Open for Long Durations

Never open a `Scope` on one thread and keep it alive while waiting for another future or callback on a different thread. A `Scope` belongs to the current thread's execution context and must close on the right thread within its proper lifecycle.

### CompletableFuture Chains

A chain with multiple callbacks may span different executors:

~~~java
CompletableFuture<Result> result =
    startAsync()
        .thenApplyAsync(this::transform, executor)
        .thenComposeAsync(this::callRemote, ioExecutor);
~~~

Instrumentation must propagate context through each stage. If a library or agent does not instrument executors/`CompletableFuture` automatically, capture context explicitly at each boundary. Inspect actual traces to confirm rather than assuming every callback inherits parent context automatically.

Trace context serves observability. Event ID, tenant ID, order ID, or source offset must still travel as explicit business data. Do not stuff all business fields into baggage or trace attributes.

## 5. Context Propagation Across Message Brokers

Once a message leaves a process, `ThreadLocal` cannot travel with it. Producers must inject trace context into headers; consumers extract context from headers before starting a processing span.

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant B as Broker
    participant C as Consumer
    P->>P: Create producer span
    P->>B: Publish payload + trace headers
    B->>C: Deliver payload + headers
    C->>C: Extract trace context
    C->>C: Create consumer/process span
~~~

### W3C Trace Context

W3C Trace Context defines standard headers:

- `traceparent`: carries trace ID, parent span ID, and trace flags.
- `tracestate`: carries vendor-specific tracing state.

With message brokers, these values are typically placed in message headers per the instrumentation or messaging convention. Actual header keys depend on the adapter; do not invent custom formats if OpenTelemetry compatibility is desired.

### Inject and Extract with the OpenTelemetry API

The code below uses a `Map` as an illustrative carrier. Broker adapters translate these key/value pairs into real message headers.

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapGetter;
import io.opentelemetry.context.propagation.TextMapSetter;

import java.util.HashMap;
import java.util.Map;

final class TraceHeaders {
    private static final TextMapSetter<Map<String, String>> SETTER =
        (carrier, key, value) -> carrier.put(key, value);

    private static final TextMapGetter<Map<String, String>> GETTER =
        new TextMapGetter<>() {
            @Override
            public Iterable<String> keys(Map<String, String> carrier) {
                return carrier.keySet();
            }

            @Override
            public String get(Map<String, String> carrier, String key) {
                return carrier.get(key);
            }
        };

    static Map<String, String> inject(OpenTelemetry telemetry) {
        Map<String, String> headers = new HashMap<>();
        telemetry.getPropagators()
            .getTextMapPropagator()
            .inject(Context.current(), headers, SETTER);
        return headers;
    }

    static Context extract(
            OpenTelemetry telemetry,
            Map<String, String> headers) {
        return telemetry.getPropagators()
            .getTextMapPropagator()
            .extract(Context.root(), headers, GETTER);
    }
}
~~~

Producers call `inject` while inside a producer span; consumers call `extract` on incoming headers and make the extracted context current before creating a processing span. In production, configure the propagator to include W3C Trace Context if using `traceparent`/`tracestate`.

### Producer and Consumer Spans

A producer span wraps the publish operation. A consumer span wraps message receipt/dispatch or processing per instrumentation conventions.

Some messaging instrumentations use span links rather than direct parent-child links, especially for batches or multi-context messages. Follow the semantic conventions and documentation of your instrumentation.

### Do Not Log All Headers

Trace headers are not secrets, yet logging all message headers can leak tokens, PII, or internal metadata. Log only allowlisted fields and mask sensitive values.

### Retries and Redeliveries

When retrying the same message:

- Keep the event ID stable.
- Record the attempt number separately.
- Decide whether a retry is a child operation of the previous attempt, a new span with a link, or an independent consumer processing span.
- Do not start an unlinked new trace arbitrarily and sever ties to the original operation.
- Avoid keeping a parent span open across long retry delays spanning minutes or hours.

## 6. Instrumentation with OpenTelemetry

OpenTelemetry provides APIs, SDKs, and instrumentation libraries to generate traces, metrics, and logs using open standards.

### Components

| Component | Role |
|---|---|
| API | Interface for applications or libraries to emit telemetry |
| SDK | Configures samplers, processors, exporters, and resources |
| Instrumentation library/agent | Automatically or semi-automatically creates spans for frameworks/clients |
| Collector | Receives, processes, and forwards telemetry |
| Backend | Stores, searches, and visualizes traces/metrics/logs |

### Manual Instrumentation

A business operation can create explicit spans:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

Result processOrder(Tracer tracer, Order order) {
    Span span = tracer.spanBuilder("order.process")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("order.type", order.type());
        return validateAndProcess(order);
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR);
        throw error;
    } finally {
        span.end();
    }
}
~~~

Span names should describe stable operations; do not embed dynamic IDs like order IDs in the span name. Place IDs in attributes if policy allows.

### Automatic Instrumentation

A Java agent can instrument common frameworks, HTTP clients/servers, database drivers, and executors. However, coverage varies by library version and configuration. Custom callbacks or proprietary clients often require manual instrumentation.

### Collector Pipeline

~~~mermaid
flowchart LR
    A["Application SDK / Agent"] --> C["OpenTelemetry Collector"]
    C --> P["Processors: batch / filter / enrich"]
    P --> E["Exporter"]
    E --> B["Observability backend"]
~~~

The Collector can batch, filter, redact, or route telemetry. Monitor the Collector's own queues and export failures; if the telemetry pipeline backs up, traces may be dropped even while the application functions normally.

## 7. Naming Spans and Choosing Attributes

Span names should be stable and operation-oriented:

- `order.validate`
- `inventory.lookup`
- `payment.authorize`
- `message.publish`
- `order.persist`

Avoid names containing dynamic IDs like `order-48291` or URLs with path IDs. Dynamic names create too many span types and prevent query aggregation.

Useful attributes include messaging destination, operation type, server address, database system, error type, retry attempt, pipeline stage, and partition. Semantic convention names evolve across versions; follow the conventions matching your installed instrumentation.

### Cardinality

Attributes with nearly unique values per record—such as event ID, order ID, or raw URL—create huge cardinality in metrics or backend indexes.

- Traces may retain select IDs for lookup if policy permits.
- Metrics should use bounded-value dimensions such as stage, outcome, or dependency.
- Never put user IDs, emails, tokens, or payloads in metric labels.

### PII and Secrets

Never record access tokens, passwords, session cookies, payment details, or sensitive payloads in spans/logs. Apply attribute allowlists and redaction in instrumentation or the Collector. Check exception messages as well, since they may embed URLs or raw inputs.

## 8. Combining Traces, Logs, and Metrics

### Structured Logging

Logs need a consistent schema:

~~~json
{
  "timestamp": "2026-12-06T10:15:30.125Z",
  "severity": "ERROR",
  "message": "payment authorization timed out",
  "service.name": "order-worker",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "event.id": "evt-42",
  "retry.attempt": 2,
  "dependency": "payment-api",
  "error.type": "TimeoutException"
}
~~~

This schema is illustrative; IDs are dummy data. Serialize log records as JSON or another structured format so search backends parse fields reliably.

When trace context is current at log time, logging instrumentation can inject `trace_id` and `span_id`. If a logging framework lacks built-in integration, copy them via MDC or a structured logger, ensuring context is cleared/restored when threads are reused.

Do not bury `trace_id` inside unstructured message text. Emit it as a dedicated field so backends can filter and correlate.

### Dataflow Metrics

| Metric | Meaning |
|---|---|
| `pipeline_records_in_total` | Records entering stage |
| `pipeline_records_out_total` | Records leaving stage |
| `pipeline_processing_duration` | Time spent processing record/batch |
| `pipeline_queue_depth` | Waiting item count |
| `pipeline_oldest_record_age` | Age of oldest queued record |
| `pipeline_backpressure_duration` | Time producer was throttled |
| `pipeline_retry_total` | Total retries |
| `pipeline_duplicate_total` | Detected duplicates |
| `pipeline_dlq_total` | Records routed to DLQ |
| `pipeline_inflight` | Operations currently in progress |

Choose counters, gauges, or histograms matching semantics. Latency histograms show distributions; averages alone hide p95/p99.

### RED and USE

- RED for services/requests: Rate, Errors, Duration.
- USE for resources: Utilization, Saturation, Errors.

Combine both views: RED reveals which service is slow or failing; USE locates saturated resources like CPU, thread pools, connection pools, or disk.

## 9. Debugging a Broken Trace Across CompletableFuture

Symptom: HTTP handler logs contain `trace_id`, while logs inside `thenApplyAsync` lack `trace_id`.

### Investigation Workflow

1. Open the trace and locate the initial server span.
2. Check client or internal spans created before task submission.
3. Verify whether a callback span is created.
4. Log thread names before and inside the callback.
5. Inspect executor instrumentation and context propagation.
6. Capture context at task creation if instrumentation does not propagate automatically.
7. Verify callback logs carry the matching `trace_id` and `span_id`.

Example:

~~~java
Context captured = Context.current();

CompletableFuture<Result> future = CompletableFuture.supplyAsync(() -> {
    try (Scope scope = captured.makeCurrent()) {
        return callDependency();
    }
}, executor);
~~~

If creating a span inside the callback, create it while the captured context is current and end it in `finally`. Do not just copy `trace_id` into a log variable while ignoring span relationships.

Common pitfalls:

- Capturing context after the parent scope already closed.
- Using the common pool without proper instrumentation/context wrappers.
- Running callback continuations on arbitrary threads.
- Failing to close `Scope`, leaking context to subsequent tasks on the worker.
- Ending the parent span before child operations finish.

## 10. Debugging Traces Across Reactive Streams

Reactive Streams use asynchronous demand and callbacks. A `Subscriber` may receive `onNext` on the `Publisher`'s executor; context must travel with signals or instrumented operations.

Key observations:

- Under which trace context was the subscription created?
- When and on which thread was `request(n)` called?
- Which executor runs `onNext`?
- Where are `onError`/`onComplete` emitted?
- Do operator boundaries switch schedulers?
- Does cancellation emit a span/event or log distinguishing it from completion?

### Backpressure and Latency

A long trace does not necessarily mean slow CPU processing. A consumer may be waiting on demand, queues, or downstream capacity. Separate queue wait, callback execution time, external dependency wait, and backpressure wait. Do not lump everything into one processing duration if you need to diagnose bottlenecks.

### Terminal Signals

Record `onError` and `onComplete` as distinct outcomes. Cancellation is a control signal, not a terminal success. Logging only "stream stopped" makes it hard to separate normal completion, errors, and user cancellation.

## 11. Debugging Message Brokers and Consumer Retries

Symptom: the producer trace has complete spans, yet the consumer starts an unrelated new trace.

### Header Checks

- Does the producer inject `traceparent`/`tracestate`?
- Does the broker preserve headers across routing and dead-lettering?
- Does the consumer extract from the proper carrier?
- Are headers renamed or stripped?
- Do retry topics/queues preserve trace context and event IDs?

Each delivery can create a dedicated processing span. Record message ID, destination, and attempt per conventions. On redelivery, traces should reveal this is a new attempt of the same event.

Retries may happen after long delays. Do not keep a parent span open across the delay. Create a fresh span per attempt linked back to the initial context via span links or event correlation, following system semantics.

When dead-lettering a message, record event/message ID, source destination/partition/offset, final retry attempt, error type, failure stage, original trace context, and handoff time. Avoid putting sensitive payloads in DLQ metadata or trace attributes unless necessary.

## 12. Debugging Fan-Out/Fan-In and Batches

If one request spawns three branches—inventory, pricing, and customer—the trace should contain three child spans. Compare durations to identify the slowest branch.

A combine span starts once enough results arrive or a partial-result policy triggers. Attributes can record expected, completed, and failed branch counts plus the result policy. Never use branch instance IDs as metric labels.

Suppose one branch fails while two succeed. The trace should keep the error on the failing span; the parent span reflects the overall outcome per business policy. If partial results are accepted, do not mark the whole trace as pure success without metadata noting the failed branch.

A batch can combine events from many traces. Use a batch span linked to source traces where supported. Keep per-record event IDs/offsets in structured logs or controlled batch metadata; do not attach hundreds of unbounded attributes onto a single span.

## 13. Debugging Timeouts, Duplicates, and Ambiguous Side Effects

A trace can show a client timeout without proving whether the remote side committed.

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant R as Remote API
    C->>R: authorize(idempotencyKey)
    R->>R: Commit authorization
    R--xC: Response lost
    C->>C: Timeout
    C->>R: Retry same key
    R-->>C: Return stored result
~~~

To debug:

- Keep the idempotency key stable across retries.
- Log the attempt and remote operation ID if returned.
- Distinguish request attempt from created side effect.
- Query remote state when outcomes are ambiguous.
- Reconcile source ACKs against durable sink outcomes.

Metrics should track duplicates; traces/logs need event IDs to look up specific events. Never use event IDs as metric labels due to high cardinality.

If a trace stops at a client timeout, the server span may not have exported, been sampled out, or reside in another system. Inspect remote logs/metrics, idempotency stores, and business records.

## 14. Sampling and Retaining Error Traces

Tracing every request can consume significant CPU, network, and storage. Sampling decides which traces are kept.

### Head Sampling

Sampling decision happens at the start of the trace. This saves resources upfront but can drop traces that later fail or exhibit high latency if the initial decision was "no."

### Tail Sampling

Decision happens after the Collector/backend sees the relevant spans. It can retain error or high-latency traces, though it requires Collector buffering and sufficient capacity.

### Debugging Implications

- Finding no trace does not prove a request never ran.
- Traces may have been sampled out or failed to export.
- Keep sufficient metrics/logs to detect errors even when traces are absent.
- For incident debugging, consider tail sampling on errors/latency within storage budgets.

Traces may contain identifiers or sensitive metadata. Enforce retention, access control, redaction, and auditing on the observability backend.

## 15. Workflow for Investigating a Dataflow Failure

~~~mermaid
flowchart TD
    A["Alert / symptom"] --> B["Find affected time and service"]
    B --> C["Check RED metrics"]
    C --> D["Find trace or correlation ID"]
    D --> E["Locate first failing / slow span"]
    E --> F["Compare logs and attributes"]
    F --> G["Check queue, thread and dependency metrics"]
    G --> H["Reproduce with event ID / fault injection"]
    H --> I["Fix and verify recovery invariant"]
~~~

### Step 1: Identify Scope

- Affected service, pipeline, operator, and partition.
- Start time, frequency, and blast radius.
- Does it affect all records or only a specific key/schema?

### Step 2: Check Metrics First

Inspect error rates, latency, queue depth, oldest age, retries, DLQs, and saturation. Metrics narrow down the anomalous stage or dependency.

### Step 3: Locate Representative Traces

Pick a failing trace and a nearby successful trace from the same window. Compare span durations, parent-child/links, attributes, and event timelines.

### Step 4: Correlate Logs

Query by trace ID, span ID, event ID, partition/offset, and operation ID. Check whether context dropped at thread, executor, or broker boundaries.

### Step 5: Pinpoint the Failure Boundary

Find the last point with evidence of success and the first point with evidence of error/timeout. For external side effects, check durable state or operation status before manually retrying.

### Step 6: Reproduce and Verify

Use test events with fixed IDs, controlled delays/faults, and isolated environments. After fixing, verify zero event loss, zero duplicate side effects, and continuous trace context propagation across boundaries.

## 16. Java 17: Context Propagation Across Executors with OpenTelemetry

This example demonstrates capturing context before task submission and starting a child span on the worker. Requires OpenTelemetry API/SDK dependencies and configured tracers.

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

record Order(String id, String type) {}
record Result(String orderId, boolean accepted) {}

final class AsyncOrderProcessor {
    private final Tracer tracer;
    private final Executor executor;

    AsyncOrderProcessor(Tracer tracer, Executor executor) {
        this.tracer = tracer;
        this.executor = executor;
    }

    CompletableFuture<Result> process(Order order) {
        Context captured = Context.current();

        return CompletableFuture.supplyAsync(() -> {
            try (Scope parentScope = captured.makeCurrent()) {
                Span span = tracer.spanBuilder("order.validate")
                    .setSpanKind(SpanKind.INTERNAL)
                    .startSpan();

                try (Scope spanScope = span.makeCurrent()) {
                    span.setAttribute("order.type", order.type());
                    return new Result(order.id(), validate(order));
                } catch (RuntimeException error) {
                    span.recordException(error);
                    span.setStatus(StatusCode.ERROR);
                    throw error;
                } finally {
                    span.end();
                }
            }
        }, executor);
    }

    private boolean validate(Order order) {
        return order.id() != null && !order.id().isBlank();
    }
}
~~~

### Observations

- `captured` is taken on the thread calling `process` before submitting the task.
- The worker makes `captured` current before starting the child span.
- The child span ends in `finally`.
- Scopes close in reverse order: span scope first, parent scope second.
- If the executor rejects the task, log/metric the rejection at the submission boundary.

In production, the OpenTelemetry Java agent or executor instrumentation can propagate context automatically. When automatic instrumentation is active, avoid creating duplicate spans for the same operation.

## 17. Testing Observability and Context Propagation

### Testing Context Across Executors

- Create a parent span.
- Capture context and submit a task to a different worker.
- Start a child span inside the worker.
- Export using an in-memory/test exporter.
- Verify `trace_id` matches the parent and `parent_span_id` is right.
- Verify scopes are restored after callbacks complete.

### Testing Across Message Brokers

- Producer injects trace context into headers.
- Consumer extracts headers and starts a processing span.
- Verify trace linkage matches conventions.
- Test missing, malformed, or stripped headers.
- Verify retries/DLQs preserve event identity and correlation metadata.

### Testing Log Correlation

- Emit logs on both request threads and worker threads.
- Verify `trace_id`/`span_id` appear as separate fields.
- Run interleaved tasks on the same worker pool to detect context leakage.
- Verify MDC/context is cleared after task completion.

### Testing Sampling and Export

- Generate success, error, and high-latency traces.
- Verify samplers retain traces per policy.
- Simulate Collector/backend unavailability.
- Verify the application does not block indefinitely when exporters are slow.
- Monitor dropped spans and exporter queues.

## 18. Common Mistakes When Debugging Async Systems

| Mistake | Symptom | Fix |
|---|---|---|
| Not propagating context across executors | Worker logs lack trace ID | Capture/restore context or use instrumentation |
| Failing to close scopes | Subsequent tasks inherit wrong context | Try-with-resources/`finally` |
| Ending parent span too early | Orphaned child spans or fragmented traces | Align span lifecycle with async operation |
| Equating correlation ID with trace ID | Retries/batches cannot link properly | Keep business IDs and trace IDs separate |
| Not injecting context into broker headers | Consumer trace starts isolated | Inject/extract W3C context |
| Batch keeping only first record's context | Loses links to remaining records | Batch span and span links |
| Embedding dynamic IDs in span names | High backend cardinality | Use stable operation names |
| Using event IDs as metric labels | Metrics backend overloaded | Keep IDs in logs/traces; low-cardinality labels |
| Watching only traces, ignoring metrics | Misses sampled-out errors | Combine RED/USE, logs, and traces |
| Recording payloads or tokens in spans | Data leakage | Allowlists and redaction |
| Retries spawning unlinked traces | Lost operation history | Parents/links and correlation metadata |
| Confusing timeout with remote failure | Retries cause duplicate side effects | Idempotency and reconciliation |
| Congested Exporter/Collector | Traces missing or delayed | Monitor the telemetry pipeline |

## 19. Applied Exercises

### Exercise 1 — Drawing a Trace Tree

An order spawns three branches—inventory, pricing, and customer—then fans in. Draw the trace/span tree, marking which spans are parents and which are children.

### Exercise 2 — Lost Context Across CompletableFuture

The HTTP handler logs a trace ID, yet `thenApplyAsync` callbacks do not. List possible causes and how to verify them using worker thread names and a test exporter.

### Exercise 3 — Context Across Brokers

A producer sends a message through a broker, and the consumer starts a fresh trace. Identify the `traceparent` inject/extract steps and headers to inspect.

### Exercise 4 — Retry After Timeout

An external API committed, but the response was lost. Design traces for two attempts and explain how to link them without keeping a parent span open too long.

### Exercise 5 — Multi-Trace Batch

A batch holds 50 messages from 50 distinct traces. Design the batch span, span links, and log fields so event identities are not lost.

### Exercise 6 — Backpressure

A trace shows an operator waiting long while CPU is low. Propose metrics to distinguish queue wait, demand wait, connection pool wait, and remote latency.

### Exercise 7 — Sampling

Error traces are missing from the backend while error counters climb. Analyze head sampling, tail sampling, collector drops, and exporter failures.

### Exercise 8 — Incident Drill

Design an investigation runbook for duplicate payments after a reconnect: locate traces, reconcile event IDs, attempts, idempotency keys, remote operation IDs, and source ACKs.

### Checklist for Debugging Across Async Boundaries

- Are trace IDs and business event IDs clearly separated?
- Do parent-child edges or span links reflect true work relationships?
- Is context captured/restored across executors and callbacks?
- Are scopes closed to prevent context leakage?
- Is trace context injected/extracted across broker and HTTP boundaries?
- Can retries, batches, fan-out, and fan-in be traced?
- Are span names stable and attributes bounded in cardinality?
- Do logs include separate `trace_id`, `span_id`, `event_id`, `attempt`, and operation IDs?
- Do metrics include RED/USE, queue age, backpressure, and retry/DLQ counts?
- Are sampling and export failures observable?
- Are PII, secrets, and sensitive payloads redacted?
- Are ambiguous external side effects reconciled against durable state?
- Do tests verify context propagation and zero context leakage across workers?

Debugging across asynchronous boundaries requires tracking both operation identity and individual task lifecycles. Traces reveal the execution graph, context propagation preserves links across threads and processes, structured logs supply concrete events, and metrics reveal scale and anomalous hotspots. When these signals align, operators can trace sink symptoms back to the exact failing boundary without mistaking timeouts, retries, or cancellations for committed business outcomes.
