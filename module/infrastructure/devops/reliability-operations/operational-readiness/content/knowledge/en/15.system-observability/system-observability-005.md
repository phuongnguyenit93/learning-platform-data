# Maintaining Correlation IDs Across Synchronous and Asynchronous Steps

A user request rarely passes through only one function or one service. It may traverse an API gateway, authentication service, business service, database, message broker, worker, payment system, and reconciliation job. Some steps complete immediately within a request-response chain; others execute later via queues, schedulers, or batch jobs. When an incident occurs, operators need to connect these traces to answer: where did the request start, which components did it traverse, which message was generated, which worker processed it, and which transaction does the final outcome belong to.

Correlation identifiers and trace context maintain that relationship. However, a single identifier cannot replace every identifier type. A trace ID describes a distributed trace; a span ID identifies an operation within a trace; a request ID identifies a single call at the API boundary; a business correlation ID connects steps of the same business process; a message ID identifies a message; a job ID identifies a long-running task. Proper design must specify what each ID is for, where it is generated, which boundaries it crosses, where it is stored, and how much it can be trusted.

## 1. Purpose of Correlation and Context Propagation

Correlation is the ability to link related events, requests, logs, spans, and tasks to investigate a journey. Context propagation is passing the required contextual information from one component to another across both synchronous and asynchronous calls.

A good design should enable operators to:

- Locate all activity belonging to a request or business operation.
- Connect logs with traces and metric exemplars where supported by the platform.
- Track a message from producer publish to consumer processing.
- Link retries, redeliveries, and dead-letters back to the original work.
- Identify which step produced an error, which timed out, and which completed.
- Distinguish independent requests calling the same service from multiple steps belonging to the same process.
- Investigate after process restarts or when work is handled by another worker.
- Trace without exposing sensitive data or allowing callers to spoof identity.

Correlation does not by itself guarantee business correctness, idempotency, or access control. A message carrying a valid trace ID can still be processed twice; a valid correlation ID does not prove the caller is authorized to perform the operation. Those mechanisms must be designed separately and linked to telemetry.

## 2. Distinguish Identifier Types

Do not use a single field named `id` for every purpose. Each identifier has its own lifecycle and scope.

| Identifier | Purpose | Typical Scope |
|---|---|---|
| Trace ID | Group spans belonging to a distributed trace | A trace or observed journey |
| Span ID | Identify a specific operation/span | A span within a trace |
| Request ID | Identify a single request at a boundary | One HTTP/RPC call |
| Correlation ID | Link activities belonging to the same business flow or workflow | Can span multiple requests and jobs |
| Message ID | Identify a specific message | One message across brokers and redeliveries |
| Job/Task ID | Identify long-running work | From job creation until completion/cancellation |
| Idempotency key | Prevent a logical operation from creating duplicate side effects | One business operation within a defined window |
| Session ID | Link activity within a session | One session, per security policy |

These IDs can appear together in logs or traces, but should not be assigned the same value merely for convenience.

### Trace ID and Span ID

A Trace ID groups spans describing a trace. A Span ID identifies an operation such as handling an HTTP request, querying a database, or publishing a message. Each span typically has a parent span or link relationships to other spans. Trace ID is not a business transaction ID and should not be used as a business key.

Under W3C Trace Context, the `traceparent` header carries version, trace ID, parent ID, and trace flags. Illustrative format:

~~~text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

This is observability context, not a credential. Never use trace IDs or trace flags to decide access permissions, tenant ownership, or business outcomes.

### Request ID

A Request ID is usually generated or normalized at the API gateway/edge to identify a single call. If a client sends an ID, the gateway must enforce policy on length, allowed characters, and trust. For requests without a valid ID, the gateway can generate a new one. Request IDs are useful for finding logs of a specific call, though one workflow may generate multiple independent requests, each with its own request ID.

### Business Correlation ID

A Business Correlation ID links multiple steps of a business process, such as creating an order, confirming payment, updating shipping, and sending notifications. It can outlive a single trace and span multiple separate traces. This value should be generated where the business operation starts or derived from a normalized business identifier, depending on policy.

Do not use emails, phone numbers, card numbers, access tokens, or personal data as correlation IDs. Prefer random codes or internal identifiers carrying no sensitive meaning.

### Message ID and Idempotency Key

A Message ID identifies a specific message instance. If a broker redelivers a message, the message ID is usually preserved so consumers recognize redelivery, depending on broker semantics. An Idempotency Key identifies a logical operation that may be retried across multiple requests or messages. Two messages with different IDs may represent the same business operation if a producer regenerates the message; therefore, message ID cannot substitute for an idempotency key in all cases.

## 3. Choose Generation Points and ID Ownership Rules

Each ID type needs a clear owner and generation rule. If every service generates a new correlation ID, the chain breaks. If every service blindly trusts external IDs without validation, callers can cause collisions, pollute investigations, or inject unwanted data into logs.

Reference rules:

- Edge/gateway creates an internal request ID if missing or if the external ID fails policy.
- Instrumentation generates trace IDs and span IDs via the tracing SDK.
- The business service creates a business correlation ID when starting a new workflow if the caller has not provided a trusted business ID.
- The producer creates a message ID for each logical message and attaches the business correlation ID along with trace context.
- The job scheduler creates a job ID per run; child steps preserve that job ID.
- The consumer preserves the received message ID and correlation metadata while creating a new span for processing.
- The idempotency key is generated per the operation contract and kept stable across retries.

### Preserve or Generate New?

Not every boundary must preserve all IDs. For example:

- A new user request gets a new request ID.
- A request may start a new trace or continue a trace passed by a trusted caller.
- When a business flow emits a message, the business correlation ID is preserved, a new message ID is created, and trace context is propagated per messaging instrumentation.
- When a scheduled retry runs the next day, the job attempt can have a new span/trace while still referencing the original business correlation ID and job ID.
- A batch processing multiple messages can have one trace for the batch and link to each message's context via span links, rather than assuming all messages share a single parent.

Rules must be documented so operators understand why IDs match or differ across steps.

## 4. Propagate Trace Context Across Synchronous Calls

For synchronous HTTP/RPC, context is typically passed via protocol metadata or headers. Automatic framework instrumentation can create client/server spans and inject/extract context. If implementing manually, use standard tracing libraries instead of custom string concatenation for headers.

### HTTP

A typical HTTP flow:

1. The gateway receives the request, validates or generates a request ID per policy.
2. Tracing instrumentation creates a server span or continues valid context from the caller.
3. The service processes the request and logs with trace ID, span ID, and request ID.
4. When calling a downstream service, client instrumentation creates a child span and injects trace context into the request.
5. The downstream service extracts context, creates a server span, and continues the trace.
6. Responses/errors are recorded on spans; request ID and business correlation ID are preserved per convention.

The `traceparent` and `tracestate` headers belong to W3C Trace Context. Internal correlation headers like `X-Request-ID` or `X-Correlation-ID` are organizational conventions, with no single mandatory universal name. Avoid sending multiple headers with the same meaning but different values.

### RPC

For gRPC or other RPC frameworks, trace context is typically passed via metadata/interceptors. Verify that both client and server interceptors are enabled on all critical services. For streaming RPCs, connection-level context and per-message context may require separate rules if multiple independent operations run over the same stream.

### Internal Calls Within the Same Process

When code crosses thread pools, executors, or callbacks, context can be lost if the framework does not propagate it automatically. Use the tracing library's context propagation mechanism or executor wrappers. Avoid storing context in global or static mutable variables, because concurrent requests can overwrite each other's context.

### Verify Trace Continuity

A synchronous trace can be considered continuous when related spans share the same trace ID and have logical parent-child relationships. Do not check trace ID alone: span IDs must be unique within the trace, timestamps must be logical, and errors/latency must attach to the correct span. If a service unexpectedly starts a new trace, identify the cause: context was not extracted, instrumentation is disabled, or a trust boundary intentionally started a new trace.

## 5. Propagate Context Across Message Brokers

Asynchrony changes context lifecycles. A producer may finish its request before a consumer starts processing the message. Consumers may run on different hosts, processes, or hours later. Therefore, correlation metadata must be stored with the message or message envelope so it does not depend on producer memory.

### Place Metadata in Message Headers/Envelopes

A message may carry metadata fields such as:

~~~json
{
  "message_id": "msg-7f3a",
  "correlation_id": "flow-91c2",
  "causation_id": "msg-6a10",
  "job_id": null,
  "schema_version": 2,
  "traceparent": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
}
~~~

This is a conceptual example. Field names and header/body placement depend on the broker, serializer, and organizational contract. Trace context is typically passed in message headers via messaging instrumentation; business metadata such as correlation ID, message ID, and causation ID needs a stable contract. Never place secrets, access tokens, or sensitive payloads in headers.

### Producer

Producers should:

- Generate a stable message ID for the logical message.
- Attach the workflow's business correlation ID.
- Attach causation ID to indicate which message or command directly triggered the new message if needed by business logic.
- Inject trace context per instrumentation standards.
- Log publish result, topic/queue, partition/key, and message ID.
- Record publish errors and retry state without unintentionally creating duplicate logical messages.

### Consumer

Consumers should:

- Extract trace context from message metadata.
- Create a consumer/process span per broker and tracing library semantics.
- Log with trace ID, span ID, message ID, correlation ID, and consumer name.
- Preserve correlation metadata when emitting subsequent events or messages.
- Apply dedicated idempotency/deduplication for side effects.
- Record ack/nack, retry, dead-letter, and processing outcome.
- Never trust arbitrary payloads/headers to grant permissions or determine tenant identity.

### Producer/Consumer Spans and Time Gaps

Not every message needs a single trace spanning from producer to consumer. If a message sits in a queue for hours, keeping a trace open that long can produce huge traces that are hard to store and query. Depending on tracing semantic conventions, create a producer span in the publishing request's trace and a consumer span in the processing trace, using a span link to connect the two activities. For messages processed immediately, parent-child may fit. For batch/fan-in of multiple messages, span links express multi-source relationships better than a single parent.

What matters is keeping the business correlation ID and message ID durable, while choosing a trace representation suited to timing and processing relationships.

## 6. Maintain Correlation Across Retries, Redeliveries, and Dead-Letters

Retries and redeliveries are scenarios where correlation easily breaks or becomes misleading.

### What Do Retries Keep and Change?

When the same message is redelivered:

- Message ID is usually preserved.
- Business correlation ID is preserved.
- Idempotency key is preserved for the same logical operation.
- Delivery attempt or retry count increments.
- Each attempt can create a new span; trace context may link to previous attempts per policy.
- Receipt timestamp and attempt outcome are recorded separately.

If a retry constructs a new message, distinguish the new message ID from the original message ID, and use causation ID or original message ID to preserve lineage. Never generate a new business correlation ID simply because an attempt failed.

### Dead-Letter Queues

When moving a message to a DLQ, retain metadata needed for investigation: original message ID, correlation ID, causation ID, source topic, consumer, attempt count, last error, timestamp, and reference trace context. Avoid copying secrets or sensitive payloads into DLQs if policy prohibits it.

Replay procedures must specify:

- Does replay preserve the message ID or generate a new ID per contract?
- Does the idempotency store still have sufficient retention to prevent duplicate side effects?
- Are correlation ID and original message ID preserved?
- Does the replay trace create a new trace linked back to the original trace?
- Which consumer version and schema version are used?
- Who approves replay and how are results reconciled?

Replay is an operational action that can produce side effects. Correlation metadata aids traceability, but does not replace authorization controls and idempotency.

## 7. Maintain Context Across Jobs, Schedulers, and Batches

Long-running jobs typically lack an open HTTP request throughout execution. Context must be persisted durably when the job is created and reloaded when a worker executes.

### Job Metadata

A job record may store:

- Stable Job ID.
- Business correlation ID.
- Parent request ID or source event ID if backward tracing is needed.
- Serialized trace context per contract, if there is reason to maintain trace linkage.
- Tenant/business scope from authenticated identity data.
- Created time, scheduled time, deadline, and expiry.
- Job type, schema/version, and owner.
- Attempt count, last error, and status.

Do not store full baggage or unnecessary context in the job store. Only persist fields with clear purpose, expiration, and access controls. Old trace context may lose relevance after long periods; when the worker runs, create a new trace and link via correlation ID/job ID or span link.

### Scheduled Jobs and Cron

Each scheduled run can have its own execution ID, while the job definition ID remains stable. For instance, a daily report job has a fixed job type, yet each day's run gets a new execution ID. Correlation ID may represent a reporting period or a business request depending on scope.

Record timezone, scheduled time, actual start time, and retry attempts to investigate late or duplicate job runs. Do not reuse a single fixed ID across all runs if doing so makes executions indistinguishable.

### Batch and Fan-Out/Fan-In

A job may split into thousands of child tasks. Keep a shared job ID/correlation ID, create distinct task IDs, and create separate traces/spans for each processing unit. When aggregating results, record failed or missing child tasks.

If a batch aggregates multiple messages with different trace contexts, do not force them all under one parent trace. Use span links or metadata referencing each source per tracing system capabilities. Bound the number of links and metadata to avoid oversized traces.

## 8. Context in Thread Pools, Reactive Flows, and Process Boundaries

Context is frequently lost where code switches execution contexts. A request may start on an HTTP thread, continue through an executor, reactive pipeline, callback, and worker. If trace context or correlation fields are not propagated correctly, logs will fail to connect even when initial headers were valid.

### Thread Pools and Executors

When submitting tasks, capture context at submission time and restore it during task execution. After task completion, clear/restore context so it does not leak to the next task on the same thread. Never store correlation IDs in `ThreadLocal` without reliable cleanup.

### Reactive Programming

Reactive pipelines can switch threads and execute lazily. Use the framework's context mechanism rather than assuming `ThreadLocal` persists. Verify context survives across operators, scheduler boundaries, retries, and callbacks.

### Process and Container Boundaries

Any information needed after a restart must be transmitted over the protocol or stored durably. Never rely on an in-memory map in a producer for another worker to look up correlation IDs. When a process restarts, logs and message metadata must still be sufficient to link the work.

### Context Propagation in Languages/Runtimes

Use instrumentation and standard libraries supported by the runtime. Custom propagation implementations require testing for concurrency, nested contexts, cancellation, exceptions, and cleanup. A context leakage bug can cause request A's logs to carry request B's ID, leading to wrong investigation conclusions and privacy risks.

## 9. Causation ID and Relationships Between Business Steps

Correlation ID indicates which activities belong to the same workflow. Causation ID indicates which event or message directly caused the current step. These two concepts are valuable when a workflow branches.

Example:

1. Request `CreateOrder` starts business flow `flow-91c2`.
2. Order Service emits `OrderCreated` with message ID `msg-100`.
3. Inventory consumer processes `msg-100` and emits `InventoryReserved` with message ID `msg-101`, causation ID `msg-100`.
4. Payment consumer processes `msg-100` and emits `PaymentRequested` with message ID `msg-102`, causation ID `msg-100`.
5. Once both branches complete, the workflow proceeds based on the state of `flow-91c2`.

Correlation ID links the entire workflow; causation ID captures direct causal edges; message ID identifies each event. Consequently, operators can retrieve every step in the flow and reconstruct causal order.

If you need to represent a business graph, store event lineage or workflow state separately. Traces are not event stores and should not be used as the source of truth for business state.

## 10. Trust Boundaries, Validation, and Data Protection

Correlation metadata often crosses boundaries among clients, gateways, services, brokers, and partners. Not all sources are equally trustworthy.

### Handling Client-Provided IDs

Clients may send `X-Request-ID` or business references. Gateways must:

- Validate length and allowed character sets.
- Strip control characters or values that could cause log injection.
- Limit sizes to prevent oversized headers.
- Generate an internal ID if missing or invalid.
- Store external references and internal request IDs separately when linkage is needed.
- Never use client-sent IDs for authentication or authorization.

To prevent spoofing or collisions, use system-generated random IDs and keep external correlation references as sanitized metadata. Do not echo untrusted headers verbatim into logs or responses.

### Baggage and Sensitive Metadata

W3C Baggage can propagate key/value pairs across many services, increasing data exposure risk and header sizes. Include only non-sensitive attributes with controlled cardinality and size. Never pass passwords, tokens, private keys, emails, phone numbers, payment data, or personal information via baggage.

Do not place tenant ID in baggage and treat it as proof of tenant identity. Tenant authorization must rely on authenticated identity and service policy. Correlation metadata supports observation only.

### Log Injection and Cardinality

Escape or sanitize values before logging. Enforce length and character-set limits. Do not use correlation IDs or request IDs as metric labels if each request has a unique value, because cardinality will grow with traffic and overload the metrics backend. Keep IDs in logs/traces; use exemplars or appropriate links to jump from metrics to traces.

## 11. Standardize Log Schemas and Trace Attributes

Every service should log correlation fields with standard names and consistent data types. Example log event:

~~~json
{
  "timestamp": "2026-12-01T10:15:30.123Z",
  "severity": "INFO",
  "service.name": "order-api",
  "deployment.environment": "production",
  "service.version": "2026.12.01.3",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "request_id": "req-71b2",
  "correlation_id": "flow-91c2",
  "message_id": "msg-100",
  "operation": "create-order",
  "event": "order.created"
}
~~~

Fields in the example are illustrative. Use OpenTelemetry semantic conventions or documented internal conventions. Avoid having one service log `traceId`, another log `trace_id`, and a third log `traceID` when the backend cannot normalize them.

### Fields That Should Be Consistent

- Service name, environment, version, and region.
- Trace ID and span ID in standard format.
- Request ID and business correlation ID per convention.
- Message ID, job ID, causation/original ID where applicable.
- Operation/event name and outcome.
- Event timestamp and ingest timestamp if freshness analysis is needed.
- Error type/code and retry attempt.

Not every log requires all fields. Select a minimum field set per event type and ensure required fields are present at critical boundaries.

## 12. Correlation in Difficult Scenarios

### Fan-Out and Fan-In

A request may call multiple services in parallel. Branches are typically child spans of the orchestrating operation. When results converge, the join span should record which branches succeeded and which timed out. When multiple independent messages produce an aggregated result, span links can represent multiple sources.

### Long-Running Workflows

A workflow lasting hours or days should not keep a single span open continuously if the tracing backend is unsuited to that lifecycle. Use a durable business correlation ID/workflow ID, create traces per execution/step, and link them via IDs or span links. Persist state and transitions in a workflow engine or database rather than relying on trace retention.

### External Providers

When calling partners that do not support trace context, services can still record client-side spans with provider name, operation, and permitted reference codes. Do not assume the provider will return the trace ID. Store the external request reference if permitted by contract and link it to the internal correlation ID.

### Webhooks

Incoming webhooks may lack original trace context or carry untrusted metadata. Verify webhook signatures before trusting payloads. Create a new internal request/trace, preserving the provider event ID and business correlation reference after authentication. Deduplicate webhooks using event ID/idempotency per contract.

### Replay and Backfill

Replaying historical data can generate vast numbers of traces and logs. Record replay run ID, source event ID, original correlation ID, and replay attempt. Create new traces for replay linked back to the source, while separating replay metrics from user traffic so normal operational SLIs are not distorted.

## 13. Test Context Propagation

Do not test only a simple HTTP request. Test across all boundaries the system actually uses.

| Scenario | What to Verify |
|---|---|
| HTTP A calls HTTP B | Trace ID propagated; server span has valid parent; request/correlation IDs correct |
| RPC via interceptors | Metadata injected/extracted on client and server |
| Thread pool/executor | Context captured, restored, and cleaned up; no leakage across requests |
| Reactive scheduler | Context survives across scheduler/operator boundaries |
| Publish/consume message | Trace context and business correlation metadata present in message |
| Redelivery/retry | Message ID/correlation ID preserved; attempt increments; idempotency blocks duplicate side effects |
| DLQ/replay | Original IDs and lineage preserved; replay has appropriate run ID/new trace |
| Scheduled job | Job ID/correlation ID survive restarts and reruns |
| Batch/fan-in | Multiple sources linked without forcing wrong parent |
| External webhook | Metadata trusted only after verification; internal trace created properly |
| Invalid context | Oversized/malformed IDs handled safely; system generates new IDs when needed |
| Concurrent requests | No context leakage or foreign request IDs in logs |

### Test with a Canary Flow

Create a test workflow with a unique ID that passes through the API, message publish, consumer, intentional retry, and callback. Then query logs/traces by correlation ID and confirm every step is present, logically ordered, and has the right outcome. Intentionally slow down a consumer or restart a worker in a test environment to verify metadata is persisted durably.

### Pass/Fail Criteria

Pre-define conditions such as:

- Percentage of critical requests with valid trace context.
- Percentage of messages/jobs retaining complete correlation metadata.
- Percentage of logs having trace ID/span ID when active context exists.
- Zero context leakage between concurrent requests.
- Retries/replays preserve lineage without multiplying side effects.
- Zero secrets/PII in baggage or correlation fields.
- Queries by business correlation ID retrieve all steps within target time.

Some external flows may not support trace context; document exceptions and use provider event IDs or internal correlation mappings.

## 14. Observe and Query by Correlation

Correlation is only useful when operators know where to search and results are complete. Create saved queries or dashboards for key fields:

- Look up Trace ID to inspect the span tree or span links.
- Look up Request ID to inspect a single call and response.
- Look up Business Correlation ID to inspect the entire workflow.
- Look up Message ID/Original Message ID to track publish, consume, retry, and DLQ.
- Look up Job ID/Execution ID to inspect long-running task history.
- Filter by service, environment, version, region, and time range.
- Overlay deployment markers and incident timelines with related activity.

### Log and Trace Correlation

Log records should carry trace ID/span ID whenever context exists. The tracing backend should allow opening related logs from a span or finding spans from logs if supported by the platform. If logs are shipped asynchronously, retain event timestamps and ingest timestamps to distinguish when the event occurred from when the backend received it.

### Sampling and Retention

Sampling may drop a portion of traces, yet must never drop business correlation metadata in logs or workflow stores. If a trace is sampled out, operators still need to find business state via correlation ID and message/job records. Trace retention is usually shorter than business data retention; do not rely on traces for indefinite traceability.

### Queries and Cardinality

Correlation IDs are suitable as search filters for logs/traces, but unsuitable as metric labels with unique per-request values. Enforce time-range limits, result size limits, and query permissions; never create dashboards grouping by every correlation ID.

## 15. Common Design Mistakes

- Using trace ID as a business transaction ID: traces can split across time or sampling; workflows still need durable business IDs.
- Generating a new correlation ID at each service: steps can no longer be linked together.
- Using one ID for requests, messages, and jobs: hard to distinguish calls, logical messages, and executions.
- Propagating context only in HTTP headers: message queues, schedulers, and workers do not automatically inherit context from the initial request.
- Keeping spans open across multi-day jobs: traces grow huge, consume resources, and are hard to query; use workflow ID plus per-execution traces.
- Not incrementing attempt on retry: operators cannot tell how many times a message was attempted.
- Generating new message IDs on redelivery: can break deduplication of redeliveries; follow broker semantics.
- Trusting client-sent correlation IDs: can be spoofed, cause log injection, or trigger collisions.
- Putting PII/secrets into baggage: data spreads across multiple services and telemetry backends.
- Using unique IDs as metric labels: cardinality spikes and degrades observability.
- Failing to clean up `ThreadLocal`/context: subsequent request logs carry the previous request's ID.
- Forcing multi-source batches into one parent span: causal relationships are misrepresented; use links where appropriate.
- Relying on traces to prevent duplicate processing: tracing does not replace idempotency or transactions.
- Not testing DLQ/replay: metadata can vanish precisely when investigation needs it most.

## 16. Evidence Required in the Operational Readiness Review

ORR must confirm correlation metadata is preserved across critical boundaries and works in real investigations.

| Evidence Group | Content | Review Question |
|---|---|---|
| ID contract | Definitions of trace/request/correlation/message/job/idempotency IDs and owners | Does each ID have a clear purpose and lifecycle? |
| Propagation map | HTTP, RPC, threads, queues, workers, schedulers, webhooks, and external boundaries | How does context cross every critical step? |
| Instrumentation | SDKs, interceptors, middleware, producer/consumer instrumentation | Is trace context injected/extracted automatically and consistently? |
| Message/job metadata | Headers/envelopes, durable job records, retry/DLQ lineage | Does metadata survive restarts and redeliveries? |
| Log schema | Trace/span/request/correlation/message/job fields | Can operators query and connect signals? |
| Trust/privacy | Validation, baggage policy, redaction, length/cardinality limits | Is untrusted or sensitive metadata stripped/protected? |
| Async semantics | Producer/consumer spans, links, causation, and fan-in | Are asynchronous relationships represented accurately? |
| Test evidence | Canary flow, concurrency, retry, replay, context-loss tests | Is it proven context is neither lost nor leaked across requests? |
| Queryability | Saved queries, dashboards, retention, and correlation search | Can operators retrieve the full workflow within target time? |
| Operations | Runbooks, owners, alerts, and incident examples | Do on-call engineers know which ID to start investigating with? |

Evidence should include propagation diagrams, log schemas, instrumentation configs, message contracts, test reports, sample queries, dashboards, and a completed canary flow example. Specify environment, SDK/collector versions, transport types, and external boundaries that do not support propagation.

### Pre-Go-Live Review Questions

- Does every ID type have a clear definition, owner, generation point, and lifecycle?
- Does the gateway normalize request IDs and handle untrusted external IDs?
- Is trace context propagated across HTTP/RPC and middleware?
- Is context ever lost across thread pools, reactive schedulers, or callbacks?
- Do producers store trace context and business correlation metadata in messages?
- Do consumers preserve message ID, correlation ID, causation ID, and attempt metadata?
- Do retries, redeliveries, DLQs, and replays maintain proper lineage and idempotency?
- Do jobs/schedulers/batches persist metadata durably across restarts?
- Do fan-out/fan-in and long-running workflows use span links or appropriate new traces?
- Do baggage and correlation fields avoid secrets, PII, and high cardinality?
- Can logs, traces, and query backends stitch steps via correlation IDs?
- Have concurrent requests, context leakage, invalid contexts, and async replays been tested?

## 17. Pre-Go-Live Correlation ID Maintenance Checklist

1. Are trace ID, span ID, request ID, business correlation ID, message ID, job ID, and idempotency key clearly distinguished?
2. Does each ID have an owner, generation rule, format, scope, and retention?
3. Does the gateway validate/normalize external request IDs and generate internal IDs when needed?
4. Does HTTP/RPC instrumentation inject/extract trace context end-to-end?
5. Do thread pools, executors, reactive flows, and callbacks capture/restore/clean up context?
6. Do message envelopes/headers carry required trace context and business metadata?
7. Do consumers record message ID, attempt, causation, and processing outcome?
8. Do retries, redeliveries, DLQs, and replays preserve lineage and prevent duplicate side effects?
9. Do jobs, schedulers, and batches store metadata durably across restarts?
10. Do long-running workflows and fan-in use an appropriate trace model without holding spans open too long?
11. Are trust boundaries, baggage, log injection, PII/secrets, and cardinality controlled?
12. Do log/trace schemas and saved queries support searching by key IDs?
13. Has a canary flow run across sync and async paths verifying every step?
14. Have context leakage, retries, restarts, replays, and external boundaries been tested?
15. Do runbooks explain how to start investigations using request/correlation/message/job IDs?
16. Do propagation exceptions and limitations have owners and appropriate acceptance evidence?

Maintaining correlation IDs across synchronous and asynchronous steps enables operators to trace a journey from the initial request to messages, workers, and final outcomes. When each ID has a clear purpose, context is propagated and persisted durably, trust boundaries are enforced, and canary flows prove end-to-end queryability, ORR can confirm observability adequately supports production incident investigation.
