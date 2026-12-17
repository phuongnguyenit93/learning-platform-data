# Attaching Observation Context to Processes, Threads, Tasks, and Requests

When a system fails, a single log line is rarely enough to explain what happened. One process can serve many requests; one request can traverse multiple threads, tasks, and services; a background job can continue after the originating request has ended. If logs record only messages without attaching appropriate identifiers and context, operators struggle to tell whether events belong to the same unit of work or separate ones.

Runtime observability requires binding data to the exact execution scope. **Process** identifies which execution instance emitted the event; **thread** identifies which OS execution thread carried it out; **task** describes a unit of work managed by a runtime or scheduler; **request** describes a business or communication request being processed. These scopes are related yet not identical: one request can cross multiple threads, one thread can handle many requests over time, and one task can continue running after the originating request has returned a response.

In the **RUNTIME_FUNDAMENTALS** module, this lesson treats runtime as the execution environment of programs and software in general, independent of a specific programming language. Different runtimes may name or expose context APIs differently, yet the shared principles are creating clear identifiers, propagating context cleanly across execution boundaries, bounding lifecycles, and connecting logs, metrics, and traces under one observation model.

## 1. Why Attach Observation Context?

### 1.1. Isolated Events Lack Correlation

Suppose a log records:

~~~text
Database timeout
Retrying operation
Request completed
~~~

Without context, we do not know:

- Do these three events belong to the same request?
- Did they happen in the same process or across services?
- Which thread or task performed the retry?
- Which request called the database?
- Did the request succeed after retrying or did only a substep finish?
- Did the error affect one tenant or many?

Context turns isolated log lines into a traceable sequence of events.

### 1.2. Runtimes Have Multiple Concurrent Execution Units

A server process can host many threads. Thread pools reuse threads across many requests. Asynchronous runtimes can run multiple tasks on the same thread or migrate a task across threads. A request can spawn child tasks, call external services, and receive callbacks later.

Therefore, a single identifier such as a thread ID cannot represent an entire request or unit of work.

### 1.3. Context Connects Observability Signals

Three common observation signals:

- **Logs:** discrete events with timestamps, severities, and contents.
- **Metrics:** measurements aggregated over time, such as request count, latency, or error rate.
- **Traces:** sequences of spans representing an operation's path across components.

Shared context links a log to a trace, a request to aggregated metrics, and a downstream service error back to an upstream request.

### 1.4. Context Serves Investigation and Operations

With clear identifiers and relationships, operators can:

- Find all events belonging to a request.
- Identify which process/container handled a request.
- Distinguish physical running threads from logical tasks.
- Track child tasks or background jobs.
- Measure latency segment by segment.
- Detect retries, timeouts, and cancellations.
- Compare behavior across instances or versions.

## 2. Process, Thread, Task, and Request Models

### 2.1. Process

A **process** is a program instance managed by the OS, typically with its own address space, process identity, resources, and lifecycle.

Process-level observation details may include:

- Process ID (PID) or process handle.
- Process start time.
- Executable/image identity.
- Host, node, or container identity.
- Runtime version and application version.
- Process role or service instance.
- Exit code and termination reason.

A PID is meaningful only within a host and a time span. The OS can reuse PIDs after a process exits. When storing long-term data, combine PID with host/container identity and process start time, or use a distinct process instance ID.

### 2.2. Thread

A **thread** is an execution stream managed by the OS or runtime. A thread has execution state and can be moved across CPU cores by the scheduler.

Observation details may include:

- Thread ID.
- Thread name if present.
- Containing process ID.
- States such as runnable, running, blocked, or waiting if exposed by the runtime/OS.
- CPU time or stack snapshots.
- Thread role such as worker, I/O, GC, or runtime service.

A thread ID is generally not a business identifier. Thread pools reuse the same thread across many requests; thread IDs therefore cannot replace request IDs.

### 2.3. Task

A **task** is a unit of work managed by a runtime, scheduler, or application. A task can be:

- An asynchronous operation.
- A job in a queue.
- A coroutine or fiber.
- A callback.
- A scheduled unit of work.
- A substep of a request.

A task is not necessarily pinned permanently to an OS thread. It can pause, await I/O, and resume on a different thread. Some runtimes assign task IDs; others lack stable IDs, requiring the application to generate an operation ID.

### 2.4. Request

A **request** is a unit of work received from a client or another component. A request may be an HTTP request, RPC call, message delivery, command, or business operation.

A request typically carries:

- Request ID or correlation ID.
- Trace ID and span ID if tracing is enabled.
- Authenticated caller/client identity.
- Operation/route or message type.
- Tenant or partition context if permitted for logging.
- Deadline, timeout, and cancellation state.
- Outcome and error classification.

One request can spawn multiple tasks and touch multiple processes/services. A request ID is unique only within its designed scope; across distributed systems, clear ID generation and propagation rules are essential.

### 2.5. Scopes Do Not Replace One Another

| Scope | Question Answered | Cannot Represent |
|---|---|---|
| Process | Which program instance? | A specific request or task |
| Thread | Which OS execution thread? | Logical work spanning threads |
| Task | Which runtime work unit? | An entire distributed request |
| Request | Which incoming request is being handled? | Physical processes/threads |
| Trace | What is the operation's path across spans? | User identity or permissions |
| Span | Which segment of work within the trace? | Entire process lifecycle |

## 3. What Is Context?

### 3.1. Execution Context

**Execution context** is the set of information bound to an execution unit at a given moment. It may include:

- Process or service instance identity.
- Thread or task identity.
- Request/correlation ID.
- Current trace ID and span ID.
- Operation name.
- Deadline and cancellation signal.
- Verified tenant or caller context.
- Environmental attributes needed for diagnostics.

Not every piece of information should go into every log or cross every boundary. Context must be minimal, purposeful, and compliant with data policies.

### 3.2. Static Context and Dynamic Context

- **Static context** rarely changes during a process lifecycle, e.g., service name, build version, host, or deployment region.
- **Dynamic context** changes per request/task, e.g., request ID, trace ID, operation, deadline, or tenant context.

Separating these avoids repeating static metadata on every line if the logging pipeline attaches resource attributes or process-level metadata automatically.

### 3.3. Context Is Not Global State

A global variable holding the current request ID breaks when multiple requests run concurrently. Request A can overwrite Request B's context, misattributing logs.

Context must bind to the proper execution flow: thread-local when execution truly stays on one thread; task-local or async context when tasks switch threads; explicit parameters when clear boundaries and testability are required.

### 3.4. Context Needs Trusted Sources

Some fields come from the operating platform, some from callers, and some are generated by the application. Distinguish:

- Platform/host-supplied metadata.
- Authentication-verified identity.
- Correlation IDs generated or accepted by the application per policy.
- Client-supplied headers or baggage.
- Runtime-observed attributes.

Never treat every field in context as verified truth.

## 4. Observation Identifiers

### 4.1. Process ID and Process Instance ID

PIDs are useful for linking application logs with OS events, yet they can be reused and are meaningful only per host. A random or unique process instance ID generated at each startup distinguishes restarts of the same service.

Record together:

- Service name.
- Host/node or container identity.
- PID.
- Process start time or process instance ID.
- Application/runtime version.

### 4.2. Thread ID and Thread Name

Thread IDs assist with stack, CPU usage, and deadlock diagnostics. Thread names help readers recognize roles. However, thread names can collide and thread IDs can be reused; do not use them as long-lived correlation keys.

### 4.3. Task ID

Task IDs distinguish work units within a runtime or application. If the runtime lacks stable task IDs, the application can generate an operation/task ID upon scheduling.

Record task IDs alongside parent task or request IDs when tasks originate from broader work.

### 4.4. Request ID and Correlation ID

A Request ID identifies a specific request. A Correlation ID links a group of related events or operations. In simple systems, the two IDs may match; in complex systems, one correlation ID can connect multiple requests or jobs.

Terminology varies across platforms. What matters is defining scope, uniqueness, origin, and propagation rules.

### 4.5. Trace ID and Span ID

A Trace ID identifies a trace consisting of multiple spans. A Span ID identifies a specific segment of work inside a trace. A span can reference a parent span to capture call or causal relationships.

Trace IDs retrieve the full path; span IDs pinpoint the exact work segment. Request IDs and trace IDs can be linked, though they do not have to share the exact same value.

### 4.6. Never Use IDs as Secrets or Permissions

Correlation IDs frequently appear in logs, headers, or trace backends. Never treat a guessable ID as proof of authorization. Knowing a request ID or trace ID must not grant permission to read data or control an operation.

## 5. Relationship Models Across Scopes

### 5.1. One Request Can Use Many Tasks

~~~text
Process P
  |
  +-- Request R1
  |     |
  |     +-- Task T1: validate
  |     +-- Task T2: query database
  |     +-- Task T3: call remote service
  |
  +-- Request R2
        |
        +-- Task T4: process message
~~~

One process can handle multiple concurrent requests. Each request can spawn multiple subtasks.

### 5.2. One Thread Can Serve Many Requests Over Time

~~~text
Worker thread W1
  time ---->
  [Request R1] [Request R7] [Request R9]

Worker thread W2
  time ---->
  [Request R2] [Request R3] [Request R8]
~~~

Thread pools reuse workers. Once a request finishes, the thread handles another request. The previous request's context must be cleared or replaced before the worker is reused.

### 5.3. One Task Can Switch Threads

~~~text
Task T
  |
  +-- starts on Thread A
  |
  +-- awaits I/O
  |
  +-- resumes on Thread C
  |
  +-- completes
~~~

Task context must follow the task or execution flow, independent of the initial thread.

### 5.4. One Request Can Traverse Multiple Processes

~~~text
Client
  |
  v
Gateway process
  |
  v
API process
  |
  +------> Database service
  |
  v
Worker process
  |
  v
Message broker
~~~

Each process has its own process identity. Request/trace context is propagated via protocol or message metadata to link events across processes.

### 5.5. Parent-Child vs. Causal Relationships

Not every related task is an active child task in execution terms. A job may be enqueued by a request and run minutes later on another worker. Record a `caused-by` relationship or link to the source trace/request rather than assuming the parent request is still alive.

## 6. Structured Logging

### 6.1. Structured Logs

Structured logs record events as named, typed fields rather than free-form string concatenation.

Example:

~~~json
{
  "timestamp": "2026-12-03T10:15:30.120Z",
  "severity": "ERROR",
  "message": "Database operation timed out",
  "service.name": "orders-api",
  "process.instance_id": "proc-7f2a",
  "process.pid": 4120,
  "thread.id": 18,
  "task.id": "task-91",
  "request.id": "req-a82",
  "trace.id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span.id": "00f067aa0ba902b7",
  "operation": "load-order",
  "duration_ms": 1200
}
~~~

Field names above are illustrative. Use a consistent schema across the entire system and follow your logging platform's conventions.

### 6.2. Log Events Instead of Hard-to-Query Sentences

An event should include:

- Timestamp.
- Severity.
- Event name or message.
- Service/process identity.
- Appropriate context IDs.
- Operation.
- Outcome or error classification.
- Duration if the event represents a completed operation.

You do not need to repeat every field on every line if the log pipeline automatically enriches process/resource metadata.

### 6.3. Correlation Fields

Commonly useful fields:

- `process.instance_id`
- `process.pid`
- `thread.id`
- `task.id`
- `request.id`
- `correlation.id`
- `trace.id`
- `span.id`
- `parent.span_id`

Choose fields based on query needs and system schema. Avoid creating multiple near-synonymous field names without clear definitions.

### 6.4. Error Logs Must Preserve Relationships

When a subtask fails, logs should include task ID, parent/request context, and trace/span if present. If errors are wrapped or propagated upward across layers, retain the root error cause and operation context rather than surfacing only a generic message at the top layer.

### 6.5. Avoid Useless Duplicate Logging

If every layer logs the exact same stack trace for a propagating error, log volume explodes and error counts skew. Log full details at the error-handling boundary or retry/fail decision point, while intermediate layers emit concise correlated events.

### 6.6. Context Does Not Replace Event Content

A log carrying a trace ID whose message omits what operation occurred remains hard to understand. Context links events; event names, operations, and error classifications still need to be clear.

## 7. Metrics and Context Labels

### 7.1. Metrics Measure Aggregated Behavior

Metrics are typically aggregated by service, operation, status, or a few stable dimensions. Examples:

- Request count.
- Error count.
- Request duration histogram.
- Active task count.
- Queue depth.
- Worker utilization.
- Runtime pause duration.
- Process memory and CPU usage.

### 7.2. Do Not Attach Unique IDs as Metric Labels

Request IDs, trace IDs, span IDs, task IDs, or user IDs have very high cardinality. Using them as metric labels scales time series with request volume, exhausting metrics memory, CPU, or quotas.

Granular IDs belong in logs and traces. Metrics should use bounded dimensions like service, operation, status class, region, or workload type.

### 7.3. Scope Metric Context Properly

Process-level metrics such as RSS, CPU time, or thread count should carry process/service instance metadata. Request-level metrics such as latency should aggregate by operation/status, without generating a separate series per request.

### 7.4. Histograms and Percentiles

Latency histograms enable aggregating distributions and estimating percentiles in suitable backends. Choose buckets/ranges matching SLOs; a single average hides tail latency.

### 7.5. Metrics Are Not Traces

Metrics show trends or aggregate levels; traces help investigate a single operation. Never try to cram an entire per-request path into metric labels.

## 8. Distributed Tracing and Span Context

### 8.1. Traces and Spans

A trace is a collection of spans associated with an operation across one or more components. A span describes a segment of work with start/end timestamps and dedicated metadata.

~~~text
Trace R
  |
  +-- Span A: API request
        |
        +-- Span B: database query
        |
        +-- Span C: remote service call
              |
              +-- Span D: downstream processing
~~~

### 8.2. Parent-Child Relationships

Child spans are typically created when an operation invokes or initiates another operation. Parent span ID expresses the structural link within the trace. Asynchronous work may use span links instead of parent-child if the relationship is not a direct call stack.

### 8.3. Context Propagation

When calling another service, clients pass trace context via protocol headers or metadata. The receiving service starts a new span linked to the propagated context per tracing rules.

Not all protocols share the same headers; adopt standard formats and handle missing or invalid incoming contexts gracefully.

### 8.4. Trace Context Is Not Authorization Context

Trace context exists solely for correlation and tracing. It does not prove caller authentication, grant permissions, or substitute for credentials.

### 8.5. Sampling

Systems may sample traces to lower storage and processing costs. Head sampling decides early; tail sampling can decide after observing more attributes or the final trace outcome.

Sampling means not every request has a full stored trace. Consequently, request IDs and well-scoped logs/metrics remain essential when a trace is absent.

### 8.6. Spans Must Not Stay Open Arbitrarily Long

A span should represent an operation with clear duration and semantics. Never open a span for an entire process lifetime or keep a request span open for hours merely because a background job was spawned by that request. For work continuing after the request, create a separate trace/span and link back to the source context.

## 9. Propagating Context Across Threads and Tasks

### 9.1. Synchronous Calls

In synchronous calls, context can flow down the call stack or via thread execution context. Logs inside callee functions see the active context when the runtime supports it.

### 9.2. Thread-Local Context

Thread-local storage attaches data to a thread. It works when an operation executes continuously on the same thread, but carries risks:

- Thread pools reuse threads for other requests.
- Stale context leaks if not cleared.
- Async tasks resume on different threads.
- Callbacks may execute under unexpected contexts.

Use thread-local storage only when lifetimes and scheduling semantics align.

### 9.3. Async/Task-Local Context

Runtimes may provide async-local, task-local, or execution context captured when continuations are created. This keeps context following the logical task across thread switches.

However, propagation may not cross every boundary automatically—especially native callbacks, custom schedulers, detached threads, or external queues.

### 9.4. Explicit Context Parameters

Passing context as an explicit parameter makes dependencies visible and testable:

~~~text
handleRequest(request, context)
  -> loadData(id, context)
  -> callService(data, context)
~~~

This adds parameters yet avoids hidden ambient global state and clarifies exactly which context is passed.

### 9.5. Capture and Restore

When submitting work to a scheduler, the runtime may capture the current context and restore it when the task executes. Clarify:

- Which fields are captured?
- Is context copied or shared by reference?
- Which fields are mutable?
- Is context restored/cleared upon task completion?
- Do child tasks receive isolated contexts?

If context is a mutable object shared across concurrent tasks, tasks can overwrite each other's fields.

### 9.6. Cleanup on Task Completion

Context needs a clear lifecycle. When a task completes, cancels, or fails, the runtime/application must finish spans, clear ambient context per runtime mechanics, and prevent reused workers from carrying stale context from prior tasks.

## 10. Context Propagation Across Queues and Background Jobs

### 10.1. Queues Create a Time Boundary

A request may enqueue a job and return immediately. A worker processes the job later, potentially on a different process and host.

~~~text
Request R
   |
   v
Producer process
   |
   +-- publish message + context metadata
             |
             v
          Queue
             |
             v
       Worker process
             |
             v
        Background job
~~~

### 10.2. Metadata to Propagate

Messages can carry:

- Message/job ID.
- Correlation ID.
- Trace context or span link.
- Operation type.
- Creation timestamp.
- Deadline/expiry if applicable.
- Verified tenant context required for the job.

Never serialize full request objects, credentials, or sensitive context into messages solely for tracing.

### 10.3. Job ID Differs from Request ID

One request can create multiple jobs; one job can be retried multiple times. Job ID identifies the durable work unit; attempt ID identifies one execution attempt; request/correlation ID links the job back to its originator.

### 10.4. Retries and Duplicate Deliveries

Messages may be redelivered. Each attempt should record an attempt number or delivery count if provided by the broker. Keep the job ID/correlation ID to connect attempts, while creating a fresh span per attempt to measure individual attempt latency and errors.

### 10.5. Context Can Expire

The original request may have ended or its deadline expired by the time a worker picks up the job. Background jobs need their own deadlines and policies; do not blindly copy the old request timeout if the job is designed to run independently.

### 10.6. Detached Work

If an application launches background tasks unmanaged by the request lifecycle, decide:

- Should the task continue if the client disconnects?
- Who owns cancellation?
- Should the task drain on shutdown?
- Which trace links the task?
- Is the job backed by a durable queue?

A detached task must not accidentally retain mutable request context or expired resources.

## 11. Context Propagation Across IPC and Networks

### 11.1. Process Boundaries

Thread-local or task-local context does not automatically cross process boundaries. To link events across two processes, context must be serialized into protocol/header/message metadata.

### 11.2. Select Allowed Fields

Propagate only fields needed for correlation and operation:

- Trace context.
- Request/correlation ID.
- Operation name or message type.
- Deadline if supported by the protocol.
- Verified caller/tenant context when required by business logic.

Do not transmit stack snapshots, full environments, or credentials inside observation context.

### 11.3. Validate Incoming Context

Context sent by remote callers can be missing, malformed, or crafted to cause overload. Receivers should:

- Validate format and length.
- Bound field/baggage counts.
- Never trust unverified fields for authorization.
- Generate fresh context per policy when incoming context is invalid.
- Avoid logging raw unbounded values.

### 11.4. Header Propagation

HTTP/RPC middleware can extract and inject trace context. Middleware must run at clear boundaries, avoiding multiple layers creating conflicting new traces or overwriting parent context incorrectly.

### 11.5. Context Across Gateways

A gateway may accept external requests and start a new trace, or continue upstream trace context per policy. For public traffic, evaluate trust in incoming trace context and prevent external callers from arbitrarily controlling internal fields.

### 11.6. Custom Message Protocols

For internal protocols, define context fields explicitly in the envelope/schema with clear versioning. Do not rely on implicit headers or process environment variables, as those do not travel naturally with messages.

## 12. Context Propagation and Cancellation/Deadlines

### 12.1. Deadlines Are Part of Execution Context

A deadline marks the timestamp after which results are no longer useful or an operation must halt per contract. It differs from per-step timeouts.

### 12.2. Propagate Remaining Budget

If a request has an overall deadline, each downstream dependency call should receive the remaining time budget rather than an overly long independent timeout. This prevents expired requests from continuing to tie up threads, sockets, or connections.

### 12.3. Cancellation Context

A cancellation signal indicates work no longer needs to continue. It can originate from:

- Client disconnect.
- Deadline expiration.
- Parent task cancellation.
- Service shutdown.
- Operator stopping a job.

Not every task should abort immediately; some operations must finish transactions or clean up safely.

### 12.4. Observability of Cancellations

Logs/traces should distinguish:

- Timeout.
- Explicit cancellation.
- Client disconnect.
- Parent cancellation.
- Shutdown cancellation.
- Operation rejected before starting.

Do not collapse all of these into a generic error if the system analyzes retries and SLOs.

### 12.5. Deadline Is Not Start Time

Request creation timestamp, processing start timestamp, and deadline are three distinct concepts. Preserve exact semantics and use monotonic clocks for measuring elapsed durations within a process where appropriate.

## 13. Context and Identity: What Must Not Be Conflated

### 13.1. Correlation ID Is Not User Identity

Request IDs, trace IDs, or task IDs only identify work. They do not prove who sent a request or who is authorized to act.

### 13.2. Tenant ID Requires a Trusted Source

Tenant IDs may be needed for grouping metrics/logs or routing. If a client supplies a tenant ID, the application must verify the user/service is authorized for that tenant before treating it as authenticated context.

### 13.3. Service Identity vs. End-User Identity

A service may call a database with a shared service account while serving requests from many end users. Keep verified end-user context at the application layer for auditing or authorization; never confuse service credentials with user identity.

### 13.4. Never Put Credentials in Baggage

Trace baggage or context metadata can traverse many services and persist in tracing backends. Never store access tokens, passwords, private keys, or sensitive data in baggage.

### 13.5. Context Does Not Replace Business Auditing

Traces show where an operation went and how long it took. Business audits must record which actor performed which business action on which resource and with what outcome. The two goals can link together, yet neither replaces the other.

## 14. Context Schemas and Naming Conventions

### 14.1. Unified Schema

Services should standardize field names and semantics. For instance, `request.id` at the gateway and worker must mean the same thing; a task ID should not be stuffed into `request.id` merely because a logging system has only one ID column.

### 14.2. Core Fields

| Group | Example Fields | Scope |
|---|---|---|
| Service | `service.name`, `service.version` | Service |
| Deployment | `environment`, `region`, `deployment.id` | Deployment |
| Process | `process.instance_id`, `process.pid`, `process.start_time` | Process |
| Thread | `thread.id`, `thread.name` | Thread |
| Task | `task.id`, `task.parent_id`, `task.type` | Task |
| Request | `request.id`, `correlation.id`, `operation` | Request |
| Trace | `trace.id`, `span.id`, `parent.span_id` | Trace/span |
| Timing | `timestamp`, `duration`, `deadline` | Event/operation |
| Result | `status`, `error.type`, `outcome` | Operation |

Field names are illustrative. When adopting a telemetry platform's standard schema, follow that platform's official conventions.

### 14.3. Cardinality

A field may have varying numbers of distinct values:

- Low cardinality: status class, operation type, region.
- Medium cardinality: service instance, deployment version.
- High cardinality: request ID, trace ID, user ID, raw URL.

High-cardinality fields fit logs/traces well, yet are dangerous as metric labels or unbounded index keys.

### 14.4. Optional Fields and Missing Context

Not every event has a request ID. Startup logs, GC events, background maintenance, or process crashes may carry only process context. Schemas should allow fields to be absent rather than assigning a fake shared placeholder ID across events.

### 14.5. Schema Versioning

When renaming fields or altering semantics, maintain versioning or migration policies. If one service uses `request.id` for inbound requests while another uses it for job IDs, correlation queries can return wrong results despite identical field names.

## 15. Clocks, Timestamps, and Event Ordering

### 15.1. Wall Clock

A wall clock provides calendar time as reported by the system. It is useful for displaying timestamps and comparing events across hosts, yet can be adjusted by time synchronization or administrative operations.

### 15.2. Monotonic Clock

A monotonic clock moves forward steadily and suits measuring elapsed durations within a single clock domain. It does not necessarily map directly to calendar time.

Latency measurements should use a monotonic clock or appropriate timer API; log timestamps typically use wall clocks.

### 15.3. Clock Skew

Multiple hosts can have skewed clocks. A distributed trace may show timestamps slightly out of causal order even when parent-child relationships are accurate.

Synchronize clocks appropriately, yet never assume absolute timestamps alone guarantee exact ordering between two machines.

### 15.4. Causality and Event Ordering

To understand order, combine:

- Parent/child span relationships.
- Message IDs and enqueue/dequeue events.
- Sequence numbers if present.
- Process-local monotonic durations.
- Wall-clock timestamps.

A single timestamp alone is insufficient to prove causality.

### 15.5. PID and Thread ID Reuse

PIDs and thread IDs can be reused. When analyzing historical logs, combine host identity, process instance ID, start time, and event timestamp to avoid conflating two distinct processes/threads.

## 16. Context Lifecycle and Context Leakage

### 16.1. Context Is Created at Boundaries

Request context is typically created or extracted at ingress boundaries. Process context is created at startup. Task context is created when work is scheduled. Span context is created when an instrumented operation begins.

### 16.2. Context Must End on Time

When a request/task/span finishes:

- Record the outcome.
- Record the duration.
- End the span.
- Clear ambient context per runtime mechanics.
- Release associated resources.
- Prevent stale context from affecting subsequent operations.

### 16.3. Context Leakage in Thread Pools

If Request A sets a request ID in thread-local storage without clearing it, the worker may handle Request B and log with A's ID. This is a severe correlation bug because logs look valid while linking to the wrong request.

Use scopes/bindings with cleanup in `finally` blocks or runtime-managed context propagation APIs.

### 16.4. Context Leakage Across Tasks

A task might capture a reference to a mutable parent context. If the parent mutates fields or finishes, the child task may observe unexpected state. Use immutable snapshots or copy only allowed fields.

### 16.5. Detached Tasks and Context Retention

Background tasks can retain references to request objects, user data, or large payloads longer than needed. Pass only fields required by the job; avoid capturing entire request contexts unintentionally.

### 16.6. Shutdown

When a process shuts down, the runtime may drain tasks, cancel tasks, or terminate immediately. Context should record shutdown reasons and job outcomes to avoid confusing shutdown cancellations with normal business failures.

## 17. Sampling, Cardinality, and Observability Cost

### 17.1. Observability Has a Cost

Every log, span, attribute, and metric consumes CPU, memory, network, and storage. Logging every event at high verbosity can slow down the system or cause resource exhaustion.

### 17.2. Targeted Sampling

You can:

- Sample a fraction of normal traces.
- Retain traces with errors.
- Retain high-latency traces via tail sampling.
- Temporarily raise sampling during incidents.
- Reduce verbosity for ultra-high-volume operations.

Policies must balance investigative capability and cost.

### 17.3. Cardinality Control

Do not place raw user inputs, full URLs, request IDs, or variable exception messages into metric labels. Normalize operation names, route templates, and error types into bounded sets.

### 17.4. Log Levels

Debug/trace logs help during investigations, yet should not remain permanently enabled across all instances if volume is huge. Use dynamic log levels with access control, time limits, and auditing.

### 17.5. Redaction and Data Minimization

Context may hold emails, account IDs, IPs, tenants, or sensitive data. Collect only necessary fields, mask/hash per policy, and restrict retention/access.

### 17.6. Sampling Must Not Break Auditing

Telemetry sampling can drop traces, yet mandatory business/security audits per policy must never be dropped under the same sampling rules. Separate cost-optimized telemetry from retention-mandated audit records.

## 18. Observing Context Alongside Process and Runtime Health

### 18.1. Process-Level Signals

At the process level, observe:

- Uptime and restart counts.
- CPU time and utilization.
- RSS/working set and native/managed memory if applicable.
- Thread count and runnable/blocked states.
- Open file descriptors/handles.
- Runtime version and application version.
- GC/JIT/runtime pauses if applicable.
- Exit codes and termination reasons.

### 18.2. Thread-Level Signals

Thread diagnostics may include:

- Thread count by role.
- Per-thread CPU time if supported by the OS.
- Stack dumps.
- Blocked/waiting durations.
- Lock contention.
- Thread creation failures.

Avoid capturing continuous stack dumps in production if overhead or stack contents pose sensitivity risks.

### 18.3. Task-Level Signals

Task metrics:

- Active/runnable/waiting task counts.
- Queue wait time.
- Execution duration.
- Retry/attempt counts.
- Cancellation counts.
- Task failure types.
- Parent task or originating request.

High task counts can stem from queue backlogs, task leaks, or inappropriate concurrency policies.

### 18.4. Request-Level Signals

Request telemetry:

- Request rate.
- Latency distribution.
- Error rate.
- Timeout/cancellation rate.
- Operation/route.
- Request size class.
- Trace/correlation IDs in logs/traces.

Never turn each request into a separate metric time series.

### 18.5. Linking Process Health to Request Symptoms

If P99 rises, inspect concurrently:

- CPU throttling or run queues.
- GC pauses or memory pressure.
- Thread pool saturation.
- Task queue depth.
- Connection pool waits.
- Downstream span durations.
- Process restarts or deployment events.

Context and multi-scope telemetry identify whether request symptoms originate in the process, scheduler, or dependency.

## 19. Composite Example: A Request Traversing an API and Background Worker

A client sends a report generation request. The API authenticates the caller, saves a job to a queue, and returns a job ID. A worker receives the message, loads data from the database, calls a file generation service, and saves the result.

### 19.1. Ingress

The gateway or API creates a request ID and trace context. Process identity, service version, and request operation are attached to logs. User identity is added only after authentication succeeds.

### 19.2. API Processing

The API creates spans for request validation and job enqueueing. Subtasks carry appropriate task IDs or span IDs. When publishing the message, the producer embeds job ID, correlation ID, and trace context per schema.

### 19.3. Worker Receiving the Job

The worker process has its own process instance ID. Upon receiving the message, it creates an attempt ID and a new span; the trace can link to the producer via parent context or span links per queue semantics.

### 19.4. Downstream Calls

The worker creates spans for database queries and report service calls. Every error log includes trace ID, span ID, job ID, and attempt ID. Metrics aggregate solely by operation, outcome, and service—never creating labels per job ID.

### 19.5. Retries

If the report service times out, the worker logs the attempt failure and retries per policy. Job ID/correlation stays constant to link attempts; each attempt gets its own span and explicit attempt number.

### 19.6. Completion

The worker records the job outcome, duration, and result reference. The API can be polled using the job ID. The initial request trace and job trace are linked, while the job maintains an independent lifecycle from the HTTP request.

~~~text
Client request
    |
    v
API process / Request R
    |
    +-- Trace A: receive + validate
    |
    +-- publish Job J + context
                |
                v
              Queue
                |
                v
Worker process / Attempt 1
    |
    +-- Trace B: process job (linked to Trace A)
    |       |
    |       +-- Span: database
    |       +-- Span: report service
    |
    +-- retry if policy allows
    |
    v
Job outcome + result reference
~~~

## 20. Common Context and Observability Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using thread ID as request ID | Cannot follow requests across threads | Generate dedicated request/correlation IDs |
| Using PID as unique process instance | Conflates processes after PID reuse | Combine host, start time, or instance ID |
| Storing request ID in global mutable variable | Concurrent requests overwrite context | Use proper task/thread scope or pass explicitly |
| Failing to clear thread-local | Old request context leaks into new requests | Clean up scope on every exit path |
| Assuming tasks stay on one thread | Context lost when scheduler switches threads | Use async/task context or explicit propagation |
| Not propagating context across queues | Worker logs cannot link back to originating request | Include correlation/trace metadata in messages |
| Using request ID as job ID | Cannot distinguish multiple jobs and attempts | Separate request, job, and attempt identities |
| Using trace ID for authorization | Leaked or spoofed IDs become permissions | Base authorization on verified identity |
| Putting trace ID in metric labels | Cardinality grows without bound | Keep IDs in logs/traces; use stable dimensions in metrics |
| Storing secrets in baggage | Credentials spread across services and backends | Propagate minimal metadata only, never secrets |
| Holding request span open for long jobs | Long, hard-to-read traces and resource cost | Trace jobs separately, linked to originating request |
| Treating clock timestamps as absolute order | Distributed timelines break due to clock skew | Use parent/link, sequences, and monotonic durations |
| Free-text logs only | Hard to query and correlate | Structured logging with consistent schema |
| Logging identical stack traces at every layer | Huge log volume, skewed error counts | Choose clear boundaries for full error logging |
| Applying telemetry sampling to audits | Mandatory records lost | Separate telemetry sampling from audit policy |
| Overstuffing context with data | Higher cost and privacy risk | Enforce data minimization and bounded schemas |

## 21. Workflow for Designing Context Propagation

1. **Enumerate scopes.** Process, thread, task, request, trace, job, and attempt.
2. **Define identities.** What does each ID identify, who generates it, and how long does it live?
3. **Design schema.** Field names, data types, optionality, and versioning.
4. **Identify boundaries.** Threads, schedulers, queues, IPC, networks, and processes.
5. **Choose propagation mechanisms.** Explicit parameters, task-local, middleware, or message metadata.
6. **Define trust.** Which fields are platform-issued, caller-sent, or application-verified?
7. **Manage lifecycles.** Capture, restore, finish, clear, and cleanup.
8. **Link telemetry.** Ensure logs, metrics, traces, and runtime health use the right scopes.
9. **Bound cardinality.** Never use unique IDs as metric labels.
10. **Protect privacy.** Never propagate secrets or unnecessary sensitive data.
11. **Handle async/jobs.** Separate request, job, attempt, and trace lifecycles.
12. **Test failure modes.** Missing/malformed context, cancellations, retries, thread reuse, and process restarts.
13. **Monitor overhead.** Measure costs of logs, spans, propagation, and sampling.

## 22. Implementation Checklist

- Does every process have a service identity and a process instance identity?
- Is PID combined with host/container and process start time?
- Are thread IDs restricted to thread-level diagnostics?
- Do tasks have stable IDs or operation contexts?
- Do request IDs, job IDs, and attempt IDs have distinct semantics?
- Are trace IDs/span IDs generated and propagated per a unified standard?
- Does context propagate across thread pools and async continuations?
- Do worker threads clean up context before reuse?
- Do queue messages carry required correlation metadata?
- Is context across IPC/network validated and bounded?
- Are deadlines/cancellations propagated per contract?
- Is trace context kept strictly separate from authentication/authorization?
- Is metric label cardinality controlled?
- Do logs/traces apply appropriate redaction and retention?
- Do background jobs maintain separate lifecycles and traces?
- Are timestamp/clock semantics properly understood?
- Is there correlation across runtime, OS, application, and deployment events?

## 23. Self-Check Questions

**Question 1.** Why can a thread ID not replace a request ID?

**Answer:** A thread pool thread can serve multiple requests over time, and one request can move across multiple threads. A thread ID only identifies an OS execution thread.

**Question 2.** How does a task differ from a thread?

**Answer:** A task is a logical unit of work managed by a runtime/scheduler; it can pause and resume on a different thread.

**Question 3.** What confusion can a Process ID cause?

**Answer:** PIDs can be reused after a process terminates, so combine them with host identity and process start time or an instance ID.

**Question 4.** Must Request ID and Trace ID be identical?

**Answer:** No. Request ID identifies a request per the application contract; Trace ID identifies a trace composed of spans. They can be linked together.

**Question 5.** How does structured logging help context?

**Answer:** It stores context in explicitly named and typed fields, making queries and event correlation far more reliable.

**Question 6.** Why avoid using Trace ID as a metric label?

**Answer:** Each trace ID is typically unique, creating huge cardinality and inflating time-series storage and processing costs.

**Question 7.** What risk does thread-local storage carry in thread pools?

**Answer:** If not cleared, context from a previous request can leak into the next request executed by the same worker.

**Question 8.** Why do async tasks need task-local or explicit context?

**Answer:** Tasks can switch threads during await/resume, so plain thread-local storage cannot guarantee context stays with the logical task.

**Question 9.** When a request spawns a background job, should the request span remain open until the job finishes?

**Answer:** Usually no. The job has its own lifecycle; create a separate trace/span for the job and link it to the originating request via context or span links.

**Question 10.** Can trace context be used to grant permissions?

**Answer:** No. Trace context only supports correlation; authentication and authorization must rely on verified identities and policies.

**Question 11.** Why validate context arriving from a network or queue?

**Answer:** Context can be missing, malformed, oversized, or crafted by untrusted callers; bound it and never treat unverified fields as fact.

**Question 12.** How are wall clocks and monotonic clocks used differently?

**Answer:** Wall clocks provide calendar timestamps; monotonic clocks suit measuring elapsed durations because they do not jump backward or forward like calendar time.

**Question 13.** Can trace sampling replace audit handling?

**Answer:** No. Telemetry can be sampled to reduce cost; mandatory audit records must follow dedicated retention policies.

**Question 14.** What data should be correlated when investigating rising P99?

**Answer:** Request traces/spans, process identity, CPU/memory/GC, thread/task queues, connection pools, downstream latency, and deployment events in the same time window.

## 24. Conceptual Summary

Processes, threads, tasks, and requests are distinct execution scopes. A process identifies a program instance; a thread identifies an OS execution thread; a task identifies a logical unit of work managed by a runtime/scheduler; a request identifies an incoming call from a caller. Traces and spans describe an operation's path across components. These IDs must retain distinct semantics and cannot substitute for one another.

Context must follow the true execution flow. Thread-local storage can fit synchronous execution yet falls short for tasks switching threads; async/task-local or explicit propagation fits better depending on the runtime. Across queues, IPC, or networks, context must be serialized, validated, and bounded. Background jobs should have separate identities and lifecycles linked to the originating request rather than holding request context indefinitely.

Structured logs and traces can carry granular IDs for correlation; metrics should use bounded-cardinality dimensions. Context is not security identity, traces are not authorization, and correlation IDs are not credentials. Manage lifecycles, cleanup, clock semantics, privacy, and sampling so telemetry remains both useful and cost-controlled. This forms the foundation for attaching observation context to processes, threads, tasks, and requests across program and software runtimes in general.
