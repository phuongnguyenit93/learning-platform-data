# Logs, Metrics, Traces, and the Right Questions for Each Type of Evidence

## 1. Why Do We Need System Observability?

A running system typically consists of many components: processes, servers, memory, databases, queues, network services, and applications communicating with one another. When a user reports a slow or failed request, the internal state cannot be seen directly from the application interface. We need to collect evidence from execution to understand what happened.

**Observability** is the ability to infer the internal state of a system based on the data it emits. Three commonly referenced types of data are:

- **Logs** record an event that occurred at a point in time.
- **Metrics** represent a measurable quantity tracked over time.
- **Traces** describe the path and timing relationships of a request across one or more components.

The three data types complement each other. Metrics can show an increasing error rate; logs can record the specific cause of a single failure; traces can pinpoint which component in the processing chain introduced latency. No single type answers every question well on its own.

In Computer Science System Foundations, system observability connects knowledge of processes, threads, memory, operating systems, networking, and distributed systems with real-world operations. Knowing how to choose the right evidence helps distinguish an overloaded server from a slow downstream dependency, or an application bug from a connection error.

## 2. Observability and Monitoring

**Monitoring** typically tracks predefined signals and conditions, such as CPU exceeding a threshold, low disk space, or rising HTTP 5xx rates. Monitoring answers known questions well and can trigger alerts when a condition occurs.

**Observability** focuses on the ability to investigate previously unknown states. When an abnormal indicator appears, operators need to query data by time, service, version, deployment region, or a specific request to find an explanation. Monitoring is an important part of operating an observable system.

For example, an alert stating “error request rate exceeded 2% over 5 minutes” indicates that a condition has occurred. To find the root cause, we can:

1. Check metrics by service and version to determine the blast radius.
2. Open traces of failed requests to see which component returned an error or waited for a long time.
3. Look up logs by trace ID or request ID to read the error message and context at that moment.

A system with many dashboards is not necessarily easy to investigate. Observability also depends on instrumentation quality, how context is attached, data completeness, and the ability to query that data.

## 3. Logs: Evidence of Events

A **log** is a record describing an event observed by a program or operating system. A record typically includes a timestamp, severity level, message, and context fields. Examples include a process starting, a user login failure, a refused connection, or a database query timing out.

Logs are well-suited for questions such as:

- What specific event occurred?
- Which component emitted the message?
- With what code, message, and context was the error recorded?
- When did the event occur and which request was it associated with?

### 3.1. Structured Logs and Plain-Text Logs

Plain-text logs are typically a single human-readable message line:

~~~text
2026-11-29 10:15:42 ERROR Payment request failed: upstream timeout
~~~

Structured logs store attributes as separate fields. For example, in JSON:

~~~json
{
  "timestamp": "2026-11-29T10:15:42.381Z",
  "severity": "ERROR",
  "service.name": "payment-api",
  "event.name": "payment.authorize.failed",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "request_id": "req-7f2a",
  "error.type": "UpstreamTimeout",
  "message": "Payment authorization timed out"
}
~~~

With structured logs, systems can filter by `service.name`, `severity`, `error.type`, or `trace_id` without parsing message strings. Exact field names depend on application conventions or the telemetry ecosystem.

Prefer fields with stable, consistent, and queryable meanings. The `message` content can serve human readers, while separate fields support automated analysis.

### 3.2. Severity Levels

Systems commonly use log levels such as:

| Level | Common Meaning | Example |
|---|---|---|
| TRACE | Very fine-grained detail to follow execution flow | Intermediate value of a processing step |
| DEBUG | Information for debugging | Processing branch selected |
| INFO | Normal operational event | Service started successfully |
| WARN | Abnormal situation, though processing continues | A retry due to a slow dependency |
| ERROR | An operation failed or requires investigation | Unable to write data |
| FATAL | Critical error preventing the process from continuing | Required initialization failure |

Log level names and counts are not standardized identically across all libraries. An application must also clearly define when an event is WARN versus ERROR, avoiding inflating every message to a high severity level.

### 3.3. What Makes a Good Log?

A useful log typically contains:

- **Timestamp**: when the event occurred, with a clear timezone or UTC convention.
- **Source**: service name, process, component, or module.
- **Severity**: log level for filtering and prioritizing investigation.
- **Event**: a concise message describing what happened.
- **Context**: request ID, trace ID, application version, environment, or appropriate task identifier.
- **Error details**: error type, error code, and necessary root-cause information.

Do not write passwords, access tokens, secret keys, full payment data, or unnecessary personal information into logs. Logs are often centralized and retained longer than application data; access controls, retention periods, and data masking policies should be designed from the start.

### 3.4. Limitations of Logs

Logs can be very detailed, but they can also generate large volumes, become hard to search, and incur high storage costs. A system that logs only on errors may lack data about the normal steps that led up to the error. Conversely, logging every variable and loop at DEBUG level in production can increase costs and expose sensitive data.

Logs also do not prove causality on their own. Two log lines appearing close together in time do not necessarily belong to the same request or the same process. Reliable correlation fields such as trace ID, request ID, or task identifiers are needed to connect events.

## 4. Metrics: Quantitative Evidence Over Time

A **metric** is numerical data collected or computed over time. Metrics show how well a system is performing and how trends are changing. Examples include:

- Requests per second.
- Success or failure request rate.
- Request latency.
- CPU and memory usage.
- Number of open connections.
- Queue depth and number of pending tasks.

Metrics are well-suited for questions such as:

- Is the situation getting worse?
- When did the anomaly start and how long did it last?
- What percentage of requests are affected?
- Which component is saturating resources?
- Did a deployment change affect performance?

### 4.1. Counters, Gauges, and Histograms

Common metric types have different semantics:

| Type | Meaning | Example |
|---|---|---|
| Counter | A value that only increases during a process lifetime, and may reset when the process restarts | Total requests received |
| Gauge | A value that can go up or down | Open connections, memory in use |
| Histogram | Distribution of observations across intervals or buckets | Request latency distribution |

Counters are usually analyzed by their rate of increase over a time window rather than reading only the cumulative total. For example, in Prometheus, the query `rate(http_requests_total[5m])` estimates requests per second over a 5-minute window, handling counter resets according to the function's rules.

Gauges fit instantaneous state. If you want to know current memory usage, reading the gauge value directly makes more sense than computing its rate of increase.

Histograms record distributions, enabling estimation of percentiles such as p50, p95, or p99 from collected buckets. When aggregating histograms across multiple machines, preserve bucket data or the corresponding distribution structure. A single average value can hide a group of very slow requests.

### 4.2. Averages and Latency Percentiles

Suppose out of 100 requests, 95 complete in 100 ms and 5 complete in 2 seconds. The average is:

~~~text
(95 × 100 ms + 5 × 2000 ms) / 100 = 195 ms
~~~

The average of 195 ms does not clearly reveal the 5% of requests taking up to 2 seconds. **p95** is the value at or below which roughly 95% of observations fall; **p99** is analogous for 99%. Percentiles reveal the tail of the latency distribution, especially when users experience uneven performance.

Do not average per-machine p95 values to infer a system-wide p95. To compute an accurate aggregated percentile, combine the underlying distributions or buckets using an appropriate method.

### 4.3. Labels and Cardinality

Metrics often carry labels/attributes such as service name, environment, deployment region, or HTTP status code. Labels allow slicing numbers:

~~~text
http_requests_total{service="catalog",status="200"}
http_requests_total{service="catalog",status="500"}
~~~

Each combination of labels creates a separate time series. The number of series grows rapidly when a label has many distinct values; this phenomenon is called **high cardinality**. For instance, attaching `user_id`, arbitrary IP addresses, or full URLs as labels can create millions of series.

Metric labels should have a bounded, controlled set of values, such as `service`, `region`, `method`, or `status_code`. Per-request, user, or trace identifiers generally belong in logs and traces. Do not put sensitive data into labels.

### 4.4. Useful Operational Metric Groups

A common way to view service health is the four golden signals:

| Signal | Question | Metric Example |
|---|---|---|
| Latency | How long does a request take? | HTTP latency histogram |
| Traffic | How much work is arriving? | Requests/second, messages/second |
| Errors | How many operations are failing? | HTTP 5xx rate, error processing count |
| Saturation | How close are resources to their limits? | CPU, memory, queues, connection limits |

At the host level, the USE method is also helpful: **Utilization**, **Saturation**, and **Errors** for each resource such as CPU, disk, or network. For request-driven services, the RED method typically tracks **Rate**, **Errors**, and **Duration**.

These models are frameworks for asking questions, not mandatory metric checklists. Choose indicators that accurately reflect your system's resources and behavior.

## 5. Traces: Evidence of a Request's Path

A **distributed trace** describes the path of a request across components. A trace consists of multiple **spans** (units of work). Each span represents an operation with a start time, duration, context, and status. A span can be receiving an HTTP request, calling another service, querying a database, or processing a message.

Traces are well-suited for questions such as:

- Which services did the request pass through?
- Which component contributed most to the latency?
- Where in the chain did a dependency call fail?
- Do two operations have a parent-child relationship, or did they merely occur close in time?
- Did latency originate in the application, the network, or the storage layer?

### 5.1. Trace ID and Span ID

Each trace has a **trace ID** to identify the entire journey. Each span has its own **span ID**. Child spans reference their parent span to represent a hierarchical structure.

Example of an order placement request:

~~~text
Trace: T-123
  Span A: API Gateway             0–420 ms
    Span B: Order Service         8–400 ms
      Span C: Inventory Service  30–110 ms
      Span D: Payment Service    120–390 ms
        Span E: Database query   150–370 ms
~~~

In this example, a parent span's duration generally encompasses its child spans, though the sum of child span durations does not always equal the parent span's duration. The parent span may perform its own work, wait, or execute multiple branches in parallel.

Traces help pinpoint which part of the journey takes the most time. However, a span's duration is the time observed at the instrumented component; it may include network wait, queue wait, or dependency wait depending on how the span is created.

### 5.2. Context Propagation

To connect spans across multiple services, trace context must be propagated along with calls. Over HTTP, systems commonly place trace context in headers; a widespread standard is W3C Trace Context with the `traceparent` header and optional `tracestate`.

When service A calls service B, A creates or continues a span and sends trace context. B reads the context, creates a child or linked span, and continues propagating context when calling service C. If any component fails to propagate context, the trace can fragment into disconnected pieces.

With message queues, context can be passed in message metadata. When a consumer processes a message, it can create a span linked to the publish operation. The relationship between producer and consumer may be parent-child or a span link depending on the processing model; do not assume every asynchronous job fits into a single simple span tree.

### 5.3. What Information Does a Span Contain?

A span typically contains:

- Operation name, such as `HTTP GET /orders` or `SELECT inventory`.
- Start and end timestamps or duration.
- Trace ID, span ID, and relationships to other spans.
- Attributes describing service, method, status code, or operation kind.
- Events occurring within the span, such as a retry attempt.
- Ending status, such as success or error.

Do not place high-cardinality data or secrets in span attributes without a clear need. Traces are usually queried by trace ID, service, operation name, and meaningful attributes; sensitive data in spans can spread across multiple storage systems.

## 6. Three Data Types Answer Three Groups of Questions

| Data Type | Primary Unit | Strongest When Needing to Know | Common Limitations |
|---|---|---|---|
| Log | Event | Exactly what was recorded? | Large volume, hard to aggregate trends, lacks linkage without IDs |
| Metric | Numerical value over time | What is the magnitude, trend, and blast radius? | Little per-request context; cardinality can grow high |
| Trace | Journey of spans | Where did a request go and which step was slow? | Subject to sampling, broken context, or missing spans from instrumentation |

Example of the same incident:

- Metrics show `checkout-api` p95 latency jumped from 200 ms to 1.8 seconds.
- A trace of a slow request shows the span calling `payment-api` took 1.5 seconds.
- Logs from `payment-api` record `UpstreamTimeout` when calling the payment provider.

Metrics reveal the trend and scope; traces locate the bottleneck along the path; logs add specific event and error details. Combining all three builds a well-founded explanation.

## 7. Correlating Logs, Metrics, and Traces

The value of observability increases when data types can be linked together. Common correlation techniques include:

- Including `trace_id` and `span_id` in logs emitted while handling a request.
- Attaching consistent `service.name`, `service.version`, environment, and deployment region across logs, metrics, and traces.
- Linking from an anomaly on a metric chart to sample traces within that time window.
- Using exemplars to store a reference to a related trace alongside a histogram observation, if the platform supports it.
- Synchronizing clocks across machines and recording timestamps with a clear convention.

A trace ID is not an appropriate metric label in most cases because each request can generate a distinct value, causing huge cardinality growth. Instead, trace IDs belong in logs or traces; metrics can use exemplars to point to a representative trace.

Time also needs careful handling. Clocks across machines can drift; log timestamps from two machines do not necessarily reflect exact causal order. Parent-child relationships in trace context provide better ordering information than simply sorting log lines by timestamp. For measuring internal durations, systems generally prefer monotonic clocks to avoid impacts from wall-clock adjustments.

## 8. Telemetry Collection Pipeline

**Telemetry** is the data emitted by a system to describe its operation, including logs, metrics, traces, and sometimes profiles. An observability pipeline typically includes these steps:

1. **Instrumentation**: applications, libraries, or the operating system generate observability data.
2. **Collection**: agents or collectors receive data from processes and hosts.
3. **Processing**: normalize attributes, filter, attach metadata, sample, or drop unnecessary data.
4. **Export**: send data to appropriate storage and query backends.
5. **Analysis and alerting**: dashboards, queries, alerts, and investigation tools consume the data.

~~~mermaid
flowchart LR
    A["Applications and OS"] --> B["Instrumentation"]
    B --> C["Agent / Collector"]
    C --> D["Normalize, filter, sample"]
    D --> E1["Log store"]
    D --> E2["Metric store"]
    D --> E3["Trace store"]
    E1 --> F["Query and investigation"]
    E2 --> F
    E3 --> F
    F --> G["Dashboards and alerts"]
~~~

OpenTelemetry is a popular open-source set of standards and tools for generating, collecting, and exporting telemetry. It provides APIs, SDKs, semantic conventions, and a Collector for logs, metrics, and traces. OpenTelemetry is not a single storage backend; data can be exported to many different analysis systems.

When designing a pipeline, consider telemetry transport reliability, buffering during disconnects, resource limits, storage costs, access control, and retention policies. The observability system itself consumes CPU, memory, bandwidth, and disk; collecting excessively can add load to the very system being observed.

## 9. Instrumentation and Data Quality

**Instrumentation** is the process of adding telemetry-emitting capability to an application or system. This can use manual instrumentation in source code, auto-instrumentation libraries, or runtime-integrated agents.

For example, an HTTP server can emit request count metrics and latency histograms; middleware creates a span per request; error handlers write structured logs with trace IDs. Client libraries for databases and HTTP can create spans for dependency calls.

Good instrumentation requires consistent naming and semantics. If one service logs `status=500`, another logs `result=server_error`, and a third logs `failed=true`, cross-system comparison and querying become harder. Semantic conventions help standardize attribute names across libraries and services.

Not every operation needs its own span or log line. Choose boundaries with investigative value: receiving requests, calling downstream services, querying data, sending messages, and steps likely to introduce significant latency or errors.

## 10. Sampling and Cost Trade-Offs

A service can receive millions of requests per minute. Storing every trace, especially detailed spans, can consume substantial resources. **Sampling** selects a subset of data to store or export.

Common sampling approaches:

- **Head-based sampling** decides early at the start of a trace, typically based on a percentage or rule. This saves resources but can miss an error trace if the sampling decision was made before knowing the outcome.
- **Tail-based sampling** decides after the collector receives all spans of a trace or a timeout expires, for example prioritizing traces with errors or high latency. This requires stateful collectors and buffers to wait for decisions, making it more resource-intensive.
- **Rule-based sampling** can prioritize specific services, operation types, or request groups.

Sampling reduces visibility into individual requests. Therefore, metrics must still record overall totals to reflect error rates and latency, even when only a fraction of traces are kept. Relying solely on sampled trace counts to compute error rates can skew results depending on the sampling policy.

## 11. Incident Investigation Workflow

A practical workflow starts from symptoms and then chooses appropriate data to narrow the scope:

1. **Identify symptoms and time range**: are users experiencing slowness, request errors, or service unresponsiveness?
2. **Check overview metrics**: did latency, traffic, errors, and saturation change at the same time?
3. **Isolate scope**: do errors occur only in one region, one version, one endpoint, or across all servers?
4. **Open representative traces**: inspect spans to find components with abnormal duration or error status.
5. **Look up related logs**: use trace ID, request ID, timestamp, and service name to find specific messages.
6. **Correlate resources and deployment changes**: check CPU, memory, disk, network, queues, and release history.
7. **Verify hypotheses**: seek independent evidence or compare against a normal baseline period before concluding.

Example: a dashboard shows `catalog-api` error rate rising after a deployment. Metrics by version show only instances running the new version are affected. Traces of failed requests point to increased wait time in the database call span. Application logs record timeouts acquiring connections from the pool. Combining these signals narrows the cause down to connection pool configuration or usage in the new version.

Investigation conclusions should distinguish between what was observed, hypotheses, and verified root causes. A slow database span in a trace shows time observed at that step; it does not by itself prove the database is the root cause, because latency could stem from the network, connection queuing, locks, or storage systems.

## 12. Common Mistakes

| Mistake | Consequence | How to Improve |
|---|---|---|
| Using logs to compute all trends | Hard to aggregate and expensive to query | Use metrics for aggregated time-series figures |
| Looking only at average latency | Hides slow request groups | Track histograms and appropriate percentiles |
| Putting user ID or trace ID into metric labels | Cardinality spikes sharply | Keep per-request identifiers in logs/traces |
| Not propagating trace context across services | Traces break into fragments | Standardize context propagation over HTTP and messaging |
| Logging without timestamps or sources | Hard to order and isolate events | Use consistent timestamps, service names, and metadata |
| Retaining all telemetry indefinitely | Costs and data risks grow | Set retention, sampling, and access policies |
| Treating traces as complete absolute proof | Can miss sampled-out or uninstrumented spans | Cross-check logs, metrics, and instrumentation coverage |
| Putting secrets into telemetry | Information leaks via observability systems | Filter, mask, or strip sensitive data before export |

## 13. Self-Check

1. How do logs, metrics, and traces differ in data unit and the types of questions they answer best?
2. Why are counters typically analyzed by rate of increase, whereas gauges are read as current state?
3. What can p95 reveal that an average value obscures?
4. What components make up a trace? What roles do trace ID and span ID play?
5. Why is a trace ID usually unsuitable as a metric label?
6. How do head-based sampling and tail-based sampling differ in when the decision is made?
7. When metrics show rising latency, how should you combine traces and logs to investigate?

**Suggested Answers:** Logs record events, metrics measure quantities over time, and traces describe request journeys; a counter is a cumulative total so its rate of increase reflects activity over a window, while a gauge describes state that can go up or down; p95 reveals the latency tail; a trace consists of spans with relationships and timing, with trace ID identifying the journey and span ID identifying each operation; trace IDs have very high cardinality; head-based sampling decides early while tail-based decides after observing the trace; metrics narrow the trend, traces identify the slow step, and logs provide specific event/error details.

## 14. Conclusion

Logs, metrics, and traces are three core types of evidence for understanding system behavior. Logs tell what specific event was recorded; metrics show magnitude and trends over time; traces describe a request's path and duration across components. When instrumentation is consistent, context is propagated properly, and data is linked via appropriate identifiers, operators can move from a high-level alert to a well-founded cause. Choosing the right type of evidence for each question speeds up investigations, reduces excess data, and keeps the observability system useful in long-term operations.
