# Distinguishing Span Duration from Whole-Request Time

## 1. Goal: One Request Has Many Spans, Yet Only One End-to-End Wait Time

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners design Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources; using **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to analyze incidents. Within the **Trace Visualization** chapter, this lesson clarifies a critical distinction when reading a trace waterfall: **a span's duration describes one instrumented operation; whole-request time describes the observed end-to-end operation interval**.

A checkout request may traverse a gateway, the checkout application, the payment service, and a database. That request's trace contains multiple spans: one span receiving the HTTP request, one calling the payment service, one processing inside payment, and one querying the database. Each span has its own start/end timestamps. They can be **nested or run overlapping**, so summing the durations of all spans does not yield the time the user waited.

For example, a request takes **950 ms** from when the client starts sending until the client receives the response. Within that:
- The client span covers roughly 950 ms.
- The checkout server span processes in roughly 800 ms.
- DB, payment, and cache spans sit inside and may overlap in time.
- The sum of child span durations can exceed 800 ms due to fan-out/parallel calls or nested spans.

Looking at a 150 ms DB span and concluding the entire request took 150 ms overlooks the remaining time spent in queues, the application, network, other processing, and other dependencies.

After this lesson, you will be able to:
1. Define **span, trace, root span, parent/child span, and request**.
2. Compute a span's duration from start and end timestamps; distinguish elapsed time from CPU time.
3. Explain the trace/request envelope and why **you must not sum all span durations** to calculate end-to-end latency.
4. Distinguish **inclusive duration** and **self/exclusive time**, even when child spans run in parallel.
5. Compare **client spans, server spans, internal spans, and dependency spans** to pick the right measurement boundary.
6. Read waterfalls in Grafana Tempo, recognizing overlap, gaps, retries, and missing spans.
7. Understand the impact of **sampling, context propagation, async links, clock skew, and retention**.
8. Use TraceQL and Prometheus/Loki correlations to inspect slow requests without extrapolating a single trace to all traffic.

> **Scope:** Examples use OpenTelemetry-style spans and Grafana Tempo. Attribute names, span kinds, trace view UI, and how trace duration is displayed can vary by instrumentation, Grafana/Tempo version, and data source. Verify against real traces before using any value against an SLO.

## 2. Concepts: Request, Trace, and Span Are Not Synonymous

| Concept | Meaning | Checkout Example |
| --- | --- | --- |
| **Request** | One business/protocol call from a chosen perspective | `POST /checkout` from client |
| **Span** | One unit of work with start time, end time, context, and attributes | `checkout handler`, `SELECT orders`, `call payment` |
| **Trace** | Set of spans linked by trace context to describe a processing journey | Journey from client through checkout to payment/DB |
| **Root span** | Span at the root of the trace's parent-child tree; has no parent span in that tree | Client request or server request depending on instrumentation |
| **Parent span** | Span that directly spawns/frames another span | Checkout handler is parent of DB call |
| **Child span** | Span created within a parent's context | `SELECT orders` is child of handler |
| **Span link** | Connects a span to another span context without representing a parent-child relationship | Consumer span linked to message producer span |

A **request** may correspond to one trace, yet not every trace represents strictly one HTTP request:
- A trace may represent a multi-step workflow.
- A request may lack a complete trace due to sampling, propagation errors, or missing instrumentation.
- A trace may include spans from multiple services.
- An asynchronous activity may create a new trace/segment linked by span links.
- One service may generate multiple spans for one request, yet not every span is a request.

Therefore, before comparing durations, define **what is being measured**: an HTTP request, transaction, job, message, RPC call, or internal span.

## 3. How Is a Span's Duration Calculated?

A span typically has:
- `start_time`: start timestamp.
- `end_time`: end timestamp.
- `duration`: difference between the two timestamps in time units.

```text
span_duration = end_time - start_time
```

Example:

```text
start_time = 14:10:00.100
end_time   = 14:10:00.250
duration   = 150 ms
```

Duration typically represents **elapsed/wall-clock time** covered by the span's operation. It can include:
- CPU execution time.
- Thread/worker wait time.
- Network or database wait time.
- Lock, semaphore, queue, or dependency wait time.
- Scheduling delay between start and end.

Therefore, **span duration is not CPU time**. A 150 ms DB client span may consist mostly of waiting on the database/network rather than the application consuming 150 ms of CPU.

### 3.1. Span Duration Is Not the End Timestamp

If a span starts at 14:10:00.100 and ends at 14:10:00.250, then:
- Start time is 14:10:00.100.
- End time is 14:10:00.250.
- Duration is 150 ms.

Placing a marker at the end time does not mean the operation took 14:10:00.250. In a waterfall, the span bar's length shows duration; horizontal position shows relative timing within the trace.

### 3.2. Units Must Be Consistent

A Trace UI may display `150 ms`, `0.15 s`, or a compact format. When comparing against a Prometheus histogram:
- `http_request_duration_seconds` usually uses **seconds**.
- An attribute or log field may record `duration_ms` in **milliseconds**.
- Span timestamps are usually stored at high resolution; the UI chooses the display unit.

Do not compare `0.15` seconds with `150` milliseconds as if they were different values. Read the unit and field name before concluding.

## 4. Where Is Whole-Request Time Determined From?

For a complete trace having a root span that accurately represents the end-to-end operation of interest, **the root span's duration is usually the closest measure of that operation's timespan**.

For example:
- A client root span starts when the client initiates the request and ends when it receives the response.
- A server span starts when the server receives the request and ends when the server finishes sending/handling the response.
- The client span can be longer than the server span because it also covers network, gateway/queue, or client-side processing.

A trace viewer may also display the **trace envelope**—the interval from the earliest span start to the latest span end in the available trace data. In a trace with one complete root span enclosing all child spans, the envelope typically matches or sits close to root span duration. If the root span is missing or the trace is partial, the displayed envelope is only the span of **stored spans**, not a guarantee of total user wait time.

### 4.1. Trace Duration Is Not the Sum of Span Durations

When child spans are nested, parent duration already includes the time children spend running inside it. Adding both parent and children counts the same time multiple times.

```text
Do not use:
trace_duration = SUM(all_span_durations)

Instead determine:
request_duration = duration of the span representing the request
or
trace_envelope = latest_observed_end - earliest_observed_start
when describing the range of available spans.
```

**Pick the right root/boundary before reading duration.** Not all trace viewers or instrumentation share identical root span semantics; open span details and inspect parent, kind, and timestamps.

## 5. Example: 950 ms Client Request, 800 ms Server Processing

Suppose a checkout execution has timestamps relative to when the client started:

| Span | Kind | Start | End | Duration |
| --- | --- | ---: | ---: | ---: |
| Client `POST /checkout` | CLIENT, root | 0 ms | 950 ms | **950 ms** |
| Server `POST /checkout` | SERVER | 50 ms | 850 ms | **800 ms** |
| Checkout handler | INTERNAL | 60 ms | 830 ms | **770 ms** |
| Auth check | INTERNAL | 70 ms | 130 ms | 60 ms |
| DB query | CLIENT | 180 ms | 330 ms | 150 ms |
| Call payment | CLIENT | 360 ms | 780 ms | 420 ms |
| Payment handler | SERVER | 390 ms | 740 ms | 350 ms |
| Payment DB query | CLIENT | 450 ms | 650 ms | 200 ms |

Here:
- **Observed client end-to-end time:** 950 ms.
- **Checkout server time:** 800 ms.
- **Checkout handler time:** 770 ms.
- **Payment call time:** 420 ms.
- **Payment DB query time:** 200 ms.

Do not add 950 + 800 + 770 + 60 + 150 + 420 + 350 + 200 to get request time. Nested parent-child intervals would be counted multiple times.

### 5.1. Illustrative Timeline

```mermaid
flowchart LR
    C["Client root: 0–950 ms"] --> S["Checkout server: 50–850 ms"]
    S --> H["Handler: 60–830 ms"]
    H --> A["Auth: 70–130 ms"]
    H --> D["DB query: 180–330 ms"]
    H --> P["Payment client: 360–780 ms"]
    P --> PS["Payment server: 390–740 ms"]
    PS --> PD["Payment DB: 450–650 ms"]
```

The diagram shows the **parent-child structure**, while the table above supplies specific time intervals. Gaps between child spans are not necessarily "idle time"; they may be uninstrumented internal code, CPU work, scheduling, queue waiting, or other synchronous operations.

## 6. Inclusive Duration and Self/Exclusive Time

**Inclusive duration** of a span is the entire start-to-end interval of that span, including time spent by child spans executing within it.

**Self/exclusive time** attempts to describe the portion of a span's time not covered by direct child spans, according to the tool's calculation method. In a fully instrumented span tree where child intervals lie within the parent:

```text
self_time ≈ parent_span_interval
            - union(intervals_of_direct_child_spans)
```

The key point is using the **union of child intervals**, not blindly summing child durations when they run in parallel.

Example of an 800 ms parent handler:
- Child A runs from 100 to 400 ms: 300 ms.
- Child B runs from 250 to 550 ms: 300 ms.
- The two children overlap by 150 ms.
- The sum of child durations is 600 ms, yet the union of child intervals is only 450 ms long.
- The time outside the two child intervals is 800 − 450 = **350 ms**.

```text
parent inclusive duration = 800 ms
sum(child durations)       = 300 + 300 = 600 ms
union(child intervals)     = 450 ms
exclusive/self time        = 800 - 450 = 350 ms
```

Computing `800 − 600 = 200 ms` underestimates self time because the overlap was subtracted twice.

### 6.1. Self Time Does Not Automatically Equal CPU Time

The 350 ms outside child intervals may contain:
- Synchronous code that did not emit a child span.
- Waiting on threads, locks, or an event loop.
- CPU processing.
- Waiting on an uninstrumented dependency.
- Gaps caused by missing trace spans.

Thus, **self time is time unexplained by counted child spans**, not the number of milliseconds of CPU actually consumed by the process.

### 6.2. Parents and Children Do Not Always Nest Perfectly

In synchronous execution, a child usually starts and finishes inside its parent's interval. With async work, callbacks, message processing, or improper context propagation, a child can appear outside its parent's interval or be connected via a **span link** instead of parent-child. In those cases, do not mechanically apply the self-time formula; inspect trace structure and instrumentation semantics.

## 7. Client Spans and Server Spans: Choosing the Right Measurement Boundary

An HTTP call over the network can generate:
- A **CLIENT span** on the caller side.
- A **SERVER span** on the receiver side.

The CLIENT span covers how long the caller waited for the call to finish. The SERVER span covers how long the server processed the request within its instrumentation boundary.

```mermaid
sequenceDiagram
    participant C as Client service
    participant G as Gateway
    participant S as Checkout server
    C->>G: HTTP request
    Note over C: CLIENT span starts
    G->>S: Forward request
    Note over S: SERVER span starts on receipt
    S-->>G: Response
    Note over S: SERVER span ends
    G-->>C: Response
    Note over C: CLIENT span ends when caller gets response
```

Client duration can exceed server duration because of:
- Network/connection setup or gateway forwarding.
- Queueing before the server handler starts.
- Response transfer/streaming.
- Client-side retry logic.
- Client steps before/after the remote call.

### 7.1. Which Latency Metric Should Be Compared?

| Metric | Better Span to Compare | Condition |
| --- | --- | --- |
| Client-side request latency | CLIENT span | Same client operation, retry semantics, route, and boundary |
| Server HTTP request duration | SERVER span | Same receive/finish boundary and timeout handling |
| DB client latency | DB CLIENT span | Same operation and endpoint |
| End-to-end user journey | Client/root workflow span or RUM metric | Includes steps the user actually waits for |
| Gateway latency | Gateway SERVER/CLIENT span depending on probe | Must know whether gateway measures before or after upstream |

Do not compare a server p95 metric with a trace's client span duration and conclude the metrics are wrong. Both numbers can be accurate because **they measure two different segments**.

### 7.2. Root Span Depends on Instrumentation

A trace's root span can be a client span, server span, or workflow span. Without client instrumentation, the root may begin at the server; in that case, trace duration **does not include time before the server received the request**.

The label `root` only states position in the parent-child tree; it does not guarantee that the span represents the user's experience. Check `span.kind`, operation name, attributes, and where instrumentation starts/ends.

## 8. Async, Messaging, and Span Links

Not all work fits into one synchronous request chain. For example:
1. The API receives a payment request.
2. The API writes a message to a queue and returns a response.
3. A consumer picks up the message seconds later.
4. The consumer processes it and calls the database.
5. Another worker emits a completion event.

If the consumer span is created after the producer span has ended, representing it as a child running inside the request may violate semantics. A **span link** can associate the consumer with the producer/message context without forcing a parent-child relationship.

Therefore:
- API response time may reflect only **enqueue/accept** time, not payment completion time.
- Workflow duration from producer to consumer may exceed the HTTP request's trace root.
- If a trace is split into multiple traces/segments, links/context are needed to bridge the investigation.
- Do not sum consumer, worker, and API span durations into a single request latency unless the business definition specifies so.

**Clarify the question first:** are you measuring HTTP response, time spent waiting in the queue, consumer processing time, or the full business workflow?

## 9. Fan-Out, Parallel Calls, and Retries Make Total Span Duration Exceed Wall-Clock Time

One request can call three dependencies concurrently:
- Inventory: 300 ms.
- Pricing: 250 ms.
- Promotions: 400 ms.

If all three start nearly simultaneously, the parent's wait time may be around **400 ms** (plus overhead), not 950 ms. Summing child durations gives 950 ms, yet they ran in parallel.

Retries must also be distinguished:
- A client span covering the **entire retry operation** may last 900 ms.
- Three attempt spans with durations 200, 250, and 180 ms sum to 630 ms.
- Backoff intervals between attempts may account for the remainder.
- If attempts overlap due to hedging, total span durations can exceed wall-clock time substantially.

A trace showing multiple `HTTP GET` spans does not automatically mean multiple independent user requests; they may be retries/attempts of a single operation.

### 9.1. Counting Requests Differs from Counting Spans

If one request creates 12 spans, a query counting 12 spans is **not** 12 HTTP requests. When building metrics or dashboards:
- Count requests from metrics at the right boundary.
- Use appropriate root/client/server spans when querying traces.
- Distinguish spans for retries, DB calls, cache calls, and middleware.
- Never measure throughput by total span count.

## 10. Trace Duration in Tempo: Reading the Trace Envelope with Caveats

In Grafana Tempo trace view, learners can see:
- Trace ID.
- Span list and parent-child relationships.
- Service/operation, span kind.
- Start time, duration, status, attributes.
- Waterfall/timeline.
- Links to logs/metrics if configured.

A complete trace with a root span covering the workflow usually presents a straightforward overall interval. However, **how the UI computes or displays trace duration depends on trace structure and version**. When the root span is missing, the viewer may only have the span from the earliest stored span to the latest stored span.

Example:
- Span A: 14:10:00.000–14:10:00.800.
- Span B: 14:10:00.100–14:10:00.300.
- Span C: 14:10:00.500–14:10:00.950.

The observed trace envelope is 950 ms (from 0 to 950 ms), even though span A alone is 800 ms and the sum of A+B+C durations is 1,550 ms.

**Do not call the envelope user end-to-end time** if client spans are missing or the root operation does not represent the user journey.

## 11. Missing Spans and Partial Traces: Observed Intervals Can Be Shorter Than Reality

A trace can be incomplete because:
- Sampling dropped the trace or part of its spans per the collection mechanism.
- Collector/exporter dropped data or queues overflowed.
- A service is uninstrumented or failed to propagate trace context.
- A dependency does not support tracing.
- Retention deleted part of the data.
- Query/search returned partial results due to limits or errors.
- The trace split because message/async context was not linked.

When spans are missing:
- Parent duration may still encompass dependency execution time without having the child span to explain it.
- Trace envelope may fail to reflect the full operation if the root/start/end is missing.
- "No DB span visible" does not prove the request did not call the DB.
- A trace with 300 ms duration does not prove all requests of that type are under 300 ms.

**Check completeness indicators** if provided by the backend/UI; otherwise, explicitly note that the trace is evidence from a **stored sample**.

## 12. Sampling: Visible Slow Traces Are Not the Full Traffic Distribution

Distributed tracing typically uses sampling to control data volume:
- Head sampling decides early based on initial information.
- Tail sampling can retain traces based on criteria after seeing outcomes, if supported by the pipeline.
- Sampling may favor errors or slow traces, depending on policy.
- Some traces are dropped; some are kept.

If only error/slow traces are kept, p95 computed from found traces **does not represent traffic-wide p95**. Even with random sampling, results carry variance and need sufficient sample size; with policy-based sampling, bias can be even more pronounced.

**Latency SLOs should rely on fully instrumented metrics/histograms with appropriate semantics**, while traces explain execution paths of sample requests.

## 13. Clock Skew: Waterfalls Can Shift Even When Individual Span Durations Are Valid

Span timestamps are typically recorded by clocks on different processes/hosts. If clocks across nodes are out of sync:
- A parent span may appear to start after a child span.
- A child may appear to start before its parent.
- Network/wait intervals inferred by subtracting cross-host timestamps may turn negative or nonsensical.
- A trace envelope computed from earliest/latest timestamps may widen or shrink.

A span started and ended within the same process can still have a meaningful duration even if its host clock skews relative to another host; however, clock steps or faulty timestamp instrumentation can still corrupt that span's own duration.

When a child bar extends outside its parent:
1. Check which host/service created the span.
2. Verify NTP/clock synchronization.
3. Inspect raw timestamps and durations of each span.
4. Check async links/context and spans created after parent completion.
5. Never alter timestamps in dashboards to hide clock skew.

**Do not infer network latency by subtracting timestamps between two hosts** without knowing clock skew and span semantics.

## 14. Reading a Waterfall in Grafana Tempo in Order

When opening a trace:
1. Identify the **trace ID** and main service/operation.
2. Find the root span or the span representing the target measurement boundary.
3. Read the root's start/end/duration.
4. Examine child spans and service names.
5. Spot unusually long spans or parallel branches.
6. Check **span kind** (CLIENT/SERVER/INTERNAL/PRODUCER/CONSUMER) to understand the operation.
7. Open attributes/events/status on spans with large durations.
8. Compare against siblings/other requests if samples are available.
9. Use links to logs/metrics to verify.
10. State conclusions according to the exact scope: **one trace**, one request, or the whole service.

A waterfall visualizes the **time axis and span hierarchy**. The longest bar may be the root span or a dependency; it does not automatically mean it consumed the most CPU. A 500 ms DB span is a worthy bottleneck to investigate, though you must check whether it reflects wait time, query execution, network, or pool acquisition.

### 14.1. Gaps in the Waterfall

Gaps between spans may be:
- Uninstrumented internal code.
- Scheduling/queue wait.
- Synchronous work that did not create child spans.
- Data/response transfer time.
- Missing spans due to sampling/collectors.
- Clock skew.

Do not label every gap "CPU processing." If CPU time is needed, use appropriate profiling/runtime metrics.

## 15. Span Kind and Attributes Identify Which Operation Owns the Duration

OpenTelemetry commonly distinguishes these span kinds:

| Span Kind | General Meaning | Example |
| --- | --- | --- |
| **INTERNAL** | Internal work within a process | Handler, validation, business logic |
| **SERVER** | Receiving and handling a request on a server | HTTP server operation |
| **CLIENT** | Calling a remote service/dependency | HTTP client, database client |
| **PRODUCER** | Sending a message/event | Publishing a message to a queue |
| **CONSUMER** | Receiving/processing a message/event | Worker processing a message |

Attributes can indicate:
- `service.name`, `deployment.environment.name`.
- HTTP method, route, response status.
- `db.system`, properly redacted operation/statement.
- Messaging system/destination.
- Error/status, retry attempt, peer/service endpoint.

Attribute names may vary by semantic conventions and instrumentation version. **Do not rely on an assumed attribute** if Explore/Tempo does not show it in actual spans.

## 16. TraceQL: Finding Traces by Service and Duration

With a Tempo data source in Grafana Explore, TraceQL can find traces matching conditions. For example, finding traces with service checkout and duration greater than 500 ms:

```traceql
{ resource.service.name = "checkout" && duration > 500ms }
```

Finding a checkout server span by route, if spans contain matching attributes:

```traceql
{ resource.service.name = "checkout" && span.kind = "server" && span.http.route = "/checkout" }
```

Finding spans with duration greater than 1 second in the payment service:

```traceql
{ resource.service.name = "payment" && duration > 1s }
```

**Distinguish query scope:** TraceQL filters can return traces containing matching spans; depending on the expression and query mode, results are not a traffic-wide percentile table. Open individual traces to inspect root spans and parent-child relationships. Verify actual resource/span attribute names, TraceQL version, and time range.

### 16.1. Duration Queries Do Not Replace Histograms

TraceQL finds **stored sample traces** matching conditions. Prometheus histograms compute latency distributions across collected instrumentation/traffic. A TraceQL query `duration > 500ms` does not tell you "what percentage of all requests are slower than 500 ms" when trace sampling is not fully representative.

## 17. Comparing Span Duration with Prometheus Request Latency

An HTTP server histogram can measure request duration and export classic series:
- `http_server_request_duration_seconds_bucket`
- `http_server_request_duration_seconds_sum`
- `http_server_request_duration_seconds_count`

Exact names depend on instrumentation/semantic conventions. Example p95:

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_server_request_duration_seconds_bucket{
      service="checkout",
      environment="prod"
    }[5m])
  )
)
```

To compare a trace with a metric:
1. Choose the **SERVER span** matching the request on the same service.
2. Confirm the histogram metric measures the same start/end boundary.
3. Use matching service, environment, and route/status labels if present.
4. Ensure the metric time window covers the trace timestamp.
5. Remember p95 is a quantile across many observations; a single span's duration is **one specific observation**.

If the metric measures at the gateway while the span measures the handler, a discrepancy can be completely reasonable. If the histogram records seconds while the span viewer displays ms, convert units before comparing.

### 17.1. Do Not Compare One Trace with p95 as Quantities of the Same Kind

For example, a specific trace has a 900 ms root duration while the 5-minute service p95 metric is 450 ms. That simply means this trace was slower than the p95 threshold in that window; it does not prove the p95 query is wrong. Conversely, a 200 ms trace does not prove service p95 is under 200 ms.

## 18. Linking Logs and Traces: Using Real Trace IDs

Loki logs can contain `trace_id`/`span_id`; Grafana can configure derived fields or correlation links to open the corresponding trace. Example JSON log:

```json
{
  "service_name": "checkout",
  "environment": "prod",
  "level": "error",
  "message": "payment provider timeout",
  "trace_id": "0123456789abcdef0123456789abcdef"
}
```

LogQL finding error logs (hypothetical labels):

```logql
{service_name="checkout", environment="prod"}
  | json
  | __error__=""
  | level="error"
```

TraceQL finding checkout traces longer than 500 ms:

```traceql
{ resource.service.name = "checkout" && duration > 500ms }
```

For reliable correlation:
- Trace IDs must be generated and propagated across service boundaries.
- Log entries must record the same trace ID in the right format.
- Loki/Tempo data sources and tenants must be accessible.
- Derived fields/data links must be configured properly.
- Time range must account for ingest lag and clock skew.

Do not create Tempo links from a log having only `request_id` unless a mapping to trace ID exists. Never put raw tokens or sensitive data into URLs.

## 19. Cases Where Span Duration and Request Duration Reasonably Diverge

| Situation | What a Span May Measure | What Request/Operation May Measure | Why They Diverge |
| --- | --- | --- | --- |
| Client/server | SERVER 800 ms | CLIENT 950 ms | Network/gateway/client overhead |
| DB call | DB CLIENT 150 ms | HTTP request 950 ms | Only part of the request is DB |
| Parallel dependencies | Each child 300–400 ms | Parent 400–500 ms | Calls run overlapping |
| Retry | Single attempt 200 ms | Client operation 900 ms | Multiple attempts and backoff |
| Async queue | Consumer processing 400 ms | Business workflow 5 s | Queue wait and gap between producer/consumer |
| Missing instrumentation | Child span 100 ms | Parent 800 ms | Remaining work is uninstrumented |
| Partial trace | Stored spans 300 ms | Actual request 900 ms | Root/start/end or spans missing |
| Streaming response | Server span until handler returns | Client waits until stream finishes | Different end boundaries |
| Clock skew | Cross-host timestamps skewed | Envelope renders incorrectly | Clocks out of sync |

Divergence does not automatically prove a bug. First, verify **whether the measurements share the same semantics**.

## 20. Case Study: Sum of Span Durations Is 3.7 Seconds While the Request Took Only 950 ms

A checkout dashboard shows a trace:
- Root client span: 950 ms.
- Server checkout span: 800 ms.
- Handler span: 770 ms.
- Auth child: 60 ms.
- DB child: 150 ms.
- Payment client span: 420 ms.
- Payment server span: 350 ms.
- Payment DB child: 200 ms.

If you sum all durations, you get:

```text
950 + 800 + 770 + 60 + 150 + 420 + 350 + 200
= 3 700 ms
```

This sum is **not request duration**. The spans cover nested intervals. The trace envelope of the example is 950 ms from client root start to client root end.

### 20.1. Investigative Questions

- Did the client root span start when the user initiated the request?
- Did the server span start when the request reached the checkout server?
- Does the 420 ms payment span sit inside the 770 ms server handler or overlap with other work?
- Is the 350 ms payment server span a child/remote span of the client call or linked differently?
- Does the 200 ms DB span sit inside the payment server span or overlap?
- Are there uninstrumented retries or queue waits?

### 20.2. How to Report Accurately

Do not write "trace duration 3.7 seconds." Report:
- **Client-observed operation:** 950 ms.
- **Checkout server processing:** 800 ms.
- **Payment client call:** 420 ms.
- **Payment server span:** 350 ms.
- **Payment DB span:** 200 ms.

Then note nested/overlapping spans and uninstrumented intervals. If measuring the entire business workflow until the payment consumer finishes is required, define a separate **workflow duration** instead of summing span durations.

## 21. Lab Exercise: Reading a Trace and Identifying the Right Latency Boundary

Perform in a **Grafana/Tempo sandbox or authorized sample traces**. Do not infer from sensitive production traces without authorization.

### Step 1 — Select a Trace

Open Explore, select the Tempo data source, and find a checkout service trace by time/trace ID. If no data exists, use a demo trace with parent-child spans.

### Step 2 — Identify the Root

Record:
- Trace ID.
- Root span name.
- Root span kind.
- Start time, end time, and duration.
- Resource service name/environment if present.

Explain whether the root span represents a client request, server request, or internal workflow.

### Step 3 — Inspect Child Spans

Record at least:
- One INTERNAL span.
- One CLIENT span.
- One SERVER span in a dependency if present.
- One DB span if the trace has one.

For each span, record start/end/duration and parent ID. Do not sum durations.

### Step 4 — Read the Waterfall

Find:
- Nested spans.
- Parallel/overlapping spans.
- Gaps without spans.
- Retry attempts.
- Any span ending outside its parent (if present) and likely causes.

Compute the trace envelope from earliest start/latest end of displayed spans; compare with root span duration and explain any difference.

### Step 5 — Compute Inclusive and Self Time

Pick a parent with at least two children. Sketch start/end intervals, calculate the **union of child intervals**, then estimate self time. If children overlap, do not subtract the sum of durations. Note clearly that this calculation is based on visible child spans.

### Step 6 — Compare with Metrics

Open the Prometheus dashboard, choose the same service/environment and time window containing the trace. Compare the server span with the server request duration histogram; compare the client span with client metrics if available. Ensure units and boundaries match.

### Step 7 — Find Related Logs

If spans/logs carry a trace ID, open Loki logs via link/derived field or query. Verify log entries match the right service, environment, trace ID, and time window.

### Step 8 — Test a Trace Missing Spans

Find a trace with only one service or missing dependency spans. List at least two possible reasons: uninstrumented, context propagation, sampling, collector loss, or retention. Do not conclude the dependency was not called.

### Step 9 — Document Findings

Write a short summary covering:
- Request/client duration.
- Server duration.
- Notable dependency spans.
- Overlap/parallelism/retries.
- Missing instrumentation/sampling caveats.
- Cross-checked metric/log evidence.

## 22. Diagnostic Table When Durations Do Not Match

| Phenomenon | Possible Cause | Check |
| --- | --- | --- |
| Sum of span durations exceeds request duration | Nested parent-child, parallel spans | Read waterfall and intervals |
| Root duration shorter than user wait | Root starts at server, missing client/network/queue span | Check root kind and instrumentation boundary |
| Server span shorter than client span | Network, gateway, queue, response transfer, or client overhead | Compare timestamps and span kinds |
| Child span starts before parent | Clock skew, async context, wrong parent, or instrumentation | Inspect raw timestamps, links, and host clocks |
| No DB span visible yet request is slow | DB uninstrumented, sampling, propagation, or collector loss | Check instrumentation and logs |
| Trace envelope longer than root span | Span outside root interval, async links, or missing root | Check earliest/latest spans and trace structure |
| TraceQL finds a few slow traces, metric p95 normal | Trace sample unrepresentative, single outlier, or different boundary | Compare histogram, sampling, and time range |
| Metric p95 larger than all found traces | Sampling, time window, service scope, or trace search limit | Verify query, coverage, time range |
| DB span 500 ms yet CPU low | Mostly wait/network/lock or DB execution | Check DB metrics and span events |
| Negative/zero abnormal span duration | Bad clock/timestamp instrumentation or corrupt data | Check raw start/end and SDK/exporter |
| Many retry spans yet root is 1 request | One request had multiple attempts | Distinguish attempt count from request count |
| Consumer span outside producer root | Async message, span links, or split trace | Check messaging context and links |
| Trace ID in log fails to open Tempo | Wrong ID format, data source, tenant, or retention | Check derived field and trace existence |
| Large waterfall gap | Uninstrumented work, queue wait, or missing spans | Cross-check metrics/logs/profiling |
| Root span has no parent | Could be true root or broken propagation | Check entry point and trace context |

## 23. Checklist Before Reporting Latency Using Trace Duration

- [ ] I identified **what is being measured**: HTTP request, RPC, job, message, or workflow.
- [ ] I know which span is the **root span** and whether the root matches the business boundary.
- [ ] I distinguish **span duration**, **root duration**, and **trace envelope**.
- [ ] I do not sum parent and child durations to calculate end-to-end latency.
- [ ] I understand child spans can **nest or run in parallel**.
- [ ] When calculating self time, I use the union of child intervals; I do not subtract the sum of durations when overlapping.
- [ ] I do not equate self time with CPU time.
- [ ] I distinguish CLIENT and SERVER spans and understand network/gateway/queue overhead.
- [ ] I inspect span kind, attributes, status, parent IDs, and links.
- [ ] I know async consumer/producer spans may be connected via span links.
- [ ] I check retry attempts and fan-out before interpreting span counts.
- [ ] I account for missing spans, sampling, propagation, collector loss, and retention.
- [ ] I check clock skew when waterfalls show abnormal cross-host timestamps.
- [ ] I convert seconds/ms units accurately.
- [ ] When comparing with Prometheus, metric histograms and spans share the same boundary, labels, and time window.
- [ ] I do not treat sampled traces as a complete distribution for computing SLOs/p95.
- [ ] Loki logs and Tempo are correlated using real trace IDs within the right tenant/permissions.
- [ ] Conclusions explicitly state scope: one trace, one request, or the whole service.

## 24. Self-Assessment Questions and Reference Answers

**Question 1 — Formula:** A span starts at 14:00:00.100 and ends at 14:00:00.250. What is its duration? Is it CPU time?

**Question 2 — Nested spans:** Root span is 950 ms, server span is 800 ms, and three child spans are 150, 420, and 350 ms. Why is the sum of these numbers not the request duration?

**Question 3 — Boundary:** Why can a client span be 950 ms while the server span is only 800 ms? Which span should be chosen when comparing against a server HTTP histogram?

**Question 4 — Overlap:** An 800 ms parent span has two children each running 300 ms and overlapping by 150 ms. How long is the union of child intervals, and approximately what is self time?

**Question 5 — Async:** An API returns a response after enqueuing a message; a consumer finishes processing 5 seconds later. Does the API root span measure the whole workflow? How does a span link help?

**Question 6 — Sampling:** Why are 20 traces found in Tempo insufficient to claim the service-wide p95 is 400 ms?

**Question 7 — Clock skew:** A child span appears to start before its parent span on another host. List the causes to check before concluding parent-child instrumentation is broken.

**Question 8 — Metric correlation:** A trace root is 900 ms while the server p95 metric is 450 ms. Do the two values contradict each other? What must be checked?

### 24.1. Reference Answers

1. Duration = **150 ms**. This is elapsed time of the span operation, which may include CPU, waiting, and I/O; it is not CPU time.
2. Parent/child intervals nest and may overlap; summing durations counts the same intervals multiple times. Request duration requires choosing the root/client span representing the boundary.
3. The client span can include network/gateway/queue/response overhead. Compare server histograms with the **SERVER span** at the same boundary.
4. The two children sum to 600 ms, yet the union is **450 ms** because of the 150 ms overlap; self time is approximately **800 − 450 = 350 ms**.
5. The API root span typically measures receive/enqueue/ack time, not consumer completion. Span links associate producer/consumer contexts without pretending the consumer ran nested inside the API request.
6. Traces are subject to sampling, retention, search limits, and non-random selection; p95 from sample traces does not represent all requests without coverage/weighting.
7. Clock skew/NTP, async work, wrong parent context, instrumentation creating spans after parent end, or ingest/display timestamps; inspect raw timestamps, host clocks, and links.
8. Not necessarily. The trace root may be a client boundary while the metric is a server boundary; verify span kind, metric definition, units, labels, window, and trace sampling.

**Remember:** **span duration is the time of one instrumented operation; request duration is the time of an end-to-end operation with a well-defined boundary**. In Grafana Tempo, locate the right root/client/server span, read parent-child relationships and overlapping intervals, and then cross-check metrics and logs in the same scope. A trace helps explain one observed journey; it does not by itself represent all traffic or replace latency histograms.
