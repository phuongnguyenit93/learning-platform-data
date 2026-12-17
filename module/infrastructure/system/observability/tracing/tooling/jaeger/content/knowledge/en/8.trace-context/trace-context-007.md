# Background Tasks, Detached Tasks, and Choosing to Start a New Trace

In Java systems, an HTTP request may kick off work that runs after the response has been returned: sending emails, processing images, syncing data, emitting events, or running a queued job. When this happens, engineering teams must decide whether the background task's trace should continue the original request's trace or start a new trace linked back to that request.

With Jaeger v2 and OpenTelemetry, this decision is expressed through trace context, parent–child relationships, and span links. Choosing the right relationship keeps timelines reflective of actual execution flow, avoids keeping a trace open too long, and still preserves the ability to trace background work back to the originating request.

## 1. Distinguishing Asynchronous Tasks from Detached Tasks

These two terms are often used interchangeably, but they are not identical:

- **Asynchronous task:** work executed on a different thread, executor, callback, or worker than the initiator. It may still be a direct logical part of the originating request.
- **Detached/background task:** work with an independent lifecycle and completion path separate from the initiating request. The request may return its response before the work starts or finishes; the work can retry, rerun, or outlive the request.

For example, a request that invokes a `CompletableFuture` and waits for the result before returning a response is asynchronous in execution, yet can still be a direct part of the request trace. Conversely, a request that writes a message to a queue and returns `202 Accepted`, where a worker processes the message minutes later, is a background task with its own lifecycle.

Do not decide to start a new trace solely because code runs on another thread. The key question involves business relationship and timing: is the task part of an operation whose result the request awaits, or is it independent work triggered by the request?

## 2. Trace Context Must Cross Asynchronous Boundaries

OpenTelemetry stores the active span in `Context`. When a span is activated, `Span.current()` reads the span from the current thread's context. If work moves to an executor or message broker, context must be propagated alongside the work to preserve trace correlation.

Over HTTP, propagators usually inject and extract W3C Trace Context via `traceparent` and potentially `tracestate`. With message brokers, the application must write trace context into message headers or metadata, and the consumer extracts it during processing.

Trace context is not business payload. It carries observability correlation data such as trace ID, span ID, flags, and potentially baggage. Baggage can traverse multiple services, so propagate only required values and never put tokens, personal data, or secrets into it.

### Propagating context via Executor in Java

When creating a task while a span is active, capture the current context and wrap the `Runnable`/`Callable` with `Context.wrap`:

```java
Context taskContext = Context.current();

executor.execute(taskContext.wrap(() -> {
    log.info("Starting background task processing");
    processOrder();
}));
```

`Context.wrap` activates the captured context while the task runs and restores the previous context when the task finishes. Spans created inside the task become child spans of the active span in the captured context.

The OpenTelemetry Java agent instruments several executor libraries and frameworks to propagate context automatically. When using supported libraries, avoid wrapping a second time if doing so duplicates or alters context. For custom executors or uninstrumented callbacks, check the agent/SDK documentation and use explicit wrappers.

### Propagating context via message brokers

With queues or brokers, thread context does not automatically travel with messages. The producer must inject context into metadata; the consumer extracts context before creating the processing span.

General example with the OpenTelemetry Java API:

```java
TextMapPropagator propagator =
    openTelemetry.getPropagators().getTextMapPropagator();

// Producer: inject context into message headers.
propagator.inject(Context.current(), message.headers(),
    (carrier, key, value) -> carrier.put(key, value));

// Consumer: extract context from message headers.
Context parentContext = propagator.extract(Context.root(), message.headers(),
    (carrier, key) -> carrier.get(key));

Span span = tracer.spanBuilder("process order message")
    .setParent(parentContext)
    .startSpan();
try (Scope scope = span.makeCurrent()) {
    processOrder(message);
} catch (RuntimeException e) {
    span.recordException(e);
    span.setStatus(StatusCode.ERROR);
    throw e;
} finally {
    span.end();
}
```

The snippet illustrates a carrier with `headers()`, `put`, and `get` APIs; substitute the adapter matching Kafka, RabbitMQ, JMS, or your actual broker. When built-in OpenTelemetry instrumentation is available for your client/consumer, prefer the instrumentation's standard mechanism to avoid duplicate inject/extract logic.

## 3. When Should You Keep a Parent–Child Relationship?

Use parent–child when the new span describes a direct part of the parent operation and belongs as a branch in the same trace.

Commonly suitable scenarios:

- A request dispatches a task to an executor and awaits the result before returning a response.
- A request fans out multiple parallel service calls and aggregates results before completing.
- A callback or future continues the request's work with trace context propagated properly.
- A consumer processes a message in a flow where direct causal correlation with sending the message is desired and queue wait time does not make the trace excessively long or hard to manage.

In this model, the child span keeps the same trace ID and has its parent span ID pointing to the parent span. Jaeger displays them within the same trace, making it easy to read an end-to-end request flow.

Example using context capture with an executor:

```java
Context parent = Context.current();

CompletableFuture<Result> future = CompletableFuture.supplyAsync(
    parent.wrap(() -> {
        Span span = tracer.spanBuilder("calculate price").startSpan();
        try (Scope scope = span.makeCurrent()) {
            return calculatePrice();
        } finally {
            span.end();
        }
    }),
    executor
);

Result result = future.join();
```

`Context.wrap(Supplier)` returns a `Supplier` executed within the captured context; use a compatible OpenTelemetry Context API version. In production applications, if the Java agent already instruments `CompletableFuture` and the executor in use, verify context propagation before adding manual wrappers.

### Consequences of long traces

If a request enqueues a message and returns a response, yet a worker processes the message hours later using parent–child, the trace can span from the initial request all the way to worker completion. This can complicate search, sampling, retention, and duration interpretation. A long trace is not inherently wrong, but consider whether it accurately represents a single unit of work operators expect to observe.

For high-latency queues, frequent retries, or multi-stage long-running work, span links and a new trace usually express the lifecycle more clearly.

## 4. What Is a Span Link and How Does It Differ from Parent–Child?

A span link expresses a relationship between spans without making the linked span the parent of the current span. A span link can point to the `SpanContext` of a span in the same trace or a different trace.

| Characteristic | Parent–child | Span link |
|---|---|---|
| Trace ID | Child span uses the same trace ID as parent | Linked span may belong to a different trace ID |
| Relationship | Parent–child tree | Reference relationship, creates no parent |
| Parent span ID | Points to parent span | Does not change parent; link stores referenced context |
| Best suited for | Direct part of the same operation | Related work with independent lifecycle, multiple origins, or delayed processing |
| Display | Usually appears in the same trace tree | Display/navigation depends on Jaeger UI and backend support |

Links are useful when a new span needs to record "this work was initiated by that span" without stretching the old trace or when there is no single parent. For example, a worker processing a message after a long wait can start its own trace and link back to the producer span.

A single span can have multiple links. This is helpful when a task aggregates data from multiple messages or source events. In that scenario, choosing one message as the parent distorts relationships because the other messages are equally true input sources.

Links should be added when building the span, because samplers may need link information at sampling decision time. Do not assume adding links after a span has started will behave as desired; span APIs typically accept links via `SpanBuilder` before `startSpan()`.

## 5. Starting a New Trace for a Detached Task and Linking to the Origin Request

When a worker has an independent lifecycle, you can start a new trace so every job execution has its own timeline. To retain a reference back to the originating request, add a link to the request's span context on the new root span.

Java example:

```java
SpanContext origin = Span.current().getSpanContext();

SpanBuilder builder = tracer.spanBuilder("process detached order job")
    .setNoParent();

if (origin.isValid()) {
    builder.addLink(origin);
}

Span jobSpan = builder.startSpan();
try (Scope scope = jobSpan.makeCurrent()) {
    processDetachedOrder();
} catch (RuntimeException e) {
    jobSpan.recordException(e);
    jobSpan.setStatus(StatusCode.ERROR);
    throw e;
} finally {
    jobSpan.end();
}
```

`setNoParent()` tells the new span not to inherit the current active parent. `addLink(origin)` preserves the association with the span that initiated the work. Once the new span is created, child spans inside the job continue this new trace.

In queue processing, producer context must be injected into the message. The consumer extracts context and retrieves the source span context to create a link:

```java
Context extracted = propagator.extract(Context.root(), headers, getter);
SpanContext producer = Span.fromContext(extracted).getSpanContext();

SpanBuilder builder = tracer.spanBuilder("consume order")
    .setNoParent();
if (producer.isValid()) {
    builder.addLink(producer);
}

Span consumerSpan = builder.startSpan();
try (Scope scope = consumerSpan.makeCurrent()) {
    processMessage();
} finally {
    consumerSpan.end();
}
```

This illustrates a worker starting a new trace. If you want the consumer span to be a child span inside the producer's trace, use `.setParent(extracted)` instead of `.setNoParent().addLink(producer)`. Do not use both together if your goal is to separate traces; the choice must reflect the desired observability relationship.

### When to start a new trace without a link

If a job runs on a cron schedule or starts independently without an originating request/span to trace back to, create a new root span without adding links. You can attach job ID, job type, run number, or partition as controlled span attributes. Never use trace ID as a business job ID or idempotency key.

## 6. Choosing Between Parent–Child, Link, or Independent Trace

| Scenario | Recommended model | Reason |
|---|---|---|
| Request calls executor and awaits result | Parent–child | Work is a direct part of the request |
| Request fans out parallel calls and awaits all | Parent–child for each branch | Branches are components of the overall operation |
| Request enqueues job and returns response; worker runs later | New trace + link to producer | Decouples job lifecycle from request while preserving origin link |
| Consumer processes message after long queue delay | New trace + link or parent–child depending on goal | Link avoids stretching a trace across long wait times |
| Batch aggregates multiple messages for processing | New trace + multiple links | No single parent represents all origins |
| Independent cron job | New trace, no link | No originating request to correlate |
| Job with multiple retries | Separate trace per attempt, linked to origin/prior attempt if needed | Easier to inspect individual runs and retry errors |
| Work intentionally detached from request with no traceback needed | Independent new trace | Reduces coupling between the two lifecycles |

These are design guidelines rather than rigid rules for every system. For short work with direct causal coupling, parent–child is easy to read. For long jobs, retries, or multi-source workloads, a new trace with links usually yields a cleaner model.

## 7. Sampling When Starting a New Trace

A parent-based sampler normally inherits the sampling decision from the parent context. When continuing parent–child, the originating trace's decision can influence child spans via the sampled flag and sampler policy.

When calling `setNoParent()` to start a new trace, the new span no longer inherits a parent decision via normal parent-based sampling. The sampler treats it as a new root span per SDK configuration. Adding a link does not automatically mean the new trace inherits the source trace's sampled decision.

Keep this in mind when designing:

- If the original trace was not sampled but the new job has an independent sampler, the job trace may still be retained.
- If the original trace was sampled, the new job trace is not automatically sampled merely because it links to it.
- Head samplers decide when the span starts; attributes or outcomes only known after the job finishes cannot inform the initial decision without a corresponding mechanism.
- Tail sampling in the collector can select job traces by error, duration, or received attributes, though policies evaluate each trace individually and should not assume links merge two traces into a single sampling unit.

For critical tasks, you can configure a dedicated root sampler for workers or tail sampling policies to improve retention of error traces. Evaluate added trace volume, collector resources, and storage. Do not set 100% sampling across high-traffic production workers without assessing cost.

## 8. Context Propagation and Message Lifecycle

For queues, context must be stored in metadata alongside the message to survive the time the message spends in the broker. Key principles:

1. Producer injects W3C Trace Context using a standard propagator into headers/metadata.
2. Broker persists and forwards metadata alongside the message.
3. Consumer extracts context before creating the processing span.
4. Choose parent–child or link based on lifecycle and causal relationship.
5. Record message ID, destination/topic, consumer group, and attempt number as appropriate attributes, avoiding sensitive data.
6. Handle messages lacking context or carrying invalid context by starting a new root span.

If the broker or framework already provides OpenTelemetry instrumentation, inspect how it injects/extracts and creates producer/consumer spans. Adding duplicate manual instrumentation can emit two spans for one operation or inject context twice.

### Messages processed multiple times

During retries, each execution attempt may warrant its own span. You can use a new trace per attempt and link back to the original message context or previous attempt. Keeping the exact same trace across all retries can make traces huge and hard to analyze. Clearly distinguish IDs representing message, job, and attempt; they are business metadata, not replacements for trace/span IDs.

### Batches receiving multiple messages

When a worker collects multiple messages for combined processing, the batch processing span can link to multiple producer span contexts. Avoid arbitrarily picking the first message as parent for the whole batch when messages are independent. Cap link counts and metadata size to avoid oversized spans; for very large batches, consider a representative set of links or recording business relationships in dedicated messaging/job systems.

## 9. Context, Cancellation, and Deadlines Are Not the Same Thing

OpenTelemetry `Context` propagates spans and telemetry-related context values. It does not replace timeouts, cancellation, or request-handling framework lifecycles.

When an HTTP request completes, the framework may cancel request-scoped tasks or close associated resources. A job designed to outlive the response requires an independent lifecycle: durable queue, workers, retry policy, separate deadlines, and graceful shutdown handling. Do not keep an expired request object or transaction alive simply because an OpenTelemetry Context was captured.

Similarly, do not use request context as a dumping ground for all data the job needs. Serialize required business data into the message/job record. Propagate only trace context and minimal baggage for observability.

If work truly must abort when a request is canceled, propagate cancellation/deadlines through framework or task APIs. If work must proceed independently, ensure request cancellation does not inadvertently kill the worker. This choice belongs to business and runtime design, not parent–child vs. span links.

## 10. Finding Related Traces in Jaeger

When using parent–child, spans share the same trace ID. Searching by the original request's trace ID displays child spans provided they were exported, retained, and stored successfully.

When using a new trace + link, there are at least two trace IDs:

- The trace of the request that created the work.
- The trace of the worker executing the work.

Log both the origin trace ID and job trace ID in logs or orchestration systems if bidirectional navigation is needed. Links are stored in span data depending on SDK and backend support; how the Jaeger UI renders or navigates to linked spans depends on the UI and version in use. If the UI lacks direct navigation, inspect span responses via the Query API or look up origin/job traces using logged IDs.

To investigate a job:

1. Search logs of the enqueue request by `trace_id`.
2. Obtain the job/message ID from business logs.
3. Search consumer logs by job/message ID to find the processing attempt's trace ID.
4. Open the worker trace in Jaeger and inspect span links back to producer context if present.
5. Open the origin request trace using the original trace ID to see why the job was created.
6. Compare enqueue timestamp, worker start time, retry attempts, and completion time.

Do not assume two linked traces will always merge into a single trace tree in the UI. A link is a reference relationship; it does not alter trace IDs.

## 11. Complete Example: Request Enqueues Job and Worker Processes Independently

Suppose `order-service` receives a request to generate an invoice. The service writes a job to a queue and responds immediately. `invoice-worker` processes the job later; the job supports retries and may take several minutes.

Desired flow:

```text
Trace A: HTTP request
  API server span
    └── enqueue invoice job span
             |
             | inject trace context into message
             v
          Message broker
             |
             | worker extracts context
             v
Trace B: background job
  process invoice span (root)
    ├── read order span
    ├── render invoice span
    └── upload document span

Trace B root span --link--> producer/enqueue span in Trace A
```

In the producer, retrieve the active context and inject it into message headers before publishing. In the consumer, extract context, obtain the source `SpanContext`, start a new root span using `setNoParent()`, and add the link. Child spans inside the worker continue Trace B.

Attach helpful attributes such as `messaging.destination.name`, `messaging.message.id`, `job.type`, and `job.attempt` per semantic conventions and system standards. Check your OpenTelemetry semantic conventions version to use compatible attribute names. Never record sensitive message contents on spans.

If the worker fails and retries, each attempt can create a new span or a new trace per observability policy. Retain the same job ID to group attempts in logs and job trackers; use links to connect attempt traces to the producer or prior attempts when needed.

## 12. Common Design Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| Worker span appears as an unintended new trace | Context was not injected/extracted or was lost across thread switch | Check propagators, message headers, and executor instrumentation |
| Request trace spans several hours | Worker uses parent–child despite independent job lifecycle | Consider a new trace with a link to the producer |
| Job trace cannot be traced back to origin request | Context not saved or span link omitted | Inject context into message and add link on job root span |
| Worker logs lack trace ID | Context was not activated on the processing thread | Use instrumentation or wrap/extract context properly |
| Worker traces sampled differently from requests | New trace uses its own root sampler | Design worker policies and inspect head/tail sampling |
| Batch span has one arbitrary parent | One message picked as parent for multiple origins | Create a root span and link to appropriate producer spans |
| Job gets canceled when request responds | Task remains tied to request lifecycle/cancellation | Use independent queue/worker lifecycle and separate deadlines |
| Jaeger UI does not navigate to span link | UI/version does not render links as expected | Check span data/Query API and log origin trace IDs |

## 13. Checklist for Selecting a Trace Model

Before implementing a background task, answer these questions:

- Does the request wait for the task result before completing?
- Can the task start after a long delay or run longer than the desired retention/duration of request traces?
- Is there a single parent, or do multiple messages/events trigger the work?
- Do retries need to be analyzed individually per attempt?
- Is traceback from job to originating request required, or is the job completely standalone?
- Does the new trace's sampling require a separate policy?
- Which context and baggage fields are permitted across the broker?
- Does the worker have an independent lifecycle, timeout, cancellation, and shutdown?

Choose parent–child when the task is a direct part of the request and belongs in the same trace. Choose a new trace + span link when the task has an independent lifecycle yet still needs origin correlation. Choose an independent new trace when there is no origin to correlate. For multi-source batches, use multiple links instead of forcing messages into a misleading parent–child tree.

## 14. Key Principles to Remember

- Asynchronous does not automatically mean starting a new trace; decide based on business relationship and lifecycle.
- Use OpenTelemetry Context to propagate span context across executors and callbacks; use propagators across HTTP or message metadata.
- Parent–child keeps spans in the same trace; span links create reference relationships without changing parents.
- For long jobs, retries, or multi-source batches, a new trace with links usually gives clearer observability.
- Use `setNoParent()` when you truly want an independent root span; add links before `startSpan()`.
- A new trace makes its own sampling decision; a link does not automatically inherit the source trace's sampled decision.
- Do not confuse OpenTelemetry Context with cancellation/deadlines or business job payloads.
- Store job/message IDs as business metadata; never use trace ID as an idempotency key.
- Jaeger can store link relationships in span data, though UI navigation varies by version; keep the source trace ID in logs so traceback is always possible.

Trace design for background tasks should reflect actual lifecycles and causality. Propagate context when work continues the same request, use span links when a job needs its own trace while still referencing the origin request, and start independent traces for unlinked background work. This approach keeps Jaeger v2 traces legible, supports retries and long-running work, and preserves end-to-end investigation capabilities.
