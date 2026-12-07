# Avoiding Overly Granular, Duplicate, and Unended Spans

Good instrumentation helps traces explain which steps a request went through and which step caused latency. However, adding more spans does not automatically yield better observability. Creating spans for every tiny function, duplicating spans already created by the Java agent, or forgetting to end spans during asynchronous processing makes traces hard to read and can produce misleading data.

For Java/Spring Boot applications, three issues must be controlled together: **granularity**, **instrumentation ownership**, and **span lifecycle**. A span should represent a meaningful operation, be created only once for that boundary, and end when the work actually finishes or fails.

## Overly Granular Spans Make Traces Hard to Read

A span has a duration, name, kind, attributes, and status. It suits a unit of work needing separate measurement, such as receiving an HTTP request, calling an inventory service, querying a database, or executing a critical business step.

If you create spans for every small internal method such as getters, setters, DTO conversions, or loop iterations, traces can swell to hundreds or thousands of spans without providing useful insight. When that happens:

- Important operations get buried among tiny spans.
- Trace payloads grow, increasing bandwidth, memory, and storage costs.
- Finding the span causing slowness or errors becomes harder.
- Sampling may drop parts of the detailed data the team actually needs.

For instance, an order pricing endpoint calls 30 helper methods. Creating spans for all 30 methods is rarely useful if they are all very brief operations lacking independent I/O or business boundaries. A single `order.calculate-price` span wrapping the pricing step provides a clearer signal.

```text
Too granular:
POST /orders
  └── order.create
      ├── dto.getCustomer
      ├── dto.getItems
      ├── list.iterator
      ├── item.getPrice
      ├── item.getQuantity
      ├── money.multiply
      ├── money.add
      └── ... many other helper spans

Focused on meaningful operations:
POST /orders
  └── order.create
      ├── order.validate
      ├── order.calculate-price
      ├── inventory.reserve
      │   └── HTTP CLIENT inventory-service
      └── order.persist
          └── JDBC/DB CLIENT span
```

## Choosing the Right Granularity

Before creating a span, ask yourself: if this span appears in a trace, what question will operators use it to answer? If you cannot state a clear question, that boundary may not need its own span.

An operation usually warrants a span when it:

- Has significant enough duration to require separate measurement.
- Calls an external dependency or performs I/O.
- Can fail independently and requires fault isolation.
- Represents a business step the team needs to track.
- Runs asynchronously or crosses thread/process boundaries.

For instantaneous milestones such as a cache hit, retry start, or validation completion, use a span event if you need a marker in the current span. For counts or distributions across many requests, use metrics. For detailed event info needing independent searchability, use logs with trace context.

| Need | Appropriate recording method |
| --- | --- |
| Measure duration of an HTTP or database call | Span, typically created by library instrumentation |
| Measure a long-running business step | Manual span |
| Mark a cache hit or completed validation check | Event in the current span |
| Count total orders or measure latency distribution | Metric |
| Store detailed status messages or error payloads | Log with trace context |

Do not put order IDs, user IDs, or dynamic values into span names. Stable names like `order.create` or `inventory.reserve` enable grouping executions and comparing latency. Variable values should be recorded in attributes only when helpful, permitted, and without causing excessive cardinality or data exposure risks.

## Avoiding Duplicate Spans Between the Java Agent and Manual Instrumentation

The OpenTelemetry Java agent can automatically instrument many frameworks and libraries in Java/Spring Boot, such as HTTP servers, HTTP clients, JDBC, and several messaging clients. If developers also create manual spans around the exact same call, traces can end up with two spans describing one operation.

For example, the agent already creates a `CLIENT` span for an HTTP call to `inventory-service`. If application code also creates an `inventory.http-call` span just to wrap that exact call, the trace can show two spans with nearly identical timing and content:

```text
order.create
  ├── inventory.http-call       (manual)
  │   └── HTTP GET /inventory   (Java agent)
```

In some cases, a manual parent span remains valuable if it represents the business step `inventory.reserve`, while the agent span represents the HTTP request. The problem arises when both describe the exact same technical boundary without adding new semantics.

Divide responsibilities clearly:

- Let the agent instrument supported framework boundaries and library calls.
- Use manual spans for business steps the agent cannot infer, such as `order.validate` or `inventory.reserve`.
- Inspect existing traces before adding instrumentation.
- If a library has both agent instrumentation and manual annotations/APIs, choose one mechanism for the same boundary or configure exclusions for automatic instrumentation in a supported way.

Do not spin up a second SDK or exporter just to fix duplicate spans. First identify the span source, which library instrumented it, and which configuration is loaded.

## Do Not Create Spans at Every Application Layer

A common design mistake is creating spans in every controller, service, repository, and helper for the same operation. This makes the span tree mirror class structure instead of workflow.

For example, if `OrderController.create()`, `OrderService.create()`, `OrderRepository.save()`, and `OrderMapper.toEntity()` all create spans, evaluate whether each span answers a distinct question. You can keep the agent-created server span, one business span `order.create`, and the database span created by JDBC instrumentation. A mapper span is rarely needed unless data transformation has been identified as a bottleneck.

Design instrumentation around responsibilities rather than class counts. One class can contain multiple business operations, and one operation can traverse multiple classes. Span boundaries should follow meaningful operations, dependencies, and units of work.

## Always End Spans with the Right Lifecycle

A span must end when the operation it represents completes, fails, or is canceled. Failing to call `end()` may prevent the span from being exported, or cause it to appear only upon process shutdown with inconsistent status. A span left open too long also misleads viewers about request duration and state.

For synchronous processing, place `span.end()` in `finally` to ensure all branches end the span:

```java
Span span = tracer.spanBuilder("order.calculate-price")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

try (Scope scope = span.makeCurrent()) {
    return calculatePrice(order);
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
```

`try-with-resources` closes the `Scope` to restore the previous context; `finally` ends the span even if an exception occurs. Never call `end()` solely in the happy path, because errors or early returns will leave the span open.

Each span should have a single owner responsible for ending it. Avoid calling `end()` in both a service and its caller if two classes share lifecycle ownership of the same span. Likewise, do not end a span immediately after launching an async task if the actual work is still running.

## Keep Scopes Short and Prevent Context Leaks

`span.makeCurrent()` puts the span into the current context within the `Scope`. When the scope closes, the old context is restored. Calling `makeCurrent()` without closing the scope can cause subsequent operations on the same thread to accidentally become children of an outdated span.

Always bound scopes with `try-with-resources`:

```java
try (Scope scope = span.makeCurrent()) {
    performOperation();
}
```

Do not hold a scope open across long waits or thread boundaries. For executors and callbacks, capture context and restore it inside the executing callback or task. Context propagation and span lifecycle are related yet separate responsibilities: propagate context to preserve parent-child relationships; end the span when the work finishes.

## Handling CompletableFuture and Asynchronous Tasks

A common bug is creating a span around a call returning `CompletableFuture` and ending the span immediately when the method returns the future. The span then measures only task creation time, not the actual asynchronous work.

The example below keeps the span open until the future completes and restores context in the callback:

```java
public CompletableFuture<InventoryResult> reserveAsync(String sku) {
    Context parentContext = Context.current();
    Span span = tracer.spanBuilder("inventory.reserve")
            .setSpanKind(SpanKind.INTERNAL)
            .setParent(parentContext)
            .startSpan();
    Context spanContext = parentContext.with(span);

    CompletableFuture<InventoryResult> future;
    try (Scope scope = spanContext.makeCurrent()) {
        future = inventoryClient.reserveAsync(sku);
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        span.end();
        throw exception;
    }

    return future.whenComplete((result, error) -> {
        try (Scope scope = spanContext.makeCurrent()) {
            if (error != null) {
                span.recordException(error);
                span.setStatus(StatusCode.ERROR);
            }
        } finally {
            span.end();
        }
    });
}
```

In this example, the span is created under the current context, and the context containing the span is captured for the callback. `Scope` is opened only while initiating the async call and inside the callback; it is not held open while waiting for the future. The span ends only when the future completes. If creating the future throws synchronously, the `catch` branch records the error and ends the span.

When using async libraries with automatic instrumentation, verify whether the library already creates spans and propagates context. Do not wrap an extra span merely because an API returns a future if an agent-created span already describes the call accurately. For background tasks outliving the request, clarify whether the span represents initiation or the full background task; never leave request spans open indefinitely just to track post-response work.

## Ensuring Spans End on Errors, Cancellations, or Timeouts

Exceptions are not the only lifecycle termination path. Tasks can be canceled, time out, or be rejected before starting. Identify where span ownership lives and ensure every exit path runs through cleanup.

| Scenario | Handling approach |
| --- | --- |
| Success | Record needed attributes/outcomes and call `end()`. |
| Exception | Record exception, set appropriate status, and call `end()`. |
| Timeout | Record timeout on the span reflecting the failed operation; end the span when the work actually stops or when the API contract defines timeout as the end point. |
| Cancellation | End the span when cancellation is handled and work is no longer running; ensure cleanup callbacks are not skipped. |
| Task submission rejected | If the span was created before submission, end the span in the rejection branch. |
| Application shutdown | Let the provider flush/shutdown per lifecycle; never rely on shutdown as a substitute for per-span `end()`. |

For long-lived streams or subscriptions, a span may follow the stream lifecycle, provided clear policies cover cancel, error, and completion. If a stream can live for hours, consider per-unit processing spans, events, or metrics instead of keeping one very long request span open.

## Sampling Does Not Replace Ending Spans

A span may be non-recording due to sampling. Even so, instrumentation code must obey lifecycle rules: close scopes and call `end()` on time. Never skip cleanup merely because `span.isRecording()` returns `false`. Sampling decides which data is retained for export; it does not alter application code's responsibility to manage resources and context.

When traces are dropped by sampling, spans and attributes will not appear in the backend. If the team is debugging duplicate or unended spans, use a suitable sampling configuration in test environments for fuller visibility. Do not arbitrarily raise production sampling just to hunt down an instrumentation bug.

## How to Audit for Overly Granular, Duplicate, or Unended Spans

Inspect an end-to-end trace using a representative request:

1. **Count and group spans:** identify server, client, database, messaging, and business spans.
2. **Spot meaningless tiny spans:** spans wrapping only getters, mappers, or very short helpers can be dropped or folded into the parent operation.
3. **Spot duplicate spans:** compare names, timestamps, kinds, and parents to detect a call instrumented twice by the agent and manual code.
4. **Check durations:** abnormally long spans may be missing `end()`, or may be wrapping async work longer than intended.
5. **Check the parent-child tree:** do child spans have the right parents; is context leaked or lost across thread switches?
6. **Check all exit branches:** success, exceptions, timeouts, cancellations, and submission errors must all close spans.
7. **Evaluate diagnostic value:** does every remaining span help answer a question about latency, errors, or dependencies?

You can add tests for manual instrumentation using SDK test exporters or in-memory exporters matching your library version. Tests should verify created span counts, parent-child relationships, key attributes, and that spans end when exceptions occur. For async flows, verify spans end only after the future completes and context inside callbacks matches expectations.

## Design Checklist for Java/Spring Boot

- Use the Java agent for supported framework/library instrumentation and inspect traces before adding manual spans.
- Create manual spans for business boundaries with duration or outcomes needing independent analysis.
- Use events for instantaneous milestones, metrics for aggregates, and logs for detailed event context.
- Keep span names stable without IDs or dynamic data.
- Select `SpanKind` matching server, client, internal, producer, or consumer roles.
- Keep attributes selective, adhering to Semantic Conventions and data policies.
- Use `try-with-resources` to close `Scope` and `finally` to end synchronous spans.
- For async flows, capture/restore context and end spans when actual work finishes.
- Ensure exceptions, timeouts, cancellations, and submission failures have cleanup paths.
- Monitor span counts, dropped telemetry, CPU/memory overhead, and export latency after rollout.

Traces are useful when each span represents a meaningful operation, does not overlap with other instrumentation, and has a lifecycle matching actual work. For Java/Spring Boot, let the agent cover supported technical boundaries, add business spans judiciously, and manage `Scope`/`end()` explicitly across both synchronous and asynchronous branches. That keeps traces readable, lowers cost, and avoids spans whose durations or relationships misrepresent application behavior.
