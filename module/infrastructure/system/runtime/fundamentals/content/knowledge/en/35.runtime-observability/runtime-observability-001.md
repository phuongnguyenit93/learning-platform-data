# Distinguishing Logs, Metrics, Traces, and Runtime Events

When a program is slow, hangs, grows memory abnormally, or fails during an initialization step, operators need to know what happened, where it happened, how long it lasted, and which component was affected. A log line can indicate that a request encountered an error; a metric shows that latency increased across the entire service; a trace reveals which dependency the request waited on for a long time; and an event reports that a worker just restarted or the runtime just transitioned state.

These four types of data are commonly called **logs**, **metrics**, **traces**, and **events**. They all serve observability, yet they answer different questions. None of them completely replaces the others.

This lesson belongs to the **Runtime Observability** chapter of the **RUNTIME_FUNDAMENTALS** module. Runtime in this scope refers to the runtime of **programs and software in general**, not tied to a specific programming language. The examples apply to processes, threads, tasks, workers, services, module loaders, memory managers, and distributed systems; specific collection APIs and telemetry formats depend on the platform.

## 1. What Is Observability?

**Observability** is the ability to infer the internal state and behavior of a system from the data it emits while operating.

A system with good observability helps answer:

- Is it operating normally or not?
- Which users or requests are being affected?
- Which component is slow or failing?
- When did the incident begin and after what event did behavior change?
- Which resource is saturated?
- Which components did a request pass through?
- Does the error only occur with a specific group of inputs, a version, or a worker?
- Did behavior change after a deployment or restart?

Observability is not merely about collecting massive amounts of data. Data must have sufficient context, be correlatable, and be meaningful for investigating specific questions.

### 1.1. Observability and Monitoring

**Monitoring** typically tracks known indicators and conditions, such as high CPU, nearly full disk, or error rates exceeding a threshold. It is useful for detecting anticipated issues.

**Observability** aims to enable investigating unknown-unknown issues as well. Operators can query and combine logs, metrics, traces, and events to find root causes without needing another deployment just to guess what happened.

The two concepts complement each other: monitoring detects and alerts; observability provides the data to understand and explain behavior.

## 2. Four Telemetry Types Answer Four Different Questions

You can remember them by the primary question each answers:

| Data Type | Question Typically Answered | Unit of Observation |
| --- | --- | --- |
| **Log** | What specific thing happened, and with what details? | A record with content and context |
| **Metric** | What level is the system at, and how is it changing? | Numeric values measured and aggregated over time |
| **Trace** | Which steps did a unit of work pass through, and where was time spent? | The path of a request/operation across spans |
| **Event** | What discrete change or occurrence just happened? | An event with a timestamp, type, and attributes |

For example, suppose an API starts returning slow errors:

- Metrics show that the error rate and p95 latency increased.
- Traces show that most of the time was spent in the database query step.
- Logs for a specific request record the error code and context.
- Events indicate that the connection pool just reached an exhausted state or that a new deployment just started.

~~~mermaid
flowchart TD
    A["Active runtime"] --> L["Logs: details of each occurrence"]
    A --> M["Metrics: trends and measurement levels"]
    A --> T["Traces: path and duration"]
    A --> E["Events: discrete changes / milestones"]
    L --> Q["Incident investigation"]
    M --> Q
    T --> Q
    E --> Q
~~~

## 3. What Is a Log?

A **log** is a record describing something that happened or a decision made during execution.

A log record typically includes:

- Timestamp.
- Severity/level.
- Message or event name.
- Emitting component.
- Process, instance, or thread context.
- Request/correlation ID if applicable.
- Error code and exception information if appropriate.
- Other structured attributes.

Example:

~~~json
{
  "timestamp": "2026-12-03T10:15:22.184Z",
  "severity": "ERROR",
  "service": "document-worker",
  "event": "storage_write_failed",
  "request_id": "req-7f31",
  "worker_id": "worker-12",
  "error_code": "DISK_FULL",
  "retryable": false
}
~~~

Logs help answer specific questions: which request failed, which operation was running, what state values were observed, and what error was returned.

### 3.1. Structured Logs and Plain-Text Logs

A **plain-text log** is a free-form text message:

~~~text
2026-12-03 10:15:22 ERROR worker-12: write failed: disk full
~~~

It is easy for humans to read directly, but difficult to query reliably if formatting changes.

A **structured log** stores distinct fields separately:

~~~json
{
  "timestamp": "2026-12-03T10:15:22Z",
  "level": "ERROR",
  "component": "worker-12",
  "operation": "write",
  "result": "failed",
  "reason": "disk_full"
}
~~~

Structured logs allow filtering by field, grouping errors, counting occurrences, and linking with traces or events. A message may still contain a text portion, but critical data should be represented using stable fields.

### 3.2. Log Levels

Systems typically use a set of levels:

- **TRACE:** very deep detail, usually enabled only during investigation.
- **DEBUG:** information supporting development and diagnostics.
- **INFO:** notable normal operational milestones.
- **WARN:** abnormal situations where the system still continues operating.
- **ERROR:** an operation failed or requires attention.
- **FATAL/CRITICAL:** severe error that may prevent the component from continuing.

Exact names and meanings depend on the logging framework. What matters is defining them consistently, avoiding logging everything at ERROR, or using WARN for situations that actually cause data loss.

### 3.3. Log by Event, Not Just by Prose Sentences

A good log should record meaningful events:

- `request_rejected`
- `worker_started`
- `module_load_failed`
- `connection_pool_exhausted`
- `transaction_committed`
- `runtime_shutdown_started`

Stable event names make querying and aggregation much better. Avoid embedding dynamic values into the event name itself; place values inside fields.

### 3.4. Error Logs Need Context

An "operation failed" log alone is usually insufficient. It should include:

- Operation or component.
- Resource/request ID.
- Error class/code.
- Timestamp.
- Retryability or state.
- Trace/correlation ID.
- Software version when needed.

You do not need to log the entire payload to provide context. You can log size, data type, an authorized identifier, or a description with sensitive data removed.

## 4. What Is a Metric?

A **metric** is numeric data collected over time to describe the state, workload volume, or performance of a system.

Metrics are typically aggregated periodically or updated upon change. Examples:

- CPU utilization.
- Memory usage.
- Number of active threads.
- Requests completed per second.
- Request error rate.
- Queue depth.
- Connection pool occupancy.
- Garbage collection pause duration.
- Number of failed module loads.

Metrics are useful for spotting trends, comparing before/after a deployment, configuring alerts, and pinpointing when an incident started.

### 4.1. Counters, Gauges, and Histograms

Three common metric types:

A **Counter** is a monotonically increasing counter (or one that resets when the process restarts), such as total requests, errors, or retries. When analyzing speed, systems typically compute the rate or delta between readings.

A **Gauge** is a value that can increase or decrease, such as currently used memory, queue depth, active worker count, or open connections.

A **Histogram** records the distribution of observations, such as request processing time or payload size. It supports computing approximate percentiles via buckets or whatever representation the backend supports.

~~~text
Counter:
    requests_completed_total = 12000
    requests_completed_total = 12045

Gauge:
    active_workers = 8
    active_workers = 6

Histogram:
    request_duration_seconds:
        observations = 2500
        buckets = counts by duration boundary
~~~

Do not use a counter to represent values that can decrease like current memory; nor should you rely solely on average latency if you need to detect tail latency.

### 4.2. Units and Semantics

Metrics need clear units and semantics:

- Bytes, MiB, or GiB for memory.
- Seconds or milliseconds for duration.
- Requests/second for throughput.
- Bytes/second for bandwidth.
- Count for number of objects or handles.
- Ratio or percentage for proportions.

Mixing units or changing semantics across versions easily breaks dashboards and alerts. Use consistent metric names and units.

### 4.3. Rate, Average, and Percentile

- **Rate:** the rate of change of a counter over a time interval.
- **Average:** the mean value; can obscure very slow requests.
- **Percentile:** the threshold below which a given percentage of observations fall, such as p95.

If p95 latency is 800 ms, it means approximately 95% of observations fall at or below that threshold over the corresponding window and calculation method; the remainder can be slower.

A histogram metric for latency is usually much more useful than storing only sum and average, because it tracks the distribution.

## 5. What Is a Trace?

A **trace** describes the path of a request or operation through one or more components. A trace typically consists of multiple **spans**.

A span represents a unit of work with:

- Operation name.
- Start time and duration.
- Parent/child relationship.
- Trace ID and Span ID.
- Status.
- Attributes.
- Events or links attached to the span.

For example, a request passing through:

1. API ingress.
2. Authentication.
3. Business logic.
4. Database query.
5. External service.
6. Response serialization.

~~~mermaid
flowchart TD
    A["Trace: process request"] --> B["Span: ingress"]
    B --> C["Span: authentication"]
    C --> D["Span: business logic"]
    D --> E["Span: database query"]
    D --> F["Span: external service"]
    E --> G["Span: serialize response"]
    F --> G
~~~

Traces help answer: where did this specific request go, which step was slow, which dependency failed, and how was time distributed?

### 5.1. Trace ID and Span ID

- **Trace ID:** identifies a trace, typically used to connect spans belonging to the same operation across multiple components.
- **Span ID:** identifies a specific span within the same trace.
- **Parent Span ID:** indicates which span created this span within the same trace.

Logs can carry the Trace ID/Span ID so investigators can pivot from a trace to detailed logs of the exact request.

### 5.2. Distributed Tracing

When a request crosses multiple processes or services, trace context must be propagated across boundaries. The receiving component reads the context, creates a child span or linked span, and propagates the context onward to dependencies.

If context is lost at one step, the trace can fragment into disconnected parts. Context must be propagated via:

- HTTP or RPC metadata.
- Message headers.
- Queue envelopes.
- Async task contexts.
- Callback or scheduler boundaries.

Do not rely solely on thread-local context if work can switch threads, processes, or queues.

### 5.3. A Trace Is Not a Call Stack

A call stack describes active frames at a single instant within one thread. A trace describes a sequence of operations over time, potentially spanning multiple threads, processes, and services.

A trace can outlive the stack frames after they finish. Conversely, a stack snapshot only shows the state at the instant captured, not the full journey of a request.

### 5.4. Span Events and Span Links

A span can contain events marking internal milestones, such as a retry starting or a buffer being allocated. A span link can associate two spans without a direct parent-child relationship, useful for batching, fan-in/fan-out, or asynchronous processing.

Do not create a span for every tiny operation if overhead and data volume outweigh investigative value. Choose an appropriate granularity.

## 6. What Is a Runtime Event?

A **runtime event** is a record of a discrete change or milestone in the execution lifecycle. An event typically describes something that occurred at a point in time, not necessarily an error.

Examples:

- Process started or stopped.
- Runtime initialized.
- Module loaded or unloaded.
- Thread created or terminated.
- Worker entered `READY` or `STOPPING`.
- Garbage collection cycle started/completed.
- Memory pressure threshold crossed.
- Connection pool became exhausted.
- Configuration changed.
- Dependency invalidated.
- Runtime switched execution tier.
- Device context lost.

Events help reconstruct timelines and explain why system state changed.

### 6.1. How Do Events Differ from Logs?

An event can be written into a log, but the two concepts are not identical:

- An **event** is a model representing an occurrence with a name, timestamp, and attributes.
- A **log** is a way of recording information as records or a stream.

A plain-text log may lack a clear event schema. A structured event may be sent to an event bus, telemetry collector, or audit store rather than only written to a log file.

### 6.2. How Do Events Differ from Metrics?

An event records a specific state transition; a metric aggregates numerical measurements over time.

Examples:

- Event: `worker_pool_scaled` with `from=4, to=8`.
- Metric: `active_workers=8`.
- Event: `memory_pressure_started`.
- Metric: `memory_used_bytes` or `memory_pressure_level`.

Events show when and why a change occurred; metrics show state and trends before and after the change.

### 6.3. Events Can Be a Source for Generating Metrics

A system can receive a `request_completed` event and update counters and histograms from it. However, if only aggregated metrics are stored, individual event details may be lost. If only raw events are stored, querying trends can be more expensive. A pipeline can produce both from the same instrumentation point.

## 7. Comparing Logs, Metrics, Traces, and Events

| Characteristic | Log | Metric | Trace | Event |
| --- | --- | --- | --- | --- |
| Primary form | Record with content/fields | Numeric measurement | Set of related spans | Event record |
| Typical scope | An operation or milestone | Whole service/component/group | One request/operation | One state transition |
| Best for | Error details and context | Trends, saturation, alerting | Path and latency breakdown | Timeline and state transitions |
| Typical data | Message, severity, attributes | Value, unit, labels | IDs, duration, parent, attributes | Event name, time, attributes |
| Aggregation | Can be grouped/queried | Usually the core focus | Can be aggregated by span/trace | Can be counted and grouped |
| Cardinality | Can be high | Labels must be tightly controlled | Trace IDs have high cardinality | Depends on event attributes |
| Storage | Log store | Time-series store | Trace store | Event/log store or stream |
| Typical question | What did the specific error say? | How many errors occurred? | Which step slowed the request down? | Which state did the worker transition to? |

You do not need to force all data into a single backend. What matters is being able to correlate them via timestamps, resource identity, request ID, trace context, and version.

## 8. Example: Investigating a Slow Request

Suppose a user reports that saving a document took 8 seconds.

**Metrics** show:

- Endpoint p95 latency jumped from 400 ms to 6 seconds.
- Database connection pool occupancy reached 100%.
- Queue wait increased.
- Error rate started rising after a deployment.

**Traces** of a specific request show:

- Ingress: 10 ms.
- Authentication: 15 ms.
- Business logic: 40 ms.
- Waiting for connection: 5.2 seconds.
- Database write: 1.8 seconds.
- Response: 20 ms.

**Logs** for the request record:

- `request_id`.
- Endpoint.
- Database timeout/retry.
- Worker ID.
- Error code if failed.

**Events** show:

- A new deployment was triggered.
- Connection pool configuration changed.
- Pool reached saturated state.
- Several workers restarted.

Combining all four data types identifies the relationship between the configuration change, pool saturation, and latency. Looking at only a single error log or a single CPU metric would not suffice.

## 9. Runtime Signals and What to Observe

The runtime emits many critical signals beyond request-level telemetry.

### 9.1. Process and Service Lifecycle

Monitor:

- Process start/stop/restart.
- Startup duration.
- Readiness and health state.
- Exit code or termination reason.
- Configuration version.
- Build/release version.
- Uptime.

Lifecycle events help link incidents to deployments, restarts, or new configurations.

### 9.2. Threads, Tasks, and Schedulers

Monitor:

- Thread count.
- Runnable/blocked/waiting thread counts if provided by the platform.
- Worker pool size and active count.
- Queue depth.
- Task wait duration.
- Scheduling delay.
- Task cancellations and failures.

Metrics show trends; events record workers being created/stopped; traces show how long a task waited or executed; logs describe why a task failed.

### 9.3. Memory and Garbage Collection

Monitor:

- Heap and native memory usage.
- Allocation rate.
- Live object/heap size if provided by the runtime.
- GC count and pause duration.
- Memory pressure.
- Allocation failures/OOM.
- Cache size and evictions.

Not every runtime has a garbage collector. For non-GC runtimes, still observe allocations, frees, fragmentation, or memory pools according to platform mechanisms.

### 9.4. Modules and Dependencies

Monitor:

- Module load/unload.
- Load duration and failure reason.
- Dependency versions.
- Symbol resolution failures.
- Plugin initialization/shutdown.
- Code cache and JIT compilation if present.
- Dependency invalidation.

Load/unload events help explain why a component appeared or disappeared; metrics track load failure counts; logs record dependency details.

### 9.5. I/O and External Resources

Monitor:

- File/socket handle counts.
- Connection pool occupancy.
- I/O wait and throughput.
- Requests to external services.
- Timeouts, retries, and circuit breaker transitions.
- Free disk space and write failures.
- Network errors and retransmissions if metrics are available.

Traces attribute latency to individual dependencies; metrics show overall health; logs and events support investigating specific failure occurrences.

## 10. Instrumentation: Where Is Telemetry Generated?

**Instrumentation** is the addition of telemetry-emitting capabilities to a runtime or application. It can be divided into three groups:

- **Code instrumentation:** developers add logs, metrics, spans, or events at meaningful points in application logic.
- **Library/runtime instrumentation:** libraries or the runtime automatically emit telemetry about internal operations.
- **Platform/agent instrumentation:** the operating system, agents, or collectors gather process, host, network, and container signals.

### 10.1. Manual Instrumentation

Developers understand business semantics well and can record:

- Operation start/end.
- Outcome and error class.
- Queue admission/rejection.
- Transaction commit/rollback.
- Resource acquire/release.
- State transitions.

Instrumentation points should represent meaningful milestones rather than logging every line of code.

### 10.2. Auto-Instrumentation

Agents or runtime hooks can automatically create spans for HTTP clients/servers, databases, messaging, or common frameworks. This yields telemetry quickly without modifying much code.

However, auto-instrumentation can:

- Miss business semantics.
- Generate too many spans.
- Drop context across custom async boundaries.
- Record unwanted attributes.
- Increase overhead or conflict with manual instrumentation.

Inspect output, sampling, and privacy before enabling it broadly.

### 10.3. Boundary Instrumentation

High-value observation boundaries:

- Ingress/egress.
- Queue enqueue/dequeue.
- Worker dispatch/completion.
- Database transactions.
- External RPCs.
- File/network I/O.
- Module load/unload.
- Resource acquire/release.
- Cancellations and timeouts.

Boundaries help measure wait time, execution time, and errors stage by stage.

## 11. Telemetry Pipeline

Telemetry usually flows through a pipeline before being queried:

1. The runtime/app produces logs, metrics, traces, or events.
2. An SDK/agent captures and normalizes them.
3. Processors attach resource attributes, filter, redact, or batch.
4. Exporters send data to a collector/backend.
5. The backend stores, indexes, aggregates, and serves queries.
6. Dashboards, alerts, and trace/log explorers visualize the data.

~~~mermaid
flowchart LR
    A["Application / Runtime"] --> I["Instrumentation / SDK"]
    I --> P["Processor / Collector"]
    P --> F["Filter / redact / batch"]
    F --> B["Telemetry backend"]
    B --> D["Dashboard / query"]
    B --> R["Alert / investigation"]
~~~

Some systems send directly from the SDK to the backend; others use an intermediate collector. The architecture should fit reliability, security, network topology, and operational cost requirements.

### 11.1. Resource Attributes

Resource attributes describe where telemetry originated:

- Service/component name.
- Service version.
- Environment.
- Host or node identity.
- Process ID.
- Container/pod identity if applicable.
- Region/zone.
- Runtime name/version.

These attributes distinguish the same metric or log across multiple instances.

### 11.2. Instrumentation Scope

Instrumentation scope describes the library or module that generated the telemetry, such as the name and version of the instrumentation package. It differs from resource identity: resource tells where telemetry came from; scope tells who instrumented it.

### 11.3. Timestamps and Clocks

Timestamps help connect data across systems. In distributed tracing, clocks on different machines can drift. Parent-child relationships and local span durations are usually more reliable than inferring order solely from absolute timestamps across hosts.

Synchronize clocks using platform mechanisms and account for limits when analyzing distributed timelines.

## 12. Correlation and Context Propagation

To connect logs, metrics, traces, and events, consistent identifiers and attributes are needed:

- Request ID.
- Correlation ID.
- Trace ID.
- Span ID.
- Operation/job ID.
- Authorized tenant or account identifier.
- Process/worker/instance identity.
- Deployment/version identity.

### 12.1. Correlation ID

A Correlation ID is a shared identifier for an operation or chain of work. It is useful even if the system does not deploy full distributed tracing.

Example:

~~~text
request_id = req-7f31

log:
    request_id = req-7f31

event:
    request_id = req-7f31

trace:
    trace_id = 4bf92f...
    request_id = req-7f31
~~~

Do not reuse a single ID for all requests. IDs must sufficiently distinguish operations and must not contain secret data.

### 12.2. Context Across Asynchronous Boundaries

When a task is placed in a queue, executed on another worker, or handled after a callback, context can be lost unless explicitly propagated.

Propagate:

- Trace context.
- Correlation ID.
- Deadline.
- Allowed baggage/attributes.
- Tenant/security context per contract.

Do not stuff entire sensitive contexts into messages solely for tracing. Propagate only the fields actually needed.

## 13. Sampling and Volume Control

Detailed traces and logs can generate massive volumes of data. **Sampling** selects a subset of telemetry to store or send according to policy.

Common approaches:

- Head-based sampling: decided at the start of a trace.
- Tail-based sampling: decided after observing the trace, e.g., keeping error or high-latency traces.
- Probabilistic sampling: selected by probability.
- Rate-limited sampling: capped by count over time.
- Error-biased sampling: prioritizes keeping traces with errors or anomalies.

Sampling reduces cost but can miss rare cases. If sampling randomly at a low rate, a very rare error might have no stored trace.

### 13.1. Metrics and Sampling

Metrics are typically aggregated rather than storing every observation. Dropping data too early can skew rates or histograms. Understand where sampling occurs and whether metrics are updated before sampling.

### 13.2. Log Sampling

Highly repetitive logs can be sampled, while preserving:

- Severe errors.
- Start/end logs of critical operations.
- Representative samples.
- Events serving audit or security.

Do not arbitrarily sample audit records that policy requires storing in full.

## 14. Cardinality and Label Design

**Cardinality** is the number of distinct values of an attribute or combination of labels.

Examples of low-cardinality labels:

- `service=api`
- `environment=production`
- `result=success|failure`

High-cardinality labels:

- `request_id`
- `user_id`
- `full_url_with_query`
- `file_path`
- `exception_message`

Using per-request IDs as metric labels can explode the number of time series, driving up cost and hurting backend performance.

### 14.1. Metric Labels Should Be Stable and Bounded

Use:

- Normalized operation names.
- Status classes.
- Error categories.
- Worker pool names.
- Region/environment.

Avoid using arbitrary user-input values as labels.

### 14.2. Use Logs/Traces for High-Cardinality Details

Request IDs or user IDs generally belong in logs or trace attributes governed by retention/sampling policies, rather than metric labels. Exemplars can link a metric observation to a representative trace if supported by the backend.

## 15. Retention, Storage, and Cost

Not all telemetry needs to be kept for the same duration:

- Aggregated metrics may be kept long-term for trend analysis.
- Detailed traces may be kept shorter due to high volume.
- Debug logs may be enabled only temporarily.
- Audit events may have specific retention requirements.
- Security events may require strict integrity and access policies.

Define:

- Retention per data type.
- Sampling and downsampling.
- Compression.
- Indexing strategy.
- Storage tier.
- Access permissions.
- Data deletion policy.
- Ingest and query costs.

Do not leave system-wide debug logging enabled indefinitely. When increasing detail for an investigation, bound the scope, duration, and data types.

## 16. Alerting, SLIs, and SLOs

Telemetry helps build indicators reflecting experience or reliability.

- **SLI (Service Level Indicator):** a metric measuring an aspect of service, e.g., successful request ratio or latency.
- **SLO (Service Level Objective):** the target desired for an SLI over a time period.
- **Alert:** a notification when an actionable condition is met.

Example:

- SLI: ratio of successful requests over 5 minutes.
- SLO: 99.9% successful requests over a 30-day window.
- Alert: error budget burn rate rising rapidly in production.

### 16.1. Symptom-Based Alerting

Alerts should prioritize user/service-impacting symptoms:

- Rising error rate.
- p95/p99 latency exceeding thresholds.
- Requests failing to complete before deadline.
- Queue wait exceeding allowable limits.
- Insufficient worker pool capacity.

High CPU may be a cause or merely a symptom. Alerting on CPU alone can create noise if the service is still responding well.

### 16.2. Cause- and Resource-Based Alerts

Operational alerts that remain useful:

- Low free disk space.
- Memory pressure.
- File handles approaching limit.
- Saturated connection pool.
- Increasing GC pauses.
- Rising module load failures.

Combine thresholds, duration, trends, and service impact. Overly sensitive alerts cause fatigue; overly slow alerts risk missing incidents.

## 17. Profiling and Related Telemetry

**Profiling** measures how a program uses resources at a finer level of detail, such as CPU samples, allocation hot spots, lock contention, or I/O wait. Profiling typically serves deep performance analysis.

It relates to observability but is distinct from the four core data types:

- Metrics indicate what symptoms the system exhibits.
- Traces point to where a request or operation is slow.
- Logs/events provide context and change milestones.
- Profiles identify which code or resource activity consumes time/resources.

You can use metrics to detect a CPU increase, traces to pick the slow operation, and a profiler to locate the function or code path consuming CPU.

### 17.1. Snapshots and Dumps

Thread dumps, heap dumps, core dumps, or runtime snapshots are point-in-time diagnostic artifacts. They are not routine logs/metrics/traces, yet supplement data when systems hang, leak memory, or crash.

Dumps can contain sensitive data, pointers, memory contents, or credentials; enforce strict access control and retention.

## 18. Logging and Telemetry Must Not Break the Runtime

Instrumentation also consumes resources:

- CPU for formatting and serialization.
- Memory for buffers and queues.
- Threads or workers for exporting.
- Network bandwidth.
- Disk and backend capacity.
- Locks or synchronization.

If logging runs synchronously on the request path, a slow backend can slow down requests. If telemetry queues are unbounded, the observability system itself can cause memory exhaustion.

### 18.1. Asynchronous Export and Bounded Buffers

Use bounded buffers/queues to decouple application threads from exporters. When the buffer fills, define a policy:

- Block for a very short duration if appropriate.
- Drop low-priority telemetry.
- Preserve error/security events per policy.
- Increment a metric for dropped records.
- Never hang business requests indefinitely for telemetry.

Telemetry loss itself must be observable. If an exporter drops data without emitting a metric/event, operators may falsely believe the system has no errors.

### 18.2. Fail-Open or Fail-Closed?

For regular telemetry, many systems choose fail-open: an observability backend failure does not halt the main application. However, audit/security records may have different requirements, such as disallowing a sensitive operation from proceeding if an audit record cannot be written.

The decision must match the data type and policy. Do not apply a single rule blindly across all logs, metrics, traces, and events.

## 19. Privacy and Telemetry Security

Telemetry can contain:

- Personal data.
- Access tokens or secrets.
- Request payloads.
- File paths.
- Query parameters.
- Emails or identifiers.
- Exception messages containing input data.

You need:

- Data minimization: collect only necessary fields.
- Redaction: remove or mask sensitive data.
- Role-based access control.
- Encryption in transit and at rest.
- Appropriate retention.
- Auditing of telemetry access.
- Separate audit/security streams when needed.
- Avoiding placing secrets into labels or trace baggage.

Do not use simple hashing to hide sensitive data with a small value domain; attackers can reverse-lookup guessable values.

## 20. Runtime Events and State Transitions

A useful event often reflects a state transition:

~~~text
component_state:
    NEW -> INITIALIZING -> READY -> STOPPING -> CLOSED
~~~

Events can be emitted at points such as:

- `runtime_initialized`
- `worker_ready`
- `plugin_load_rejected`
- `connection_pool_saturated`
- `task_cancelled`
- `memory_pressure_detected`
- `runtime_shutdown_completed`

Events should include:

- Stable event name.
- Timestamp.
- Source/component.
- Entity/resource ID.
- Previous and new states where appropriate.
- Reason/cause.
- Version/configuration context.
- Correlation/trace ID if relevant.

### 20.1. Events and Audit Events

Runtime events describe lifecycle occurrences. **Audit events** record actions meaningful for accountability and control, such as who changed configuration, who installed a plugin, or who accessed sensitive data.

Audit events typically require:

- Actor identity.
- Action.
- Target resource.
- Result.
- Timestamp.
- Policy/authorization context.
- Appropriate integrity and retention controls.

A runtime event is not automatically a compliant audit record. Distinguish their purposes and storage requirements.

## 21. Example: A Runtime Error Across Four Data Types

Suppose a worker fails to load a plugin after a deployment.

**Metrics:**

- `plugin_load_failures_total` increases.
- `worker_ready_duration_seconds` increases.
- Number of `READY` workers decreases.

**Events:**

- `deployment_started`.
- `plugin_load_rejected`.
- `worker_state_changed` from `INITIALIZING` to `FAILED`.

**Traces:**

- Span `worker_startup`.
- Span `resolve_plugin`.
- Span `verify_signature`.
- Span `load_dependency`.
- Span `initialize_plugin`.

**Logs:**

- Plugin ID and version.
- Resolved path.
- Dependency name.
- Error category.
- Policy decision.
- Worker/process ID.

Metrics detect the incident; events mark milestones; traces break down the startup path; logs hold specific file or dependency details. Combining them distinguishes signature errors, missing dependencies, ABI mismatches, or permission issues.

## 22. Naming Conventions and Telemetry Schemas

Telemetry needs a stable schema so dashboards, alerts, and query tools do not break when implementations change.

A good schema should:

- Use consistent naming.
- Include units and descriptions for metrics.
- Use stable event names.
- Have clear field types.
- Distinguish event occurrence time from ingest time if needed.
- Version schemas when changes occur.
- Avoid embedding dynamic data in names.
- Avoid duplicate-meaning fields or multiple ways to represent the same state.

### 22.1. Event Time and Observed Time

- **Event time:** when the event actually occurred according to the emitter.
- **Observed/ingest time:** when the collector or backend received the data.

These two times can differ due to buffering, network delay, or clock skew. During investigation, know which field the backend sorts by.

### 22.2. Schema Evolution

When adding fields, changing types, or altering semantics:

- Preserve backward compatibility whenever possible.
- Set defaults for optional fields.
- Do not repurpose old fields with different meanings.
- Version the schema when necessary.
- Update dashboards and alerts on a planned schedule.
- Verify whether older consumers handle new fields cleanly.

## 23. Sampling, Cardinality, and Data Loss: Trade-Offs

Telemetry requires balancing detail, cost, and reliability.

| Decision | Benefit | Risk |
| --- | --- | --- |
| Log every request | Full per-request detail | High volume and cost |
| Sample traces | Reduces storage and ingest | May miss rare traces |
| Metric labels by request ID | Granular querying | Cardinality explosion |
| Large buffers | Tolerates slow exporters | Higher memory and potentially stale data |
| Drop telemetry under overload | Protects the application | Loss of investigative data |
| Keep all debug logs | High detail | Privacy and storage risk |

Policy should specify which data is highest priority under overload. Audit/security records may need higher durability than debug logs; aggregated metrics may need retention even when traces are sampled.

## 24. Top-Down Incident Investigation (Overview to Detail)

An investigation workflow can follow:

1. Start from an alert or metric showing symptoms.
2. Identify the time window, affected service, instances, and versions.
3. Compare nearby events: deployments, restarts, config changes, resource transitions.
4. Pick representative or error traces to find slow/failing spans.
5. Open logs by Trace ID, Request ID, or component ID.
6. If needed, capture profiles, thread dumps, or heap snapshots.
7. Compare before/after changes and verify hypotheses.
8. Document root cause, blast radius, and corrective actions.

~~~mermaid
flowchart TD
    A["Alert / symptom"] --> B["Metric: scope and timing"]
    B --> C["Event: nearby changes"]
    C --> D["Trace: operation / dependency"]
    D --> E["Log: details and error context"]
    E --> F["Profile / dump if needed"]
    F --> G["Verify root cause and impact"]
~~~

This is a helpful sequence, not a rigid rule. If a clear error log exists, you can start with logs; if a user provides a trace ID, you can open the trace first.

## 25. Common Observability Design Mistakes

- Writing only plain-text messages with no stable fields.
- Omitting request IDs or trace context.
- Using user IDs or request IDs as metric labels.
- Measuring only average latency while ignoring p95/p99.
- Creating overly tiny or meaningless spans.
- Logging the same exception at every layer, inflating volume.
- Logging secrets or sensitive payloads.
- Using unbounded telemetry queues.
- Having no metric for dropped telemetry counts.
- Failing to distinguish event time from ingest time.
- Omitting service version or deployment identity.
- Sampling traces without prioritizing errors or anomalous latency.
- Alerting on resource utilization without tying to service impact.
- Assuming a crashing process can always flush logs before exiting.
- Failing to test the pipeline when the collector/backend disconnects.

## 26. Common Misconceptions

**"Logs and events are the same thing."** No. An event is an occurrence with defined semantics; a log is a record/stream that may hold events, messages, or other diagnostic info.

**"Metrics tell you exactly which request failed."** Usually no. Metrics aggregate over time and dimensions; traces/logs are needed to investigate individual requests.

**"Traces are only for microservices."** No. Traces are valuable within a single process to break operations into spans and locate slow spots.

**"A trace is just a call stack."** No. Traces follow operations across time and boundaries; call stacks show frame state at a single instant.

**"If you have traces, you don't need logs."** No. Traces show paths and durations; logs typically hold specific error details and context.

**"If you have logs, you don't need metrics."** No. Per-occurrence log details do not replace aggregating trends, rates, and saturation.

**"An event is always an error."** No. Startup, shutdown, worker ready, config changes, or cache invalidations can all be normal events.

**"Collect as much telemetry as possible."** No. Volume, privacy, cardinality, and overhead can destabilize the system.

**"Metric labels can hold any dynamic value."** No. High cardinality can consume excessive backend memory and cost.

**"If the exporter fails, the application should stop."** Not necessarily. General telemetry typically fails open; audit or security workflows may require different policies.

**"Sampling just means dropping data randomly."** No. It can be biased toward errors, latency, priority, or policies; decisions should be designed to retain high-value investigative traces.

**"High CPU alerts always mean users are impacted."** No. Combine latency, throughput, queues, and error rates.

## 27. Self-Check Questions

**Scenario 1.** Error rates rise across the entire service. Which telemetry type best detects this trend?

Metrics, because they aggregate error rates over time. Traces and logs can then be used to investigate specific requests.

**Scenario 2.** A slow request traverses an API, database, and external service. You need to know which step spent the time. What should you use?

A trace with parent-child linked spans to break down time per step.

**Scenario 3.** A worker transitions from `READY` to `FAILED` after loading a plugin. Which data records the state transition milestone?

A runtime event. Logs can add detailed causes; metrics can count failed workers.

**Scenario 4.** An error log cannot be linked to any request or trace. What is missing?

Likely a request ID, correlation ID, or Trace ID/Span ID. Context must be propagated across relevant boundaries.

**Scenario 5.** A metric dashboard grows to millions of time series because every request has its own label. What is happening?

Cardinality explosion. Move individual IDs to logs/traces and keep metric labels to stable, bounded value sets.

**Scenario 6.** The collector stops working and the telemetry queue grows continuously. Why is this a runtime issue?

Instrumentation and exporters also consume memory, CPU, and threads. Queues need bounded policies, drop counters, and appropriate fail-open/fail-closed behavior.

**Scenario 7.** A trace cannot be linked across an asynchronous worker. What might be missing?

Trace context or correlation metadata was not propagated across the message/queue boundary, or context was lost when the task switched threads.

**Scenario 8.** A metric shows rising memory but does not identify the object or code path causing it. What additional data should be gathered?

Traces can identify the associated operation; allocation profiles or heap snapshots locate allocation sources and object retention; logs/events link it to lifecycle or deployment milestones.

## Summary

Logs record details of what happened; metrics numerically measure state and trends; traces describe the path and timing of an operation; events record discrete milestones or state transitions. They can be emitted from the same instrumentation point and correlated via timestamps, resource identity, request IDs, trace context, and versions, yet each serves a distinct investigative question.

An effective observability system requires instrumentation with clear semantics, stable schemas, context propagation, controlled sampling/cardinality/retention, and privacy protections. Telemetry also consumes resources, so it must use bounded buffers, drop policies, and metrics monitoring the collection pipeline itself. **When logs, metrics, traces, and events complement each other, operators can move from system-wide symptoms to specific requests, change milestones, and runtime root causes without guessing from a single data source.**
