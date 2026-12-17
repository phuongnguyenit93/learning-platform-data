# Reading the Span Timeline and Gantt Chart

A trace in Jaeger describes the journey of a request across multiple services and operations. When opening a trace, operators typically need to answer three questions: which operation started first, which operations ran concurrently, and which time interval caused the request to complete slowly. The timeline and Gantt/waterfall chart help answer these questions by placing each span on a shared time axis.

Jaeger v2 ingests traces via OpenTelemetry/OTLP, stores spans in trace storage, and provides a query UI for analysis. Each span has a start time, an end time or duration, along with parent-child relationships, attributes, events, and status. When reading the timeline, you must combine span bar position, bar length, and relationship structure; looking only at the longest bar or summing the durations of all spans often leads to wrong conclusions.

## 1. What Do the Timeline and Gantt Chart Show?

The timeline displays spans by relative time within a trace. A Gantt chart represents each span as a horizontal bar:

- The start position of the bar indicates when the span started relative to the start of the trace.
- The length of the bar represents the time interval over which the span existed.
- Bars aligned on the same axis make it easy to see nested spans, parallel spans, and wait intervals.
- The span tree structure shows parent-child relationships; horizontal position alone only indicates time, not causality.
- Colors or status indicators in the UI can help identify error spans, but you must inspect status and attributes to confirm the cause.

A trace typically has a root span representing the originating request or work item. Child spans describe operations performed inside it, such as calling another service, querying a database, or executing business logic. The root span usually spans most of the journey; child spans sit inside it or may overlap when work executes in parallel.

## 2. Reading the Time Axis and Duration

When opening a trace, Jaeger usually displays the total trace duration and the spans in chronological order. The trace start timestamp serves as the reference point for understanding the offsets of other spans.

For example, if a trace starts at `10:00:00.000` and a span starts at `10:00:00.120`, that span's offset is 120 ms. If the span ends at `10:00:00.370`, its duration is 250 ms.

\[
\text{offset} = \text{span start} - \text{trace start}
\]

\[
\text{duration} = \text{span end} - \text{span start}
\]

Duration is the wall-clock elapsed time of the operation, not the CPU time executed by a thread. An HTTP client span with a 500 ms duration may include network wait, queueing, server processing, and waiting for the response. A database span with a long duration may reflect connection pool wait, network latency, or database engine execution depending on where instrumentation is placed.

| Property | Meaning when reading the timeline |
|---|---|
| Start time | Timestamp when the span started |
| End time | Timestamp when the span ended |
| Duration | Time interval over which the span existed |
| Offset | Distance from trace start to when the span started |
| Parent span | Parent span in the trace structure |
| Span kind | Role such as `SERVER`, `CLIENT`, `INTERNAL`, `PRODUCER`, `CONSUMER` |
| Status | Span outcome, such as `OK`, `ERROR`, or `UNSET` |

Do not infer duration visually from bar width if the UI is zoomed or the axis is collapsed. Use the duration shown in the span details for accurate comparison.

## 3. Example of Reading a Gantt-Style Trace

Suppose an order creation request passes through gateway, order service, inventory service, and payment service. Illustrative data:

| Span | Service | Parent | Offset | Duration | Relative interval |
|---|---|---|---:|---:|---|
| `POST /orders` | gateway | — | 0 ms | 900 ms | 0–900 ms |
| `POST /orders` | order-service | gateway | 30 ms | 820 ms | 30–850 ms |
| `reserve inventory` | inventory-service | order-service | 150 ms | 210 ms | 150–360 ms |
| `calculate price` | pricing-service | order-service | 155 ms | 105 ms | 155–260 ms |
| `authorize payment` | payment-service | order-service | 420 ms | 370 ms | 420–790 ms |
| `SELECT payment` | payment-db | payment-service | 500 ms | 220 ms | 500–720 ms |

Simplified representation:

```text
Time (ms)       0       150       300       450       600       750       900
                |---------|---------|---------|---------|---------|---------|
gateway         [==========================================================]
order-service     [=======================================================]
inventory              [=================]
pricing                [========]
payment                                      [==============================]
payment-db                                        [==================]
```

From the timeline, we can observe:

- The request completes after about 900 ms.
- `order-service` covers most of the request processing time.
- Inventory and pricing start at nearly the same time; they may be running in parallel.
- Payment starts after those two operations, so it appears to be the next sequential phase.
- The payment database query sits inside the time interval during which payment service is processing.

The chart only suggests where to investigate. To confirm that inventory and pricing truly ran in parallel, verify parent-child relationships, timestamps, and how the application makes the calls. Two spans that overlap in time without a direct causal relationship may be two independent pieces of work.

## 4. Parent-Child Relationships and Reading Nested Bars

In distributed tracing, parent-child represents the relationship between the called operation and the operation that called it. The parent span usually covers part or all of the child span's time interval. For instance, the server span of `POST /orders` may be the parent of spans calling inventory, pricing, and payment.

When reading the span tree:

1. Start from the root span to understand the originating request or work item.
2. Expand child spans to inspect service, operation, and duration.
3. Drill into long or error child spans to find the slow operation.
4. Compare the child's time interval against the parent's to understand how the time was spent.
5. Check the span kind to distinguish incoming request handling from outbound calls.

A long child span is not necessarily the sole reason the parent is slow. The parent may perform additional work before and after the child, or have multiple children running concurrently. If a parent lasts 900 ms and has two children of 300 ms and 400 ms that overlap by 250 ms, you cannot add the child durations and conclude the total time is 700 ms or 950 ms. You must read the actual positions on the timeline.

A span link is a different kind of relationship from parent-child. With asynchronous work, a consumer may create a new trace or span and link to the message context using a link. In that case, spans may be related by business workflow without belonging to the same parent-child tree. A single trace's timeline does not necessarily show all related work if it is modeled with separate traces and links.

## 5. Identifying Sequential and Parallel Processing

The timeline helps distinguish common execution patterns:

**Sequential:** span B starts after span A ends. This may be a dependency chain: validation, querying data, then calling payment.

**Parallel:** spans B and C have overlapping time intervals. The application may send two downstream calls concurrently and wait for both to finish.

**Nested:** a child span starts and ends within the parent span's interval. This is common when the parent waits on a synchronous call or an operation instrumented in the same context.

**Wait or idle gap:** there is a blank space between two spans. A gap can be uninstrumented application logic, queue wait, scheduler delay, thread pool wait, or request preparation time.

```mermaid
flowchart TD
    A[Receive request] --> B[Validate order]
    B --> C[Read inventory]
    B --> D[Calculate price]
    C --> E[Wait for both results]
    D --> E
    E --> F[Authorize payment]
    F --> G[Return response]
```

If the timeline shows two downstream spans running in parallel, total request time is usually governed by the branch that finishes later, plus any pre/post processing. That is why individual span durations cannot be added directly to get overall latency.

## 6. Finding Latency Contributors and the Critical Path

When a request is slow, the goal is to find the chain of operations that determines when the request can finish. The critical path is the chain of dependent work whose latency dictates the completion time. It is not simply the span with the largest duration, nor is it the sum of durations of all spans.

For example, two calls to inventory and pricing run in parallel for 300 ms and 100 ms. If payment only starts after both complete, inventory is the branch governing when the next step begins. If payment takes 500 ms afterward, the critical path runs through inventory and then payment. A 200 ms database span inside payment is not added on top of the payment duration because it already falls within that time interval.

Analysis workflow:

1. Determine the overall latency of the root span.
2. Find child spans with large durations whose time intervals lie on the dependency path to request completion.
3. Check which spans start late because they must wait on an earlier operation.
4. Inspect parallel branches and identify the branch that finishes last.
5. Open long spans to determine whether time was spent on network, database, queue, or application processing via attributes/events/logs.
6. Compare multiple traces of the same operation to distinguish a recurring bottleneck from an outlier request.

Jaeger displays the spans and timings; the analyst must infer the critical path based on application dependencies and semantics. A long span may lie off the critical path if that work runs in parallel and completes before another branch.

## 7. Using Attributes, Events, and Status to Explain Span Bars

Bar length indicates duration, not root cause. You need to open the span details and examine metadata:

- HTTP method, route, response status, and normalized URL.
- Database system, operation, query summary, or permitted safe attributes.
- Messaging destination, consumer group, and message processing metadata.
- `service.name`, `service.version`, environment, namespace, and Pod.
- Span status and error type.
- Events marking milestones inside the span, such as retry, timeout, or exception.

For example, a client span has a 650 ms duration and `ERROR` status. Attributes might show an HTTP response code of 504; an exception event might report a timeout calling upstream. Here, the timeline pinpoints the location and time interval, while attributes/events explain what happened.

Do not put tokens, passwords, sensitive request payloads, or personal data into spans just to explain the timeline. Use operation names, route templates, error types, and safe correlation IDs.

## 8. Clock Skew Can Make the Timeline Look Abnormal

Services typically run across multiple machines or container hosts. Span timestamps are generated using the system clock where instrumentation runs. If clocks drift between nodes, a child span may appear to start before its parent or end after its parent even though the actual call relationship was not like that.

Symptoms may include:

- A child span starts before the parent's timestamp.
- A child span appears to extend outside the parent span's interval.
- Two services show an illogical chronological order compared to logs or business events.
- Negative intervals or large offsets when comparing timestamps across hosts.

When suspecting clock skew:

1. Check time synchronization on nodes/VMs using NTP or the platform's sync mechanism.
2. Compare span timestamps with timestamped logs from the same host.
3. Identify which service and node generated the span via resource attributes.
4. Do not infer causal order solely from horizontal position if clocks might be skewed.
5. Fix time synchronization and collect a new trace to verify.

Clock skew does not alter the trace ID or parent span ID, but it can make the timeline misleading regarding relative order and timing across services.

## 9. Analyzing Asynchronous Spans and Message Queues

With synchronous HTTP/gRPC, the client usually waits for the server to respond, so spans nest cleanly in a parent-child tree. With a message queue, the producer sends a message and finishes; the consumer may process it later on a different worker.

In the asynchronous model:

- The producer span describes sending the message.
- The consumer span describes receiving and processing the message.
- Context may be propagated in message headers.
- The consumer may start a new span and link to the producer context using a span link.
- The time between producer and consumer may be broker queue wait time, though it can only be measured accurately if instrumentation records the appropriate timestamps.

Do not expect every consumer span to sit inside a producer span on the same tree. If producer and consumer belong to separate traces, a single trace's timeline will not display the full journey. Use trace links, correlation IDs, or queries on message metadata to connect the workflow.

## 10. Workflow for Reading a Timeline in Jaeger

When opening a trace in the Jaeger UI, you can follow this sequence:

1. **Identify the root span:** read its service, operation, total duration, and status.
2. **Observe the entire waterfall:** spot spans that run long, start late, and have overlapping intervals.
3. **Expand the span tree:** identify parent-child relationships, services, and span kinds.
4. **Find latency-dominating branches:** follow the dependencies and operations the request had to wait for.
5. **Open span details:** inspect attributes, events, status, and error information.
6. **Compare with other traces:** use the same service/operation and a similar time range to spot anomalies.
7. **Correlate with logs/metrics:** use trace ID, span ID, service, and timestamp to verify corresponding errors or trends.

Button names, tree collapse behavior, colors, and exact layout may vary across Jaeger UI versions. The analysis principle remains combining timestamps, duration, span relationships, and detailed metadata.

## 11. Example Investigation of a Slow Request

Suppose a dashboard shows `POST /orders` p95 latency jumped from 400 ms to 1.2 seconds. Open a representative trace in Jaeger:

- Root span `POST /orders` has a duration of 1,250 ms.
- The inventory call span takes 180 ms.
- The pricing calculation span takes 90 ms and runs in parallel with inventory.
- The payment call span starts after those two complete and takes 850 ms.
- Inside payment, there is a 600 ms database span.

The timeline suggests payment is the branch dominating latency. Because the database span sits inside the payment span's interval, do not add 600 ms on top of 850 ms. Open the payment and database span details to check connection wait, query duration, response codes, and events. If multiple traces show the same pattern, it may be a recurring bottleneck; if it is only one trace, check whether it was a retry or an isolated upstream incident.

After forming a hypothesis, compare p95/p99 metrics for payment and database, logs by trace ID, and traces before/after deployment. The timeline locates the slow segment; metrics show how widespread it is; logs provide specific event evidence.

## 12. Common Mistakes When Interpreting Gantt/Timelines

| Misreading | Why it is wrong | Correct interpretation |
|---|---|---|
| The longest span is always the root cause | That span might run in parallel and not govern completion time | Inspect dependencies and the critical path |
| Summing durations of all spans gives request latency | Parent spans cover child spans; spans can overlap | Use root duration and the actual timeline |
| Two overlapping bars imply a parent-child relationship | Time overlap does not automatically create causality | Check parent span ID and span links |
| A child starting before its parent means the app called out of order | Could be clock skew between hosts | Check time synchronization and context |
| A gap between two spans is always an error | Could be queue wait, uninstrumented processing, or application wait time | Check instrumentation, events, and logs |
| Red color alone explains the cause | Color is only a status indicator or UI convention | Open the span and read status, attributes, and events |
| Producer and consumer must appear on the same tree | Async flows may use span links and separate traces | Check message propagation and links |

## 13. Best Practices

- Start from the root span and total duration before drilling into child spans.
- Use start offset, duration, and parent-child relationships to read the timeline; do not rely solely on visual bar length.
- Separate sequential from parallel time; do not add durations of overlapping spans.
- Find the critical path based on dependencies and operations the request must wait for.
- Open attributes, events, and status to explain why a span is long or failed.
- Standardize `service.name`, `service.version`, routes, and resource attributes to compare traces across versions.
- Synchronize clocks across nodes; watch for clock skew when parent/child timestamps look abnormal.
- For asynchronous messaging, use propagation and span links according to proper semantics instead of forcing every relationship into parent-child.
- Compare multiple traces of the same operation and combine with metrics/logs to confirm bottlenecks.
- Do not put sensitive data into span attributes or events for investigation purposes.

## 14. Summary

Timelines and Gantt/waterfall charts place spans on a shared time axis. Horizontal position shows start offset, bar length represents duration, and the span tree and parent IDs show parent-child relationships. When reading them, distinguish sequential, parallel, nested operations, and wait gaps; never sum durations of overlapping spans to infer total latency.

To find the cause of a slow request, start from the root span, follow the branch dominating the critical path, open long spans to inspect attributes/events/status, and correlate with metrics and logs. Watch out for clock skew across hosts and asynchronous models using span links. In Jaeger v2, combining the timeline with span context turns the observation "the request is slow" into identifying the exact service and operation to investigate.
