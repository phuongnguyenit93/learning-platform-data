# Identifying Error Spans, Slow Calls, and Wait Gaps

## Learning Objectives

After this lesson, learners can:

- Explain the structure of a **trace**, **root span**, **child span**, parent/child relationships, span events, and links in a request traversing multiple services.
- Read key span properties: service, operation/name, kind, start time, duration, status, attributes, and exception events.
- Distinguish **error span**, **trace with errors**, **HTTP status code**, exception event, and UNSET status; never conclude a span succeeded merely because it lacks an ERROR flag.
- Identify slow calls using duration, span kind (client/server/internal), service, route, dependency, and appropriate thresholds.
- Distinguish **span duration** from **trace duration**, inclusive time from work not covered by child spans, and understand the role of the critical path.
- Read waterfalls to spot wait gaps, queue delays, network/dependency latency, uninstrumented code segments, and parallel spans.
- Write TraceQL to find error spans, slow spans, exception events, and relationships between calling services and failing dependencies.
- Use Grafana Explore/Tempo trace view, Search query builder, span filters, and critical path to investigate a specific trace.
- Link traces with Prometheus metrics and Loki logs while recognizing limitations from sampling, retention, instrumentation, permissions, and late-arriving data.
- Write evidence-based conclusions: which span failed/slowed down, whether it lies on the critical path, what might explain wait gaps, and what remains undetermined.

## 1. Traces Tell the Journey of a Request

In distributed systems, a single request may cross an API gateway, checkout service, payment service, database, and message broker. One isolated log line rarely reveals the entire dependency chain. **Distributed tracing** records units of work within a trace so operators can see where a request went, when each step started/ended, and whether errors occurred.

Example order creation request:

~~~text
Browser
  └── API Gateway
        └── Checkout service
              ├── Auth service
              ├── Inventory service
              └── Payment service
                    └── Payment database
~~~

A **trace** is typically identified by a Trace ID and consists of one or more **spans**. Each span represents an operation over a time interval. Spans connect via parent/child relationships or links; together they describe the path of a request or related asynchronous work.

<AsyncImage query="distributed tracing trace spans waterfall timeline parent child spans observability diagram" aspectRatio="16:9" width="100%" />

### 1.1. Components of a Span

| Component | Meaning | Example |
| --- | --- | --- |
| **Trace ID** | Identifies the trace across services | One order creation request |
| **Span ID** | Identifies an operation within the trace | Call to POST /charge |
| **Parent Span ID** | Direct parent span, if any | Checkout is parent of Payment client span |
| **Name** | Operation name | POST /api/checkout |
| **Start time** | When the span started | 13:00:00.100 |
| **Duration** | Time from span start to end | 850 ms |
| **Kind** | Role of the span | SERVER, CLIENT, INTERNAL, PRODUCER, CONSUMER |
| **Status** | Outcome per instrumentation | OK, ERROR, or UNSET |
| **Attributes** | Key/value properties of the span | HTTP method, route, status code |
| **Events** | Timestamped occurrences inside the span | exception, checkpoint |
| **Links** | Connections to other spans not necessarily parent/child | Producer trace linked to consumer work |

Grafana's trace view usually lets you select a span to inspect its attributes, events, links, and related metadata. **Resource attributes** describe the source emitting the span, such as service name, service version, host, or deployment environment; **span attributes** describe the specific operation.

### 1.2. Root Span and Child Spans

The root span is the origin span of a trace. It usually represents the incoming request or the operation initiating a workflow. Child spans describe instrumented sub-steps.

~~~text
Trace: checkout request
Root: HTTP POST /checkout (SERVER)
  ├── validate-cart (INTERNAL)
  ├── inventory.reserve (CLIENT)
  └── payment.authorize (CLIENT)
        └── SQL INSERT payment (CLIENT)
~~~

A trace does not necessarily involve only one service or one span kind. In asynchronous cases, work continuing on a consumer may be joined via **span links** rather than a simple parent/child tree. Do not force every relationship into a tree when the actual tracing model uses links.

## 2. Reading Waterfalls in Grafana

In Grafana Explore with a Tempo data source, opening a trace typically displays:

- A header with Trace ID, root/service, operation, and total duration.
- A span list or timeline arranged by parent/child hierarchy.
- Time bars for each span.
- Error status indicators, durations, and span kinds.
- Span details, attributes, events, and links when a row is selected.
- Filters by service, span name, status, duration, or tags.

UI names and layouts vary by Grafana version. Span/timing concepts must still be read according to the collected trace data.

### 2.1. Waterfall Example

Suppose a trace has a 900 ms root span:

| Span | Kind | Offset from Trace Start | Duration | Observation |
| --- | --- | ---: | ---: | --- |
| HTTP POST /checkout | SERVER | 0 ms | 900 ms | Root request |
| validate-cart | INTERNAL | 20 ms | 30 ms | Processing in checkout |
| inventory.reserve | CLIENT | 80 ms | 220 ms | Calls inventory |
| payment.authorize | CLIENT | 330 ms | 480 ms | Calls payment |
| SQL INSERT payment | CLIENT | 360 ms | 390 ms | Database call inside payment |
| build-response | INTERNAL | 820 ms | 40 ms | Finalizes response |

Timeline model:

~~~text
0 ms                                                               900 ms
Root checkout  [------------------------------------------------------]
validate          [--]
inventory             [--------]
payment                         [------------------]
SQL                               [---------------]
build-response                                                   [--]
~~~

Spans can overlap in time. SQL is a child of payment in this example, so SQL's 390 ms sits **inside** payment's 480 ms. Do not add 480 + 390 to conclude payment took 870 ms.

### 2.2. Span Duration and Trace Duration

Two quantities to distinguish:

- **Span duration:** the time of a single operation, measured from that span's start to end.
- **Trace duration:** the interval from the earliest start to the latest end across spans in the trace, usually representing observed end-to-end time.

In TraceQL:

- `duration` is an alias for **span:duration**.
- `span:duration` measures one span.
- `trace:duration` measures the whole trace, based on the interval spanning its spans.

Examples:

~~~traceql
{ duration > 500ms }
~~~

The query finds spans with duration greater than 500 ms.

~~~traceql
{ trace:duration > 2s }
~~~

The query finds traces with a total timespan greater than 2 seconds. Do not use these two queries interchangeably: a trace can be long because of many sequential spans even if no individual span lasts 2 seconds; conversely, a long span may belong to a trace whose duration is roughly equal to that span.

### 2.3. Parent Duration Is Not the Sum of Child Durations

A parent span often encloses multiple child spans. Children can:

- Run sequentially.
- Run in parallel.
- Partially overlap.
- Be uninstrumented.
- Live in an async flow connected by span links.

Therefore:

~~~text
Parent duration ≠ sum of durations of all child spans
~~~

With parallel children, their combined duration can exceed the parent's duration. With sequential children, their combined duration can be smaller than the parent's because of uninstrumented processing, scheduling, serialization, queue waiting, or other gaps. Always read the waterfall and real relationships rather than computing self-time by simple subtraction when children overlap or spans are missing.

## 3. Identifying Error Spans

A span can carry a **status** and attributes describing its outcome. In OpenTelemetry, common statuses include:

- **UNSET:** instrumentation did not set an explicit status.
- **OK:** operation explicitly marked successful.
- **ERROR:** operation marked as failed.

UNSET **is not synonymous with OK**. Many instrumentations only set ERROR on failure, leaving status as UNSET in normal cases. Libraries or pipelines may also fail to record status as expected.

### 3.1. ERROR Status

In TraceQL, you can search for spans with error status:

~~~traceql
{ status = error }
~~~

Filter errors for a single service:

~~~traceql
{ resource.service.name = "checkout" && status = error }
~~~

In TraceQL, queries select matching spans within traces and return the related spanset/trace. When opening a trace, check which span actually matched the condition and its relationship to the root span.

### 3.2. HTTP Status Code

Spans may include an HTTP status code attribute. Attribute names depend on semantic conventions and instrumentation version:

- Older conventions typically used `http.status_code`.
- Newer conventions may use `http.response.status_code`.

Example with the older attribute:

~~~traceql
{ span.http.status_code >= 500 }
~~~

Example with the newer convention:

~~~traceql
{ span.http.response.status_code >= 500 }
~~~

Do not assume every trace has both fields. Check span details or TraceQL editor autocomplete to confirm the actual field name. HTTP 4xx may be an error from the user's perspective without necessarily being a server error; understand the endpoint's semantics.

### 3.3. Exception Events

OpenTelemetry can record exceptions as a **span event**, with attributes such as:

- `exception.type`.
- `exception.message`.
- `exception.stacktrace`.

In TraceQL, the `event` scope queries event attributes:

~~~traceql
{ event.exception.message != nil }
~~~

Find exceptions by type:

~~~traceql
{ event.exception.type = "TimeoutException" }
~~~

Find spans marked error that also have an exception message:

~~~traceql
{ status = error && event.exception.message != "" }
~~~

Exception events and span status are two separate facets. Instrumentation may record an exception event yet forget to set span status ERROR; conversely, a span may have status ERROR without an exception event. Check both.

### 3.4. Status and HTTP Response Do Not Always Match

A client span may report an error due to timeout while the server span never received the request. A server span may return HTTP 500 while the client span closed early. A failed child span may be retried successfully so the root span ends up marked OK.

Therefore, do not rely on a single status field. Cross-check:

1. Span kind: SERVER, CLIENT, INTERNAL, PRODUCER, or CONSUMER.
2. Span status: ERROR/OK/UNSET.
3. HTTP/RPC status code if present.
4. Exception events and messages.
5. Parent/root status.
6. Any retry or fallback spans within the same trace.

## 4. Identifying Slow Calls

A **slow call** is an operation whose span duration is high compared to targets, baselines, or the normal distribution of that specific operation. There is no single threshold across all systems.

A 400 ms span may be normal for a batch job yet very slow for a cache read that typically takes 2 ms. Compare within the same service, operation, span kind, and workload.

### 4.1. Finding Spans Exceeding a Threshold

TraceQL can filter spans by duration:

~~~traceql
{ duration > 500ms }
~~~

Find slow calls in checkout:

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

Find a specific operation:

~~~traceql
{ span.http.url = "/api/checkout" && duration > 2s }
~~~

Route/URL attribute names depend on instrumentation. If instrumentation uses `span.http.route` or another field, substitute the recorded attribute. Duration is the duration of the **selected span**, not total request time by default.

### 4.2. Choosing Thresholds Based on Baselines

You can start with quantiles:

- p50: typical experience.
- p90/p95: region slower than most requests.
- p99: slow tail, helpful when investigating tail latency.

A span duration over 500 ms does not automatically violate an SLO. You need to know the operation's deadline, timeout, or latency objective; compare by endpoint and equivalent load.

### 4.3. Do Not Look Only at the Mean

Suppose latencies of 100 requests are:

~~~text
95 requests: 100 ms
4 requests:  250 ms
1 request:   5 s
~~~

The mean is roughly 149 ms, whereas p99 can reflect the 5-second request. A dashboard showing only the mean can hide tail latency.

Trace search helps open individual traces; to track percentiles at scale, use latency/histogram metrics produced by instrumentation or suitable span metrics pipelines. Never compute system-wide p95 by averaging the p95 values of individual traces or pods.

## 5. Is a Slow Span the Cause of a Slow Request?

Not every span with a large duration extends end-to-end latency.

A child span may run in parallel with another child. If it finishes before the critical path completes, reducing its duration might not make the request any faster.

### 5.1. Critical Path

The **critical path** is the longest chain of dependent work determining the trace's end-to-end completion time. Grafana trace view can highlight spans on the critical path depending on version capabilities.

Example:

~~~text
Root checkout: 900 ms
  ├── cache lookup: 80 ms ─────────┐
  ├── inventory call: 250 ms ──────┤ running in parallel
  └── payment call: 700 ms ────────┘
       └── database: 500 ms
~~~

If inventory finishes after 250 ms while payment lasts 700 ms, payment likely sits on the critical path. Optimizing inventory from 250 ms to 100 ms may **not reduce** total request time if payment still dominates.

### 5.2. Using Critical Path to Prioritize

In Grafana, trace view may highlight the critical path segment on duration bars or provide a **Show critical path only** filter. UI and highlight algorithms vary by version.

When using it:

1. Identify the root span and trace duration.
2. Inspect spans highlighted on the critical path.
3. Check duration, kind, service, and parent/child.
4. Compare with spans that are slow yet off the critical path.
5. Cross-check multiple similar traces before deciding where to optimize.

Critical path helps prioritize investigation, though it does not automatically pinpoint root cause. A slow span on the critical path could stem from a dependency, queue, CPU scheduling, network, lock contention, or external waiting.

## 6. Identifying Wait Gaps in the Waterfall

A **wait gap (wait/gap)** is an interval where the trace timeline shows a parent operation open with no child span explaining that time segment, or a gap between two operations. It is a **signal to investigate**, not a span type automatically recorded.

Example:

~~~text
Root checkout: 900 ms
  validate-cart:       0–40 ms
  inventory.reserve:  80–250 ms
  payment.authorize: 400–700 ms
  build-response:    820–860 ms

Intervals lacking explicit child spans:
  40–80 ms
  250–400 ms
  700–820 ms
  860–900 ms
~~~

These gaps may represent:

- Uninstrumented internal code.
- Waiting on a connection pool, thread pool, or lock.
- Scheduling/GC pauses.
- Waiting on a queue or message broker.
- Network/setup/serialization outside child spans.
- An async operation connected via links or a separate trace.
- Missing instrumentation or sampled/dropped spans.

### 6.1. A Gap Does Not Prove Threads Were Idle

A 900 ms parent span containing only a 700 ms child span does not mean the thread "slept" for 200 ms. Code executing inside the parent may not create child spans, overlapping work may exist, or spans may not have been completely collected.

Do not calculate:

~~~text
Parent duration - sum of child durations = exact wait time
~~~

because children can overlap and spans may not cover every activity.

### 6.2. Distinguishing Queue Wait from Dependency Wait

If a trace has a PRODUCER span sending a message and a CONSUMER span processing it later, the delay between the two spans may relate to queue delay. Still, verify:

- Is there an enqueue/publish timestamp event?
- Does the consumer span have a real start time?
- Is there a link connecting producer and consumer?
- Are the clocks of both services synchronized?
- Was there retry/redelivery time?

A gap between producer and consumer can reflect queue wait, yet it could also be scheduling, batching, delivery retries, or clock skew.

### 6.3. Async Links Are Not Parent-Child

In asynchronous processing, a consumer span may carry a **link** to the producer span instead of a direct parent ID. Trace view may render these relationships depending on UI/version. If looking only at the parent-child tree, an investigator may overlook related work sitting in a separate trace.

During investigation, inspect the Links section in span details and open linked traces/spans if authorized.

## 7. Distinguishing Span Kinds: SERVER, CLIENT, INTERNAL, PRODUCER, CONSUMER

Span kind clarifies what role an operation plays in communication.

| Kind | General Meaning | Example |
| --- | --- | --- |
| **SERVER** | Receives and processes requests from external callers or other services | HTTP POST /checkout |
| **CLIENT** | Calls a dependency or remote service | Checkout calling Payment API |
| **INTERNAL** | Internal work inside a process | validate-cart |
| **PRODUCER** | Emits a message/event | Publish order-created |
| **CONSUMER** | Receives/processes a message/event | Worker processing order-created |

An HTTP request can have a client span on the calling service and a server span on the receiving service. Both describe two sides of a single call; **do not sum their durations** to infer network time, as they largely span the same interval and clocks/propagation may differ.

### 7.1. Finding Slow Client Calls

TraceQL:

~~~traceql
{ span:kind = client && duration > 300ms }
~~~

Find slow client spans in checkout:

~~~traceql
{ resource.service.name = "checkout" && span:kind = client && duration > 300ms }
~~~

To learn which dependency was called, inspect the span name, server/resource attributes, peer/service attributes, and actual instrumented tags. Do not assume every trace includes `peer.service` or shares one convention.

### 7.2. Finding Slow Consumer Processing

~~~traceql
{ span:kind = consumer && duration > 1s }
~~~

A long consumer span may stem from CPU processing, dependency calls, lock waits, or I/O operations. Inspect child spans/events/attributes before assigning a cause.

## 8. Identifying Errors from Multiple Signals

A span can be flagged as an error via ERROR status, HTTP 5xx, RPC status, or exception events. These signals may diverge if instrumentation is incomplete.

### 8.1. Error Cross-Reference Table

| Signal | What It Can Tell You | What Cannot Be Concluded Immediately |
| --- | --- | --- |
| Span status ERROR | Instrumentation marked the operation as failed | The whole request definitely failed |
| HTTP 500 on server span | Endpoint returned HTTP 500 | The client received that exact response |
| HTTP 504 on client span | Client recorded gateway timeout | The origin dependency definitely errored |
| Exception event | An exception was recorded in the span | Span status is always ERROR |
| Span status UNSET | No explicit status recorded | The operation definitely succeeded |
| Child span error, root span OK | A child operation failed, though final request may have retried/fallen back successfully | The trace has no issues at all |
| Root span ERROR | Root operation was marked failed | The first failing service has been identified |

### 8.2. Retries Can Make a Trace Have Both Errors and Success

~~~text
checkout root: OK
  ├── payment attempt 1: ERROR (timeout)
  ├── payment attempt 2: ERROR (timeout)
  └── payment attempt 3: OK
~~~

The final request may succeed yet be slow and put load on dependencies. Searching only for ERROR root spans can miss this trace. Searching for ERROR child spans and high duration reveals retries/fallbacks.

### 8.3. HTTP 4xx and 5xx

HTTP 4xx can reflect bad input or valid business rejections; not every 4xx is a server fault. HTTP 5xx usually indicates a server-side failure, yet you still must distinguish where the response originated.

For gRPC, status codes live in corresponding semantic attributes, such as `rpc.grpc.status_code` in some instrumentations. Names and data types must be verified against real spans.

### 8.4. Client and Server Errors Can Differ

A client span timeout may be ERROR while the server span:

- Does not exist because the request never reached the server.
- Started yet finished after the client timed out.
- Returned 200 but the response arrived too late.
- Was not recorded due to missing server instrumentation.

Never use one side of a call to draw conclusions about the entire communication path.

## 9. TraceQL: Querying Error, Slow, and Exception Spans

TraceQL is Tempo's trace query language. Queries use spanset expressions and can combine filters, structural relationships, and pipeline aggregations.

### 9.1. Finding All Error Spans

~~~traceql
{ status = error }
~~~

Find error spans in checkout:

~~~traceql
{ resource.service.name = "checkout" && status = error }
~~~

### 9.2. Finding Spans with HTTP 5xx Status

~~~traceql
{ span.http.status_code >= 500 }
~~~

Or if instrumentation uses the newer convention:

~~~traceql
{ span.http.response.status_code >= 500 }
~~~

The attribute must exist in the trace. Use autocomplete/Search query builder to discover actual names and scopes; attribute names are case-sensitive.

### 9.3. Finding Large Span Durations

~~~traceql
{ duration > 1s }
~~~

Find spans longer than 500 ms for a route:

~~~traceql
{ span.http.url = "/api/checkout" && duration > 500ms }
~~~

If instrumentation uses `span.http.route` instead of `span.http.url`, substitute the recorded attribute. Duration is the duration of the **selected span**, not total request time by default.

### 9.4. Finding Traces with Long End-to-End Duration

~~~traceql
{ trace:duration > 2s }
~~~

This trace-level intrinsic differs from span `duration`. If latency percentiles differ from expectations, check whether the query uses span duration or trace duration.

### 9.5. Finding Exception Events

~~~traceql
{ event.exception.message != nil }
~~~

Find exception type:

~~~traceql
{ event.exception.type = "TimeoutException" }
~~~

### 9.6. Combining Error and Duration

~~~traceql
{ resource.service.name = "payment" && status = error && duration > 500ms }
~~~

This query narrows down payment spans that are both failing and slow. If no results appear, relax conditions step by step to see which condition filters out the data.

### 9.7. Finding Frontend Calling a Failing Database

~~~traceql
{ resource.service.name = "frontend" } >> { resource.service.name = "database" && status = error }
~~~

The descendant operator `>>` finds traces with a frontend span and a database descendant span satisfying the error condition. The relationship must exist in trace structure; if propagation or instrumentation is missing, the query may fail to find it even if the request actually called the dependency.

## 10. Finding Wait Gaps and Missing Spans

There is no generic TraceQL query that proves "this is how long the thread waited." TraceQL finds spans and relationships/attributes; **gaps on the waterfall are evidence needing explanation**, not an instrumented wait-time metric.

### 10.1. Starting from a Long Parent Span

~~~traceql
{ resource.service.name = "checkout" && duration > 1s }
~~~

Open the trace, select the long root/server span, and inspect:

- Where child spans start/end.
- Whether children overlap or run sequentially.
- Whether the parent has events inside those gaps.
- Whether span attributes indicate queue, retry, lock, or dependency metadata.
- Whether links point to spans in other traces.

### 10.2. Wait Gaps Between Children

~~~text
Parent: 0 ms ------------------------------------------ 900 ms
Child A: 50 ms ---- 150 ms
                    <--- gap --->
Child B:                         400 ms ----- 700 ms
~~~

The 150–400 ms interval has no child span in this example. It could be:

- Uninstrumented internal code.
- Waiting for a resource before calling the next child.
- An event/operation that did not emit a span.
- Work executed on another thread or in another trace.
- Spans missing due to instrumentation/sampling.

To pinpoint it, add attributes/events/logs/metrics or instrument internal steps. Do not label a gap as queue wait without evidence.

### 10.3. Queue Wait

For producer/consumer:

~~~text
Producer span: publish message
       │
       └── link/message context
               [queue wait]
                       │
                       ▼
                 Consumer span: process message
~~~

If publish/enqueue timestamps and consumer start exist, queue delay can be estimated when clocks and timestamp semantics align. With only producer and consumer spans, the time gap may also include scheduling, batching, delivery retries, or clock skew.

### 10.4. Lock or Connection Pool Wait

A parent operation may run long while the child DB call starts late. Separate instrumentation may be needed for:

- Time to acquire a connection from the pool.
- Time waiting on a semaphore/lock.
- Executor queue wait.
- Scheduling time before the handler starts.

Without spans/events/metrics measuring these intervals, the waterfall only tells you **there is unexplained time**, not the exact mechanism.

## 11. Span Events and Links Provide Additional Context

### 11.1. Events

Span events are records attached to a span's lifecycle, carrying a timestamp, name, and attributes. Example:

~~~text
Span: payment.authorize (480 ms)
  event: retry scheduled          +120 ms
  event: exception               +280 ms
  event: fallback selected        +410 ms
~~~

Events reveal timeline milestones inside a span without creating a child span for every checkpoint. To query event attributes in TraceQL, use the `event` scope, for example:

~~~traceql
{ event.name = "exception" }
~~~

Event names depend on instrumentation; do not assume every exception carries the name `exception` if the pipeline normalizes differently.

### 11.2. Links

Links express relationships between spans not sitting directly inside the same parent-child tree. They are useful for:

- Message producer → consumer.
- Fan-out/fan-in jobs.
- Batch processing.
- Work originating from one request yet running in a separate trace.

When opening span details, check links and related Trace IDs/Span IDs if displayed. A child absent under the root may result from a link/async model rather than lost instrumentation.

### 11.3. Exception Events Do Not Replace Full Stack Traces

`exception.type`, `exception.message`, and `exception.stacktrace` attributes may be omitted or truncated by policy. Check corresponding logs in Loki when detailed stack traces are needed; use real trace IDs/request IDs for correlation, never fabricated values.

## 12. Waterfall Analysis Using a Checkout Scenario

**Hypothetical context:** Dashboard reports checkout p95 latency rising. A sample trace has:

| Span | Service | Kind | Duration | Status |
| --- | --- | --- | ---: | --- |
| POST /checkout | checkout | SERVER | 1,800 ms | OK |
| validate-cart | checkout | INTERNAL | 40 ms | OK |
| reserve-stock | inventory | CLIENT | 150 ms | OK |
| authorize-payment | payment | CLIENT | 1,400 ms | ERROR |
| SQL SELECT payment | payment-db | CLIENT | 1,250 ms | OK |
| build-response | checkout | INTERNAL | 60 ms | OK |

This trace has an OK root status yet an ERROR payment child span. The request may have fallen back or retried successfully after the failed call; inspect other spans and the final response.

### 12.1. Questions to Ask Before Concluding

1. Does the 1,800 ms root duration represent the end-to-end request?
2. Is the 1,400 ms payment client span on the critical path?
3. Is the 1,250 ms SQL span a child of payment or an independent call?
4. Was the payment span ERROR due to timeout, HTTP status, or an exception event?
5. Is the root OK because of retry/fallback or because status was not propagated?
6. Are there wait gaps before payment starts or after the DB completes?

### 12.2. TraceQL Cross-Check

Find error spans:

~~~traceql
{ resource.service.name = "payment" && status = error }
~~~

Find spans longer than one second:

~~~traceql
{ resource.service.name = "payment" && duration > 1s }
~~~

Find traces with checkout as root service and total duration over one second:

~~~traceql
{ trace:rootService = "checkout" && trace:duration > 1s }
~~~

Root service name must exist in the trace and match recorded resource metadata. If the query returns no results, check the data source, time range, attribute names, and permissions.

### 12.3. Opening Logs and Metrics

Prometheus may show payment's rate/latency increasing in the same window. For instance, if the system has an HTTP counter with corresponding labels:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      service="payment",
      status=~"5.."
    }[5m]
  )
)
~~~

This query shows HTTP 5xx rate by service at evaluation steps; it does not answer why payment is slow. Loki may supply timeout/connection pool messages:

~~~logql
{service_name="payment",environment="production"} |= "timeout"
~~~

If logs contain trace IDs, use appropriate links or queries to open matching traces. Metric names, labels, and log stream labels above are illustrative only; verify against the real schema. Only then form hypotheses such as slow DB, exhausted pool, or dependency timeout.

**One sample trace is not enough to prove every request fails the same way.** Pull additional representative traces, including both successful and failed requests, before identifying a common cause.

## 13. Searching in Grafana Explore with Tempo

In Grafana Explore:

1. Select the **Tempo data source** for the right environment/tenant.
2. Choose **Search/TraceQL** mode or query builder matching your version.
3. Set the time range covering the incident.
4. Start with service/status/duration filters.
5. Run the query and inspect matching traces/spans.
6. Open a trace and examine waterfall, root, children, events, and links.
7. Add conditions gradually; if no results return, widen the query to find the wrong condition.

### 13.1. Search Query Builder and TraceQL Editor

**Search query builder** helps with common filters like service name, span name, status, duration, and tags. **TraceQL editor** fits combined conditions, descendant/ancestor relationships, and more complex pipeline expressions.

Example query builder output:

~~~traceql
{ resource.service.name = "frontend" && status = error }
~~~

When switching to the editor, verify attribute scopes. `resource.service.name` is a resource attribute; `span.http.status_code` is a span attribute; `status` is the span's intrinsic status.

### 13.2. Filtering Spans Inside Trace View

After opening a trace, Grafana may let you filter by:

- Service name.
- Span name.
- Status.
- Duration.
- Tags/attributes.
- Critical path, if supported by your version.

Span filters alter **which spans are displayed/emphasized** in trace view. They do not mean other spans were deleted from the trace stored in Tempo.

### 13.3. If the Query Returns No Results

Try in order:

1. Widen the time range.
2. Confirm Tempo data source/tenant.
3. Check service name spelling and case sensitivity.
4. Remove duration/status conditions and add them back one by one.
5. Use autocomplete or Search builder to inspect real attribute keys/values.
6. Check TraceQL syntax, braces, and scope.
7. Check sampling, retention, ingestion, and permissions.

Do not conclude a service emits no traces simply because a query used a wrong attribute name or too narrow a time range.

## 14. Common Mistakes When Reading Span Duration

### 14.1. Summing Parent and Child

If the parent is 900 ms, child DB is 600 ms, and child payment is 200 ms inside the parent, summing 900 + 600 + 200 into 1,700 ms double-counts time. For end-to-end latency, inspect the appropriate trace duration/root span.

### 14.2. Summing Parallel Spans

Two child spans running concurrently, each taking 500 ms, may occupy only 500 ms on the timeline. Summing them to 1 second does not reflect user wait time.

### 14.3. Comparing Different Span Kinds

Comparing a 300 ms INTERNAL span with a 300 ms CLIENT span does not by itself show which operation is abnormal. CLIENT can include network and remote processing; INTERNAL may be CPU/local work. Compare within matching span name/kind and baselines.

### 14.4. Long Span Off the Critical Path

A background child running in parallel may last longer than other spans yet finish before the root completes. Reducing its duration might not improve user latency.

### 14.5. Clock Skew

Span timestamps across services can be affected by skewed clocks. Trace context propagates Trace ID/Span ID without automatically synchronizing machine clocks. When timelines show illogical ordering, check clock synchronization and instrumentation timestamps before concluding a call started before being invoked.

### 14.6. Partial Traces and Missing Spans

A trace missing spans can result from:

- An uninstrumented service or missing context propagation.
- Collector/exporter errors or queued/dropped spans.
- Sampling keeping only a fraction of traces.
- Late-arriving or lost spans.
- Retention/tenant/query limits.
- Instrumentation creating spans in another trace or using links.

An incomplete waterfall can make a wait gap look longer than reality. Check the telemetry pipeline and compare with logs/metrics.

## 15. Sampling, Retention, and Representativeness

Distributed tracing typically uses sampling to control span volume. Depending on head/tail sampling policies, a trace may be kept or dropped by probability/conditions. Therefore:

- The number of traces found is not necessarily the total number of requests.
- Certain request/error types may be dropped by sampling if policies do not prioritize them.
- Tail sampling can retain traces based on status/duration if supported and properly configured in the pipeline.
- Retention bounds how far back you can query.
- Search limits and backend performance can cap returned results.

When using traces to analyze p95/p99, verify the sampling strategy and percentile source. Never infer overall percentiles from a limited or biased trace search set.

### 15.1. TraceQL Search Count Is Not Request Count

TraceQL returns spansets and traces matching conditions. One trace has multiple spans; a query may select multiple spans from one trace. If you need trace counts, use the right mode/aggregation and check query semantics. Do not count displayed rows and call it total requests.

### 15.2. Metrics from Traces

Tempo supports TraceQL metrics in compatible versions/backends; metrics-generator/span metrics pipelines can also derive metrics from spans. Distinguish:

- Queries finding specific traces.
- Metrics derived from span sets.
- Directly instrumented HTTP request metrics.

Each source has different sampling, retention, aggregation, and semantics. Confirm the pipeline is enabled and the metric actually exists before using it in dashboards.

## 16. Linking Traces with Logs and Metrics

A trace is most useful when you can pivot to logs and metrics for the same service/time range.

### 16.1. Trace to Logs

Grafana can support linking from spans/traces to logs via data source configuration, derived fields, or data links depending on version. A typical setup needs:

- Trace ID logged in a log field, e.g., `trace_id`.
- The right Loki data source.
- Derived field or link mapping with the right regex/field.
- Target URL/query preserving trace ID and necessary time range.

Example JSON log:

~~~json
{
  "timestamp": "2026-12-08T13:00:00.100Z",
  "level": "ERROR",
  "service": "payment",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "message": "authorization timed out"
}
~~~

The Trace ID must be a real ID propagated by instrumentation. Do not hardcode sample IDs into production links.

### 16.2. Metrics to Traces via Exemplars

Prometheus histograms or suitable metrics can carry exemplars containing trace IDs when instrumentation, exporters, backends, and Grafana are configured. Selecting a point on the graph lets the exemplar open the matching trace.

Exemplars are sample links; not every metric point has a trace ID and not every request is sampled. Do not assume a missing exemplar means no trace exists.

### 16.3. Preserving Time and Service Context

When pivoting from metrics to logs/traces, pass:

- The time range or a window around the selected timestamp.
- Service, environment, cluster/namespace if available.
- Real Trace ID or span ID when available.
- Target data source/tenant.

Never broaden links to an entire tenant simply because a query failed to preserve source variables. User permissions must be enforced at dashboard/data source/backend layers.

## 17. Dashboards Monitoring Error Spans and Slow Calls

A trace-oriented dashboard should start from aggregate signals and drill down into specific traces.

### 17.1. Suggested Layout

~~~text
Trace health – Production
  Environment | Service | Cluster | Time range

  [Request rate] [Error rate] [p95 latency] [Trace ingestion health]

  [Error spans by service]
  [Slow traces / trace duration distribution]

  [Selected traces]
  [Links to Loki logs and Prometheus metrics]
~~~

Panels can use metrics generated by instrumentation/span metrics or backend metrics. If only TraceQL search is used, state clearly that results show **traces found by query**, not all requests.

### 17.2. Distinguishing Span Duration and Trace Duration on Panels

Use specific titles:

- "Span duration > 500 ms" for calls/operations.
- "Trace duration > 2 s" for end-to-end traces.
- "Error spans by service" for queried error span counts.
- "Sampled traces found" when counting sampled search results.

Avoid generic titles like "Latency" if viewers cannot tell whether it shows span or trace duration.

### 17.3. Do Not Turn a Trace Search into a Global Alert

TraceQL search serves investigation. For continuous operational alerting, you usually need metrics with proper semantics and coverage, along with alert rules having clear thresholds/windows. TraceQL metrics or span metrics can fit when the pipeline is designed for it, though limits, latency, and sampling must be verified.

## 18. Investigation Workflow for an Error/Slow Trace

1. Start from an alert or metrics dashboard: service, route, time range, and impact.
2. Open Explore with the right Tempo data source/tenant.
3. Find traces in the time range, filtering by service and status/duration.
4. Pick a representative trace; record Trace ID and root service/name.
5. Read root span duration and trace duration.
6. Locate spans with ERROR status, HTTP/RPC status, and exception events.
7. Read span kind and service to distinguish client/server/internal calls.
8. Inspect waterfall and critical path if available.
9. Note slow spans on the critical path and slow spans off the critical path.
10. Spot gaps lacking child spans; treat them as areas needing instrumentation/cross-checking rather than immediately calling them queue wait.
11. Inspect span events, links, and relevant attributes.
12. Open Loki logs by trace ID/service/time range.
13. Cross-check Prometheus metrics for error rate/latency/traffic in the same window.
14. Compare additional successful and failing traces to test hypotheses.
15. Document conclusions, evidence, and remaining unknowns.

~~~mermaid
flowchart TD
    A["Prometheus: error rate / latency spike"] --> B["Select service, route, and time range"]
    B --> C["Tempo: find error or slow traces"]
    C --> D["Read root, child spans, and critical path"]
    D --> E["Loki: find logs by service and trace ID"]
    E --> F["Cross-check exceptions, events, and dependencies"]
    F --> G["Record evidence, hypotheses, and unknowns"]
~~~

### 18.1. Recording Template

~~~text
Trace ID:
Time range:
Environment / tenant:
Root service / operation:
Trace duration:
Root span status:

Notable span:
  Service:
  Span name:
  Kind:
  Duration:
  Status:
  HTTP/RPC code:
  Exception event:
  Parent / links:
  Critical path: YES / NO / UNKNOWN

Unexplained wait gap:
  Timeline interval:
  Parent span:
  Surrounding child spans:
  Hypothesis:
  Additional evidence needed:

Related metrics/logs:
Conclusion:
Limitations (sampling/partial trace/retention):
~~~

## 19. Real-World Scenario: Checkout Slow Because of Payment

**Hypothetical context:** checkout p95 jumped from 350 ms to 1.8 seconds. Metrics show rising payment dependency latency. Sample trace:

~~~text
POST /checkout (checkout SERVER)       1.8 s
  validate-cart (checkout INTERNAL)    40 ms
  reserve-stock (inventory CLIENT)     150 ms
  payment.authorize (payment CLIENT)   1.4 s ERROR
    SQL INSERT (payment-db CLIENT)     1.25 s
  build-response (checkout INTERNAL)  60 ms
~~~

### Step 1 — Confirm Trace Duration

The root/server span lasts 1.8 seconds. Do not add child durations to 1.8 seconds because SQL sits inside the payment span and operations can overlap.

### Step 2 — Find the Error Span

~~~traceql
{ resource.service.name = "payment" && status = error }
~~~

Open the payment span and inspect exception events/status codes. If the error is a timeout, determine whether the timeout occurred at the client or server.

### Step 3 — Identify Slow Calls

~~~traceql
{ resource.service.name = "payment" && duration > 1s }
~~~

Verify whether the SQL child span accounts for most of payment's duration and lies on the critical path. If so, DB warrants further investigation, though this alone does not prove DB is the root cause; connection pools or network on the payment side may be involved.

### Step 4 — Check Wait Gaps

If the payment span starts late after inventory, inspect the time between spans and parent events. Do not label that gap queue wait without queue instrumentation.

### Step 5 — Cross-Check Logs

Find logs with the same trace ID in Loki; look for timeout, retry, and connection pool messages. If logs have repeated entries, identify duplicates before counting errors.

### Step 6 — Compare Metrics and Multiple Traces

Cross-check latency histograms/RED metrics for payment and DB, error rate, and throughput. Open additional normal traces to contrast differences. If trace search reflects only a sample, note sampling explicitly.

**Evidence-based conclusion:** "This trace shows the payment client span lasting 1.4 seconds and marked ERROR; the SQL child span accounts for roughly 1.25 seconds and sits on the request processing path. Connection pools, DB, and network should be inspected further to identify root cause."

## 20. Common Mistakes When Reading Traces

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating span duration as trace duration | Misjudges end-to-end latency | Choose the right `duration` or `trace:duration` intrinsic |
| Summing parent and child durations | Double-counts time | Read waterfall/critical path |
| Averaging per-pod p95s | Wrong service percentile | Aggregate histograms/distributions properly |
| Treating UNSET as OK | Misses instrumentation lacking status | Check HTTP/RPC codes and events |
| Searching only root span ERROR | Misses child failures and retries | Search error spans across all services |
| Seeing HTTP 500 on client span and blaming a specific server | Confuses caller/receiver | Cross-check client/server spans and attributes |
| Long span off critical path | Wrong optimization priority | Check critical path and multiple traces |
| Calling a gap queue wait | Unsupported conclusion | Check events, links, queue metrics |
| Calculating self-time as parent minus sum of children | Wrong when spans overlap/are missing | Use timeline and instrumentation |
| Ignoring span kind | Confuses client/server duration | Read kind and peer/service attrs |
| Wrong TraceQL attribute scope | Empty query | Verify `resource.`, `span.`, `event.` |
| Using old HTTP attribute on new traces | No matches | Check `http.status_code` vs `http.response.status_code` |
| Assuming TraceQL regex is unanchored | Matches fewer than expected | Include `.*` when substring matching is needed |
| Counting found traces as request count | Wrong due to spans/sampling/limits | Use request metrics with proper semantics |
| Relying on one sample trace | Overbroad conclusion | Compare multiple successful/failed traces |
| Ignoring sampling/retention | Overlooks missing traces | Verify pipeline and sampling policy |
| Ignoring clock skew | Illogical timeline ordering | Check time synchronization |
| Using fake trace IDs in links | Drilldown breaks | Use real IDs from spans/logs/exemplars |
| Assuming missing child span means no call | Ignores uninstrumented/async work | Inspect links and pipeline instrumentation |
| Ignoring query time range/tenant | Query misses needed trace | Widen range and confirm data source |

## 21. Guided Lab Exercise

**Prerequisites:** Grafana with a Tempo data source and Explore permissions. Ideally traces from an OpenTelemetry-instrumented lab application. If no real traces are available yet, learners may read a sample trace provided in the learning environment while clearly marking parts unverified against the backend.

### Part A — Identify Trace Anatomy

1. Open Explore and choose the right Tempo data source.
2. Pick a trace with an HTTP root span.
3. Record Trace ID, root service/name, trace duration, and root span status.
4. Pick three child spans; record span ID, parent ID, kind, start, duration, and status.
5. Inspect resource attributes, span attributes, events, and links.
6. Identify which spans belong to the parent-child tree and which are connected via links.

### Part B — Find Error Spans

7. Run TraceQL:

   ~~~traceql
   { status = error }
   ~~~

8. Scope by service:

   ~~~traceql
   { resource.service.name = "checkout" && status = error }
   ~~~

9. Search HTTP 5xx using an attribute present in the data:

   ~~~traceql
   { span.http.status_code >= 500 }
   ~~~

10. If traces use the newer convention, try `span.http.response.status_code`.
11. Find exception events and compare against span status.
12. Inspect a trace with an ERROR child yet OK root; explain how retry/fallback can produce this pattern.

### Part C — Find Slow Calls

13. Run:

   ~~~traceql
   { duration > 500ms }
   ~~~

14. Run:

   ~~~traceql
   { trace:duration > 2s }
   ~~~

15. Compare results of the two queries and explain why they are not equivalent.
16. Filter client spans:

   ~~~traceql
   { span:kind = client && duration > 300ms }
   ~~~

17. Open a trace and identify which span sits on the critical path if supported by the UI.
18. Record a slow span off the critical path and explain why optimizing it may not reduce end-to-end latency.

### Part D — Wait Gaps and Async

19. Pick a long parent span with gaps between child spans.
20. Record start/end timestamps and spans before/after the gap.
21. State at least three hypotheses: uninstrumented code, resource wait, queue/scheduling, or missing spans.
22. Inspect events/links and attributes to test hypotheses.
23. If producer/consumer exist, locate links and compare publish time with consumer start.
24. Never write "queue wait" as a conclusion without evidence.

### Part E — Correlate Metrics and Logs

25. Use Prometheus to compare error rate/latency for the same service/time range.
26. Use Loki to find logs with the same trace ID if instrumented.
27. Open a trace from a log or exemplar if data source integration supports it.
28. Document explicitly that metrics, log lines, and traces can have different sampling/coverage.

### Acceptance Table

| Check | Required Evidence | Result |
| --- | --- | --- |
| Trace anatomy | Trace ID, root/child, parent/links identified | PASS / FAIL / NOT TESTED |
| Span status | ERROR/OK/UNSET distinguished | PASS / FAIL / NOT TESTED |
| HTTP/RPC status | Actual attribute name/scope verified | PASS / FAIL / NOT TESTED |
| Exception events | Events and status cross-checked | PASS / FAIL / NOT TESTED |
| Span duration | Duration queried per span | PASS / FAIL / NOT TESTED |
| Trace duration | `trace:duration` queried per trace | PASS / FAIL / NOT TESTED |
| Critical path | Slow spans on/off critical path distinguished | PASS / FAIL / NOT TESTED |
| Waiting gaps | Hypotheses recorded without exceeding evidence | PASS / FAIL / NOT TESTED |
| TraceQL | Valid syntax/scope with appropriate results | PASS / FAIL / NOT TESTED |
| Logs/metrics | Linked with matching service/time/trace ID | PASS / FAIL / NOT TESTED |
| Sampling/retention | Coverage limitations explicitly documented | PASS / FAIL / NOT TESTED |

## 22. Self-Assessment Questions

### Question 1

Trace duration is 2 seconds, yet no single span lasts longer than 800 ms. Is this a contradiction?

**Hint:** No. Multiple spans can run sequentially, creating a combined interval longer than any individual span.

### Question 2

A child span lasts 700 ms but sits off the critical path. Will optimizing it definitely make the request faster?

**Hint:** No. If the child runs in parallel and finishes before the critical path, reducing its duration may not change end-to-end latency.

### Question 3

Does span status UNSET mean success?

**Hint:** No. UNSET means status was not explicitly set; inspect codes, exception events, and instrumentation.

### Question 4

Root span is OK while a child span is ERROR. What could have happened?

**Hint:** A retry/fallback may have allowed the final request to succeed even though one attempt or dependency call failed.

### Question 5

Parent span is 900 ms, sum of child durations is 1,100 ms. Is that impossible?

**Hint:** No. Child spans can run in parallel or overlap; do not sum durations to infer trace time.

### Question 6

The waterfall has a 200 ms gap between two child spans. Can you conclude it is queue wait?

**Hint:** No. Queue attributes/events, producer-consumer links, or metrics are needed; the gap could also be uninstrumented code or scheduling.

### Question 7

How do TraceQL `{ duration > 1s }` and `{ trace:duration > 1s }` differ?

**Hint:** The first filters span duration; the second filters the overall timespan of the trace.

### Question 8

A query finds 50 traces. Can you conclude there were only 50 requests?

**Hint:** No. Sampling, retention, time range, search limits, and multi-span traces affect results.

## 23. Checklist Before Investigation Handover

- [ ] Selected the right Tempo data source, tenant, and time range.
- [ ] Recorded Trace ID, root service/name, and trace duration.
- [ ] Distinguished resource attributes from span attributes.
- [ ] Checked parent/child and span links.
- [ ] Read span kind to identify client/server/internal/producer/consumer.
- [ ] Distinguished ERROR, OK, UNSET, HTTP/RPC status, and exception events.
- [ ] Inspected both root span and child spans, including retries/fallbacks.
- [ ] Distinguished `duration`/`span:duration` from `trace:duration`.
- [ ] Compared span duration against the baseline for the same operation.
- [ ] Checked the critical path before prioritizing slow calls.
- [ ] Did not sum parent/child or parallel span durations to compute latency.
- [ ] Recorded gaps as hypotheses until wait/queue evidence is obtained.
- [ ] Checked events, links, and async relationships.
- [ ] Verified TraceQL attribute scope/field names against real traces.
- [ ] Distinguished old/new HTTP attribute conventions.
- [ ] Cross-checked Loki logs and Prometheus metrics where available.
- [ ] Used real Trace IDs and data links rather than hardcoded values.
- [ ] Documented sampling, retention, ingestion, and search limit constraints.
- [ ] Separated evidence, hypotheses, and next checks in conclusions.

## 24. References

- [Grafana: Traces in Explore](https://grafana.com/docs/grafana/latest/visualizations/explore/trace-integration/) — trace view, span details, events, links, critical path, and trace-to-logs.
- [Grafana: TraceQL query examples](https://grafana.com/docs/grafana/latest/datasources/tempo/query-editor/traceql-query-examples/) — querying error spans, slow spans, exceptions, and services.
- [Grafana Tempo: Construct TraceQL queries](https://grafana.com/docs/tempo/latest/traceql/construct-traceql-queries/) — scopes, intrinsics, span duration, and trace duration.
- [Grafana: Search traces using the query builder](https://grafana.com/docs/grafana/latest/datasources/tempo/query-editor/traceql-search/) — service, status, duration, and HTTP attribute filters.
- [Grafana: Span filters](https://grafana.com/docs/grafana/latest/datasources/tempo/span-filters/) — filtering spans in trace view and critical path.

Menu names, UI capabilities, attribute schemas, and syntax may vary by version. Prefer autocomplete/query builder and span details from your active Tempo data source.

## 25. Key Takeaways

**Trace duration describes the end-to-end journey; span duration describes the time of one operation.** An error span can sit beneath a root span that ultimately succeeds due to retries/fallbacks. A slow span does not necessarily slow down the request if it lies off the critical path. A gap between child spans is simply unexplained time; calling it queue wait, lock wait, or network delay requires events, links, metrics, or additional instrumentation.

When investigating with Grafana Tempo, read root/child spans, kind, status, attributes, events, and links; use TraceQL to find errors, durations, and inter-service relationships; then cross-check Prometheus metrics and Loki logs for the same trace ID/time range. Always record limits from sampling, retention, partial traces, and clock skew. **A waterfall is evidence of collected spans, not a perfect record of every activity in the system.**
