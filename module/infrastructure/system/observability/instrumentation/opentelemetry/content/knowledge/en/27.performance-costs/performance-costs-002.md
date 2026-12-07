# Spans per Request and Appropriate Granularity

A request in a Java/Spring Boot application may traverse controllers, services, databases, HTTP clients, message brokers, and multiple other services. If every function call creates a span, traces become massive, consuming CPU, memory, network, and storage without speeding up investigations. Conversely, if only a single span wraps the entire request, operations teams lack the data to pinpoint which layer is slow or failing.

Good design chooses enough spans to represent operationally meaningful operations. Each span should answer a concrete question: which service handled the request, which dependency was called, which data operation was slow, or which business step failed. Small details that do not need their own lifecycle can be recorded as span attributes or span events.

In the **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY** module, traces, metrics, and logs are collected from Java/Spring Boot applications and routed through the Collector. The number of spans per request directly impacts telemetry volume and investigative capability. This article covers how to define span boundaries, estimate volume, control granularity, and measure the trade-off between observability and performance.

## 1. A Span Represents an Operation with a Lifecycle

A span represents an operation with a start time, an end time, and an execution context. It can contain:

- Operation name and `SpanKind`.
- Start time and end time.
- Parent span or span links.
- Attributes describing the operation.
- Events occurring during the operation.
- Status and exception information.

A trace is a collection of spans linked through parent-child relationships or span links. A span should not be used like a timestamped log line. If you only need to mark an event milestone inside an operation, an event is usually more appropriate.

A well-designed span has clear boundaries. For example, a server span for an HTTP request covers request processing time in the service; a client span for calling the inventory service covers time waiting on that dependency; a database client span covers the query operation. These boundaries allow comparing latency across layers.

## 2. Choosing Span Boundaries by Operational Questions

Before creating a span, determine whether that operation needs to be queried, timed, or error-classified independently.

| Operation | Create a separate span? | Reason |
|---|---|---|
| HTTP server request | Yes | Main request boundary and latency |
| HTTP/gRPC client call | Yes | Measure dependency latency and remote errors |
| Database query or operation | Usually yes | Isolate data access time |
| Message publish/consume | Yes | Track asynchronous processing flows |
| Multi-step business transaction | Maybe | Useful if the step has distinct meaning and duration |
| Calling a very small helper function | Usually no | Adds overhead with little investigative value |
| Simple getter/setter or mapping | No | Not an operational boundary |
| Loop iterating over individual items | Usually no | Can create thousands of spans for a single request |
| A milestone like cache hit or retry start | Usually event/attribute | Detail within an existing span's lifecycle |

Create a span when an operation has one or more of these characteristics:

1. It can be independently slow and needs separate timing.
2. It can fail independently and needs error classification.
3. It is a call across a process, service, database, or broker boundary.
4. It is a critical business step that operations teams need to query.
5. It requires a parent-child relationship or link to explain relationships in the trace.

Do not create a span merely because a piece of code has its own method name. Call stack depth is not the required trace depth.

## 3. Automatic and Manual Spans in Spring Boot

The OpenTelemetry Java Agent and instrumentation libraries can automatically create spans for HTTP servers, HTTP clients, JDBC, messaging, and several frameworks. Before adding manual spans, check which boundaries are already instrumented.

A Spring Boot request going through a controller and calling an internal service is typically already inside a server span. Adding spans to every controller/service method can produce duplicate spans and make traces hard to read. Manual spans should add a meaningful business operation not yet represented by automatic instrumentation.

For example, if HTTP client instrumentation already creates a span for calling inventory, do not wrap that exact call in another manual span with a similar name. If you need to measure a business step consisting of checking stock, applying reservation rules, and persisting a reservation, you can create one span for the composite operation; the client/database spans remain its child spans when context is properly propagated.

## 4. Estimating Spans per Request

You can estimate the average number of spans by listing the observable boundaries in a request flow:

| Request component | Illustrative span count |
|---|---:|
| HTTP server request | 1 |
| Two HTTP client calls | 2 |
| Three database operations | 3 |
| One critical business operation | 1 |
| One message publish | 1 |
| **Total** | **8** |

Actual numbers depend on frameworks, instrumentation, retries, batching, and how operations are defined. The example above is only a capacity-planning model.

At a steady request rate, generated spans per second can be estimated as:

\[
\text{spans/s} \approx \text{requests/s} \times \text{average spans/request}
\]

If the application receives 500 requests/s and averages 8 spans/request:

\[
500 \times 8 = 4{,}000 \text{ spans/s}
\]

If 10% of traces are kept via trace-level head sampling, expected exported spans are roughly 400 spans/s, assuming each trace has a similar span structure and the sampler retains the entire selected trace. Sampling does not reduce the cost of every context/span creation step in the application at the same ratio; it primarily reduces recorded/exported spans and storage.

## 5. Calculating Daily Volume and Data Costs

From spans per second, you can estimate spans per day:

\[
\text{spans/day} = \text{spans/s} \times 86{,}400
\]

At 4,000 spans/s:

\[
4{,}000 \times 86{,}400 = 345{,}600{,}000
\]

That is roughly 345.6 million spans/day before sampling. If 10% of traces are retained, expected exported spans are roughly 34.56 million/day in the simplified model above.

Raw volume estimate:

\[
\text{ingest bytes/day} \approx \text{exported spans/day} \times \text{average encoded bytes/span}
\]

This is only an input estimate. Actual stored volume also depends on compression, indexing, replication, metadata, retention, backend format, and storage engine overhead. A span with many attributes, events, links, or stack traces can be substantially larger than one with only a few fields.

Do not apply a single fixed byte/span number across all systems. Measure actual OTLP payload sizes on representative data, then compare backend ingest and storage.

## 6. How Fan-Out and Retries Multiply Span Counts

A single request may call multiple dependencies in parallel. If each dependency call has a client span, fan-out increases span counts with the number of branches.

~~~mermaid
flowchart TD
    A[HTTP server span] --> B[Order operation span]
    B --> C[Inventory client span]
    B --> D[Pricing client span]
    B --> E[Payment client span]
    B --> F[Order database span]
~~~

If a request calls 3 dependencies and each dependency is retried 2 times, up to 9 client attempts may appear if each attempt is instrumented individually. Total spans reflect not just the number of logical dependencies, but also the actual number of execution attempts.

Retry spans are valuable when you need to know which attempt was slow or failed. However, do not create extra manual spans for the same attempt if HTTP client instrumentation already creates them. Use attributes or events on the operation span to record aggregate retry counts; keep individual client spans when per-attempt analysis has operational value.

## 7. When to Use a Span Event Instead of a New Span

A span event marks a point in time during an existing span's lifecycle. Events are appropriate when you need a timestamp and some attributes without needing a separate operation with its own duration, parent-child structure, and independent status.

For example, a payment processing span can record events for milestones such as:

- payment validation completed.
- retry scheduled.
- fallback provider selected.
- response received.

If each milestone does not need independent duration measurement, events keep traces compact. If a step can take significant time, calls a dependency, or requires separate latency aggregation, creating a child span is more useful.

An event can carry attributes and a timestamp, but does not replace a child span when you need to know when an operation started and ended.

## 8. When to Use Span Links Instead of Parent-Child

Parent-child represents a span executed within the context of a parent span. Span links represent relationships between spans without forcing them into a single parent-child tree.

Links are suitable in cases such as:

- A consumer processing a batch of multiple messages, each with its own trace context.
- An operation aggregating results from multiple requests or workflows.
- Asynchronous work triggered from multiple source contexts.
- A new trace starting that needs to reference a prior trace.

If a batch consumer processes 100 messages and each carries a trace context, creating a child span for each message can dramatically increase span counts. A single processing span can link to the message contexts when operation semantics fit. This choice must preserve the ability to investigate individual messages per business requirements.

Do not use links merely to reduce span counts if doing so loses necessary boundaries. Choose parent-child or links based on the actual relationship of the work.

## 9. Stable and Meaningful Span Names

Span name is a key dimension in trace search and span-derived metrics. Names should describe the operation without containing dynamic values.

| Names to avoid | Better names |
|---|---|
| GET /orders/981273 | GET /orders/{orderId} |
| select-order-981273 | SELECT orders |
| reserve-stock-user-abc | inventory.reserve |
| process-message-4f92... | message.process |
| call-payment-10.2.4.18 | payment.authorize |

Names containing IDs, full URLs, or dynamic addresses create many distinct groups, making searching difficult and increasing cardinality when converting span data into metrics. Use route templates, operation names, or stable method names.

Span names should be short and readable on a trace waterfall. Place variable details in controlled attributes rather than concatenating every value into the span name.

## 10. Choosing Useful Attributes and Limiting Cardinality

Attributes add context to a span. Keep only fields that assist with querying, grouping, or explaining errors:

- HTTP method, route template, and response status.
- Database system, operation, and collection/table where permitted by policy.
- RPC service/method.
- Dependency name or messaging destination with a bounded set of values.
- Error type and outcome.
- Business operation type if it contains no unique identifiers.

Avoid putting the following values into span attributes without an evaluated need:

- Raw request/response bodies.
- Authorization headers, cookies, tokens, or secrets.
- Emails, phone numbers, and personal data.
- User IDs, order IDs, or session IDs unnecessary for investigation.
- Full URLs containing dynamic query parameters.
- Repeated stack traces across multiple spans when only needed on the error span.

Attributes do not necessarily increase span counts, but they increase per-span size, index size, and query cost. High-cardinality attributes can also bloat spanmetrics or backend indexes if used as dimensions.

## 11. Avoiding Duplicate Spans and Double Instrumentation

A Java application may receive instrumentation from the Java Agent, Spring starters, SDK instrumentation, and libraries that create spans themselves. If the same boundary is instrumented twice, a trace can contain two nearly identical spans with nested timings.

Check:

1. Does the agent automatically instrument HTTP server/client, JDBC, or messaging?
2. Is a Spring instrumentation library enabling the same boundary?
3. Is a custom interceptor/aspect creating spans for the same operation?
4. Is an exporter/bridge recreating spans instead of preserving the current context?

Do not disable automatic instrumentation simply because a trace has many spans. First determine which spans represent distinct boundaries and which are genuinely duplicates. Keep one authoritative instrumentation source per boundary; add manual spans for business operations not yet represented.

## 12. Example: Creating a Business Span in Java

The example below creates a span for a meaningful business operation, recording exceptions and status when the operation fails:

The method assumes the service class has an injected `ReservationService` named `reservationService`.

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public Reservation reserve(
        Tracer tracer,
        String warehouse,
        String sku) {
    Span span = tracer.spanBuilder("inventory.reserve")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("inventory.warehouse", warehouse);
        Reservation result = reservationService.reserve(sku);
        span.setAttribute("inventory.outcome", "reserved");
        return result;
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR);
        throw error;
    } finally {
        span.end();
    }
}
~~~

This example illustrates an operation span. Before using it in production, ensure the tracer is obtained from the configured OpenTelemetry SDK/Agent and do not create a new tracer provider per request. If `warehouse` or `sku` is sensitive or high-cardinality data, do not record those values directly; replace them with warehouse type or outcome values from a bounded set.

Child spans created while a parent span is current inherit the parent context. Scopes must be closed properly to restore context, especially in thread pools. Do not retain a Scope across thread lifetimes or asynchronous tasks.

## 13. Using Events for Internal Details

Example of recording a retry milestone on the current span:

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;

Span.current().addEvent(
        "inventory.retry_scheduled",
        Attributes.of(
                AttributeKey.longKey("retry.attempt"), attempt,
                AttributeKey.stringKey("retry.reason"), "temporarily_unavailable"
        )
);
~~~

Events do not have their own duration. If you need to measure retry wait time or individual dependency attempts, create a span for that operation or rely on client spans created by automatic instrumentation.

Do not record every loop iteration as an event if the item count is very large. Each event also carries payload and export cost; you can record an aggregate retry count or events at key milestones.

## 14. Limiting Span Attributes, Events, and Links

A span can carry many attributes, events, and links. The SDK typically supports limits on counts or value lengths to control memory and payload size. Limits should be explicitly defined rather than leaving inputs unbounded.

When choosing limits:

- Keep attributes that support search, semantic conventions, and error classification.
- Cap the number of events if an operation can emit many events.
- Cap links when processing large batches or large fan-in.
- Limit attribute value lengths to avoid huge payloads.
- Do not rely on attribute retention order if the SDK/backend may drop entries beyond the limit.

SDK limits do not replace good design. If a span frequently hits limits, review repeated recording or placing large data into attributes/events.

## 15. How Sampling Changes Exported Span Counts

Sampling determines which traces are recorded and forwarded. With head sampling, decisions are typically made when a trace starts; spans in the trace are kept or dropped under that same decision. Therefore, lowering the sampling ratio can sharply reduce export volume without necessarily reducing CPU for all instrumentation proportionally.

With tail sampling at the Collector, the Collector must receive spans before deciding to keep a trace. The application and network still have to send spans to the Collector; tail sampling mainly reduces trace volume exported onward to the trace backend.

| Strategy | Where cost is reduced | Limitations |
|---|---|---|
| Head sampling at SDK/Agent | Reduces spans recorded/exported and sent from the application | Can drop error traces if the decision is not to keep upfront |
| Tail sampling at Collector | Reduces traces stored in backend after Collector receives spans | Does not eliminate ingest/network/Collector cost before the sampler |
| No sampling | Keeps full traces per configuration | Higher ingest, storage, and query costs |

Do not choose a sampling ratio solely to hit an ingest number. Check trace completeness, rare errors, tail latency, and investigation requirements before lowering sampling.

## 16. Span Count and Trace Completeness

A trace is only valuable when critical spans are kept together. Head sampling via trace context usually makes consistent decisions for a trace, whereas tail sampling must receive all relevant spans before deciding.

If a load balancer distributes spans of the same trace across multiple Collector instances without proper grouping, the tail sampler may see an incomplete trace. As a result, traces may miss client/server spans or receive wrong decisions.

When measuring spans/request, distinguish between:

- Spans created in the application.
- Spans recorded by the SDK sampler.
- Spans exported to the Collector.
- Spans retained by the Collector after processors/sampling.
- Spans successfully stored by the backend.

These numbers are not necessarily equal. Discrepancies between stages are a signal worth monitoring.

## 17. Optimizing Collector and Exporters as Volume Grows

As span counts grow, the Collector needs CPU and memory to receive, decode, process, batch, queue, and export. Processors such as `transform`, `attributes`, `tail_sampling`, and `spanmetrics` have different costs.

Points to control:

- Use `memory_limiter` to protect the Collector.
- Use `batch` processor with appropriate size/timeout.
- Configure sending queues and retries according to backend capacity.
- Monitor queue occupancy, exporter failures, and refused telemetry.
- Limit cardinality when `spanmetrics` derives metrics from spans.
- Measure CPU, memory, GC, and network under representative load.
- Avoid scaling replicas without checking routing/stateful processing.

Larger batches can reduce export calls but increase memory and flush latency. Smaller batches reduce wait time but can increase request counts to the backend. Measure on realistic workloads.

If using tail sampling, `spanmetrics`, or stateful processors, evaluate affinity/routing and memory against concurrent trace counts. Do not assume a Collector gateway is stateless just because it runs multiple replicas.

## 18. Measuring Instrumentation Overhead in a Controlled Way

To evaluate whether span counts are appropriate, compare runs under the same workload and infrastructure conditions:

1. Baseline: instrumentation disabled or minimal baseline as a reference.
2. Auto instrumentation: enable Java Agent with required instrumentations.
3. Auto + business spans: add custom spans at selected boundaries.
4. Auto + business spans + sampling: test sampling policies.
5. Collector/backend: measure with export to an actual pipeline rather than in-memory only.

Collect at least:

- Throughput (requests/s).
- Latency p50, p95, and p99.
- CPU utilization and CPU time.
- Heap usage, allocation rate, and GC pause.
- Spans created/exported per request.
- OTLP payload size and network throughput.
- Collector queue size, refused spans, and exporter errors.
- Backend ingest volume, storage growth, and query latency.

Run warm-up before taking measurements, using the same request mix, concurrency, and measurement window. Repeat enough times to distinguish real changes from noise. Do not measure only a single request because overhead can differ under high load and GC activity.

Compare relative change:

\[
\text{overhead latency} =
\frac{\text{latency}_{instrumented}-\text{latency}_{baseline}}
{\text{latency}_{baseline}} \times 100\%
\]

For example, if baseline p95 is 100 ms and post-instrumentation p95 is 104 ms, the relative increase is 4%. This is a comparison within the same benchmark, not a universal overhead guarantee for every application.

## 19. Designing Benchmarks to Find the Right Granularity

Test changing one factor at a time:

| Experiment | Question |
|---|---|
| Auto instrumentation only | What is the baseline cost of instrumented libraries? |
| Add one business span/request | Does the business span aid investigation enough to justify overhead? |
| Add spans for every internal method | How much do span counts and latency rise, and does investigative value improve? |
| Convert internal spans to events | Do payload size and trace readability improve? |
| Reduce attribute set | How do payload and index costs change? |
| Lower sampling ratio | How much does backend ingest drop and how is trace completeness affected? |
| Increase batch size | How do throughput, memory, and export latency change? |

Benchmarks must include success, error, retry, fan-out, async, and spike flows. A flow with only sequential successful requests typically does not represent production workloads.

## 20. Reading Traces to Detect Over-Granular Spans

A trace may be overly granular if:

- The waterfall is filled with very short spans from helper methods.
- Span names repeat without representing new boundaries.
- Multiple spans exist for the same HTTP/JDBC operation due to double instrumentation.
- One request generates hundreds or thousands of spans without a matching batch/async requirement.
- Operators struggle to spot the server span, dependency spans, and business operations.
- Span attributes/events repeat data that can be derived from the parent or Resource.

A trace may be too coarse if:

- Only the server span exists even though the request calls multiple dependencies.
- Database wait time cannot be separated from internal processing time.
- It is unclear which business operation failed.
- Important retries/fallbacks leave no trace.

The goal is a trace that reflects the structure of work, not the lowest possible span count.

## 21. Complementary Metrics When Not Every Operation Needs a Span

Some questions require large-scale statistics rather than tracing every execution. Use metrics for:

- Operation invocation counts.
- Success/failure rates.
- Duration distributions.
- Queue depth or queued message counts.
- Cache hit/miss.
- Retry counts.
- Items processed in a batch.

Metrics allow observing trends at typically lower cost than storing a span for every small operation. When a representative request is needed, exemplars can link metric measurements to traces when supported by the SDK/exporter/backend.

Do not put dynamic IDs into metric dimensions. A counter metric with operation and outcome dimensions is usually more useful than millions of spans or time series split by user/order ID.

## 22. Practical Rules for Choosing Span Granularity

1. Keep automatic spans at necessary HTTP, RPC, database, and messaging boundaries.
2. Add business spans for operationally or business-meaningful operations.
3. Do not create spans for every method, getter/setter, or small loop.
4. Use events for milestones inside a span's lifecycle that do not need separate durations.
5. Use span links when work relationships are fan-in/batch or do not fit parent-child.
6. Use stable span names without dynamic IDs or URLs.
7. Limit attributes, events, links, and value sizes.
8. Check for double instrumentation before adding manual spans.
9. Estimate spans/s, spans/day, and payload before broad rollout.
10. Measure p95/p99, CPU, allocation, GC, network, Collector, and backend costs.
11. Choose sampling based on investigation needs and trace completeness.
12. Use metrics for high-volume statistics; keep traces for flows requiring detailed diagnosis.

With **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**, the right span count is the number of spans sufficient to describe boundaries that can be independently slow or fail. Keep essential HTTP/RPC/database spans, add business spans for critical operations, and use events or metrics for small repeated details. Combining volume estimates with benchmarks under realistic load balances investigative capability against Java/Spring Boot, Collector, and backend overhead.
