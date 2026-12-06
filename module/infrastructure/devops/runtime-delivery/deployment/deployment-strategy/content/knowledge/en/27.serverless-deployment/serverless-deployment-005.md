# Distinguishing Synchronous Invocation Paths from Asynchronous Event Processing

In serverless architectures, a function can be invoked directly over HTTP/API and return a result immediately to the caller, or triggered by an event/message and processed independently in the background. These two approaches differ in response time, coupling, retry mechanisms, error handling, scalability, and user experience. Choosing the wrong model can leave connections open too long, cause function timeouts, trigger duplicate message processing, build queue backlogs, or mislead callers into thinking work is finished when it was only accepted.

**Synchronous** invocation suits cases where the caller needs an immediate result to proceed with an interactive step. **Asynchronous** processing suits cases where work can complete later, requires load decoupling, tolerates longer execution times, or needs independent retries. Many systems combine both: a synchronous API validates and records the request, then emits an event for a worker to process; the caller receives a tracking ID and queries status or receives a callback upon completion.

This lesson explains how to choose and implement both processing paths in serverless environments, where functions can be triggered by API Gateway, queues, event buses, object storage, schedulers, or workflow orchestrators. It also connects to releasing new versions, event schema compatibility, release observation, and safe rollbacks.

## Learning Objectives

After this lesson, learners can:

1. Distinguish synchronous request–response from asynchronous event-driven processing.
2. Select a model based on latency requirements, task duration, coupling, and user experience.
3. Design an API that accepts asynchronous jobs and returns an operation ID.
4. Handle timeouts, retries, idempotency, duplicate delivery, and partial failures.
5. Distinguish queues, event buses, pub/sub, and workflow orchestration.
6. Design backpressure, concurrency limits, DLQs, and replay mechanisms.
7. Trace correlation IDs, trace context, and processing state across functions.
8. Manage event schemas and version compatibility during serverless deployments.
9. Combine sync and async to meet SLOs, control costs, and roll back safely.

## 1. Two Primary Processing Models

### 1.1. Synchronous Invocation Path: Caller Waits for the Result

In the synchronous model, the caller sends a request to an API/function, waits for the function to execute, and receives a response within the same interactive flow. Examples:

- Frontend calls an API to fetch a user profile.
- A service calls a shipping-fee calculation function and needs the result for a quote.
- An API checks access permissions or validates data before accepting a transaction.
- A service calls an internal function for a short computation with a strict time bound.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant F as Serverless Function
    participant D as Database / Service
    C->>G: HTTP request
    G->>F: Synchronous invoke
    F->>D: Read / write / compute
    D-->>F: Result
    F-->>G: HTTP response
    G-->>C: 2xx / 4xx / 5xx
```

The caller receives the final outcome or error of the operation within the same request. Because the caller holds the connection open, execution time, dependency waits, and response transmission all contribute to end-to-end latency.

### 1.2. Asynchronous Event Processing: Caller Does Not Wait for Completion

In the asynchronous model, a producer sends an event/message to a queue or event bus. The system accepts and stores/routes the message; a worker/function processes it afterward. The producer typically receives only an acknowledgment that the message was accepted, not the final business outcome.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API / Producer
    participant Q as Queue / Event Bus
    participant W as Serverless Worker
    participant D as Database / External API
    C->>A: Submit job
    A->>Q: Publish message
    Q-->>A: Accepted / message ID
    A-->>C: 202 Accepted + operation ID
    Q->>W: Deliver event
    W->>D: Process work
    D-->>W: Result
    W->>D: Persist status/result
```

The caller completes the request early; work proceeds independently. Results are stored for the caller to query, or the system sends a callback/webhook/notification upon completion.

### 1.3. Quick Comparison

| Criterion | Synchronous (Sync) | Asynchronous (Async) |
| --- | --- | --- |
| Time relationship | Caller waits for operation | Producer and consumer are decoupled in time |
| Initial response | Result or error of the operation | Acknowledgment of acceptance/queuing |
| User latency | Must fit within request budget | Can return fast; result arrives later |
| Work duration | Typically short and bounded | Can be long, multi-step, or retried |
| Coupling | Caller depends on downstream availability/latency | Reduces temporal coupling; still depends on contract and broker |
| Retries | Caller/gateway/service retries; risks duplicates if non-idempotent | Broker/event source can retry delivery; consumer must be idempotent |
| Backpressure | Usually manifests as latency, timeouts, or rejections | Queue backlog, throttling, and concurrency control |
| Observability | One request/trace typically has the final response | Requires tracking messages, operations, and separate steps |
| Best suited for | Data reads, validation, fast operations needing immediate results | Email, exports, media processing, batches, long workflows |

Neither model is universally better. An API can use sync for validation/acceptance and async for time-consuming work.

## 2. Selecting a Model Based on System Requirements

### 2.1. When to Use Synchronous?

Use sync when:

- The caller genuinely needs the result to decide the next step.
- The task is short with predictable execution duration.
- Required dependencies have suitable latency SLOs.
- The request can complete within client, gateway, runtime, and downstream timeouts.
- Returning an error immediately is more valuable than queuing work.

Examples: checking balance, verifying permissions, simple price calculations, validating coupons, or fetching configuration. For write operations with side effects, idempotency is needed if clients retry after timeouts because the server may have committed while the response was lost.

### 2.2. When to Use Asynchronous?

Use async when:

- The task exceeds request timeouts or has unpredictable duration.
- Delayed results are acceptable.
- Traffic bursts should be absorbed using a queue buffer.
- Independent retries are needed for transient dependency failures.
- One event must trigger multiple independent consumers.
- Workflows can be split into steps with durable state.
- Users can receive an operation ID and check status later.

Examples: generating large reports, sending emails, processing images/videos, syncing data, handling webhooks, generating PDF invoices, or running post-transaction tasks.

### 2.3. Do Not Use Async to Hide an API Lacking State Design

Returning `202 Accepted` is meaningful only when the system has durably accepted the work and the caller has a way to learn its status. If an API returns 202 before the message is durably persisted, a process crash can lose the request. Without an operation ID, status endpoint, or callback contract, the caller cannot tell whether the job succeeded or failed.

### 2.4. Decision Matrix

| Need | Suggested Model | Reason |
| --- | --- | --- |
| Small data read needed immediately | Sync | Fast result, simple flow |
| Validation before accepting a request | Sync | Caller needs to know whether to proceed |
| Report generation taking minutes | Async | Avoid holding HTTP requests open for long |
| Sending email/SMS after a transaction | Async | Can retry independently without blocking main response |
| Calling multiple services for an immediate aggregate result | Sync or bounded workflow | Must decide if combined result belongs in the request |
| Processing files after upload | Event-driven async | Object event triggers worker |
| Multiple consumers reacting to the same event | Event bus/pub-sub | Decouples producer from individual consumers |
| Long multi-step flow with state and compensation | Workflow orchestration | Manages per-step retries, timeouts, and compensation |

## 3. Synchronous Invocation Paths in Serverless

### 3.1. Request Lifecycle

A sync request typically flows through:

1. Client sends a request, optionally passing an idempotency/correlation key.
2. API Gateway authenticates, applies quotas/rate limits, and forwards the request.
3. Runtime initializes or reuses an execution environment.
4. Function validates input, calls dependencies, and executes logic.
5. Function returns a response; gateway maps it to an HTTP response.
6. Client receives the result or encounters a timeout/connection error.

Cold starts, internal platform queueing, networking, dependency latency, and serialization all contribute to total latency. Measure p50/p95/p99 rather than only time spent inside function code.

### 3.2. Timeouts Are an End-to-End Budget

Client, API Gateway, function runtime, and dependency timeouts must be configured consistently. For instance, if a client times out after 5 seconds while the function keeps running for 20 seconds, the client may retry while the first operation is still executing. If the gateway timeout is shorter than the runtime timeout, callers receive errors even though the function may complete side effects afterward.

Design rules:

- Dependency timeouts must be lower than the remaining request deadline.
- Functions should check deadline/cancellation before starting new steps.
- Total downstream timeouts must not exceed the end-to-end budget.
- Responses should include error codes distinguishing timeouts, validation errors, and dependency failures.
- Write operations need idempotency or state tracking to handle post-timeout retries.

Do not raise timeouts indefinitely to accommodate long tasks. If work cannot complete within interactive budgets, switch to async.

### 3.3. Platform Synchronous Limits

Serverless platforms typically enforce limits on:

- Maximum invocation duration.
- Request/response sizes.
- Concurrent connections.
- Memory/CPU and ephemeral storage.
- Function/account/region concurrency.
- Connection lifetime through API Gateway or load balancers.

Exact limits vary by provider and trigger type. Check your active runtime configuration rather than assuming a universal number. Even if a function runtime permits long runs, clients/gateways may enforce much shorter timeouts.

### 3.4. Partial Failures in Synchronous Call Chains

Suppose an API calls inventory, payment, and shipping sequentially. If payment succeeds yet shipping times out, the caller receives an error even though the payment side effect already occurred. An HTTP 500 cannot be assumed to mean the entire workflow did nothing.

Options:

- Design business-level transactions/idempotency.
- Use saga/workflow orchestration for multi-step compensation.
- Return `pending` status and continue processing asynchronously.
- Persist durable operation state before triggering side effects.

Do not treat a long synchronous request as a distributed transaction across multiple systems.

## 4. Designing APIs to Accept Asynchronous Work

### 4.1. `202 Accepted` Pattern and Operation IDs

An async API can accept:

```http
POST /v1/reports
Idempotency-Key: 4f7f3b1a-...
Content-Type: application/json

{
  "reportType": "monthly-sales",
  "period": "2026-10"
}
```

Response:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_8f3c1
Retry-After: 3
Content-Type: application/json

{
  "operationId": "op_8f3c1",
  "status": "queued",
  "statusUrl": "/v1/operations/op_8f3c1"
}
```

`202` confirms the request was accepted for processing, not that the report is finished. The API should return 202 only after the operation/message is durably stored or protected by a mechanism ensuring work is not lost between committing state and publishing the event.

### 4.2. Status Resource

Callers can query:

```http
GET /v1/operations/op_8f3c1
```

Example response:

```json
{
  "operationId": "op_8f3c1",
  "status": "running",
  "createdAt": "2026-11-30T08:00:00Z",
  "updatedAt": "2026-11-30T08:00:12Z",
  "progress": {
    "completed": 3,
    "total": 8
  }
}
```

Common statuses:

| Status | Meaning |
| --- | --- |
| `queued` | Accepted and waiting for a worker |
| `running` | Worker is actively processing |
| `succeeded` | Work completed successfully |
| `failed` | Work failed with no remaining automatic retries |
| `cancel_requested` | Cancellation requested; may not stop immediately |
| `cancelled` | Safely stopped per policy |
| `expired` | Processing deadline passed or operation no longer valid |

Status transitions must be controlled so a late retry cannot overwrite `succeeded` with `failed`. Use conditional updates/versioning or a suitable state machine.

### 4.3. Callbacks and Webhooks

Instead of continuous polling, the system can send a callback upon completion. Callbacks need:

- Sender authentication and signatures/timestamps where appropriate.
- Bounded retries when receivers encounter transient errors.
- Event IDs to deduplicate repeated callbacks.
- Short timeouts without waiting for the receiver to perform full downstream work.
- Retry/backoff rules and a DLQ for callback delivery.
- No sensitive data beyond the agreed contract.

A callback is itself an asynchronous message delivery; receivers must tolerate duplicates and out-of-order arrival unless the contract guarantees otherwise.

### 4.4. Polling with Backoff

If clients poll status, use `Retry-After`, exponential backoff, and jitter. Avoid polling every 100 ms across thousands of operations, which loads the API/status database more than the actual work. Webhooks, server-sent events, or WebSockets can provide near-real-time updates, though those channels still need reconnect and resume mechanisms.

## 5. Queues, Event Buses, and Pub/Sub

### 5.1. Queues

Queues typically distribute each message to one consumer within a worker pool. The primary goal is buffering work and regulating processing speed.

Characteristics:

- Producers do not need to know specific workers.
- Messages are retained until processed/acked or retention expires.
- Visibility timeouts/leases, retries, and DLQs can be configured.
- Consumers scale based on queue depth/age or policy.
- Messages can be redelivered if acks do not complete on time.

Queues fit task processing, emails, exports, image resizing, data imports, and workloads needing backpressure.

### 5.2. Event Buses

Event buses route events to one or more subscribers based on rules/filters. An event such as `OrderCreated` can independently trigger inventory analytics, email, fraud detection, and data warehouse consumers.

Characteristics:

- Producers emit events describing something that happened.
- Subscribers receive deliveries matching rules.
- Consumers can have separate retries/retention depending on the platform.
- One event can fan out to multiple systems.
- Requires schema governance and consumer version management.

Event buses fit integrating multiple bounded contexts or reacting to domain events. Do not treat an event bus as disguised synchronous RPC; producers must not assume all consumers finished when publish succeeds.

### 5.3. Comparing Queues and Event Buses

| Characteristic | Queue | Event Bus |
| --- | --- | --- |
| Goal | Distribute tasks | Broadcast events to subscribers |
| Consumer | Usually one consumer in a pool handles each message | Potentially multiple independent subscribers |
| Backlog | Represents pending tasks | Depends on bus/subscriptions and retention |
| Retries | Typically tied to message/consumer group | Typically policy per target/subscription |
| Example | `GenerateInvoiceJob` | `InvoiceGenerated` |
| Core question | Who will execute this task? | Who needs to know this event occurred? |

Terminology and semantics differ across cloud services. Some platforms combine topics, subscriptions, queues, and buses; carefully read delivery guarantees and retry models.

### 5.4. Events Are Not Commands

- **Command:** requests a component to perform an action, e.g., `GenerateInvoice`.
- **Event:** notifies what happened, e.g., `InvoiceGenerated`.

Commands typically have one owner responsible for execution; events may have many subscribers. Clear naming and contracts help consumers understand semantics and avoid unintended side effects.

## 6. Delivery Semantics, Retries, and Idempotency

### 6.1. At-Most-Once, At-Least-Once, and Effectively-Once

Messaging systems generally provide one of these delivery models:

- **At-most-once:** messages may be lost but are never redelivered; suitable when dropping an occasional event is acceptable.
- **At-least-once:** messages are retried until acked or policy expires; duplicates can occur.
- **Exactly-once:** semantics scoped within a specific broker/transaction boundary; does not automatically guarantee external database/API side effects happen only once.

In many serverless architectures, design consumers for at-least-once delivery with idempotency. End-to-end "exactly once" across disparate systems is very hard to guarantee directly; it is normally achieved effectively via deduplication, transactional outbox/inbox, and idempotent operations.

### 6.2. Why Can Messages Be Processed Twice?

Worker example:

1. Receives message `m-123`.
2. Writes payment record successfully.
3. Process times out before acking the message.
4. Broker visibility timeout expires and redelivers the message.
5. Another worker receives `m-123` again and risks charging a second time.

Therefore, consumers must check event/message IDs or idempotency keys and persist completion state durably.

### 6.3. Idempotency Keys

An idempotent operation can execute multiple times while producing the same business result as a single run. You can use:

- Broker-assigned message IDs if stable across retries.
- Producer-generated event IDs.
- Business operation IDs.
- Caller-supplied idempotency keys.

Pseudocode example:

```python
def handle_payment(event):
    key = event["paymentOperationId"]

    existing = db.get_processed_operation(key)
    if existing:
        return existing.result

    with db.transaction():
        # A unique constraint on operation_id prevents two workers committing duplicates.
        result = payment_service.capture(
            amount=event["amount"],
            provider_key=key,
        )
        db.insert_processed_operation(key, result)
        return result
```

This is pseudocode. In reality, an external payment provider sits outside the database transaction; use provider idempotency keys, state machines, outbox/inbox, or reconciliation to handle cases where the provider succeeds yet the database commit fails.

### 6.4. Retries with Backoff and Jitter

Retries help for transient errors such as rate limits, network timeouts, or temporary unavailability. A typical policy includes:

- Exponential backoff.
- Jitter to prevent many workers retrying simultaneously.
- Maximum attempts or maximum age.
- Distinguishing retryable vs. non-retryable errors.
- Overall operation deadline.
- DLQ or failure destination after retries are exhausted.

Never retry validation, permission, or schema incompatibility errors endlessly. Do not stack retries across every tier without a budget; caller retrying 3 times, gateway 3 times, and worker 5 times can produce 45 attempts for one operation.

### 6.5. Visibility Timeouts and Processing Timeouts

With visibility-timeout queues, messages are temporarily hidden from other consumers while being processed. If a worker runs longer than the visibility timeout, the message can become visible and be redelivered while the first worker is still running. Configure timeouts/leases based on processing duration, heartbeat/extension support, and shutdown behavior.

If a worker terminates, unacked messages can reappear. That is normal under at-least-once delivery; idempotency and checkpoints keep handling safe.

## 7. Ordering, Partitioning, and Concurrency

### 7.1. Do Not Assume Events Arrive in Order

Distributed event buses/queues can deliver messages late, duplicated, or out of order depending on the service. If business ordering matters:

- Use partition/message group keys by the entity requiring order.
- Include aggregate versions or sequence numbers.
- Have consumers check versions before applying events.
- Handle late arrivals by ignoring, buffering, or reconciling per domain rules.
- Never rely on client timestamps for strict ordering.

### 7.2. Concurrency Limits

Serverless can scale rapidly with queue backlogs or request rates. If concurrency exceeds downstream database/API capacity, latency and errors spike. Set:

- Reserved/provisioned concurrency or platform instance limits.
- Maximum concurrency on event source mappings/subscriptions.
- Queue consumer batch sizes.
- Downstream connection pool and rate limits.
- Per-tenant quotas if fairness is needed.

Concurrency limits protect dependencies, not just costs. Setting them too low grows backlogs; setting them too high causes overload.

### 7.3. Batch Processing

Workers may receive batches of messages per invocation to reduce overhead. Determine:

- Maximum batch size and batch window.
- Whether partial batch failure can report only failed messages.
- Whether retries re-run the whole batch or only failed items.
- Which messages already succeeded before a function timeout.
- Whether per-message idempotency is implemented.

If one failing message forces the entire batch to retry, previously succeeded messages can run again. Use partial batch responses when supported by the platform and keep consumers idempotent.

### 7.4. Backpressure

Queues absorb bursts but do not eliminate load. If sustained producer rates exceed consumer throughput, backlogs grow.

Monitor:

- Queue depth and age of oldest message.
- Publish rates and consume/completion rates.
- Retry/redelivery/DLQ rates.
- Worker concurrency and duration.
- Dependency throttling/latency.

Solutions include throttling producers, rate limiting, scaling consumer capacity within dependency limits, reducing batch sizes, prioritizing queues, or shedding stale low-value work early. Never scale workers infinitely when the database is the bottleneck.

## 8. Workflow Orchestration for Multi-Step Processing

### 8.1. When Do You Need an Orchestrator?

If work involves multiple steps, each with its own retries/timeouts and state persistence requirements, a workflow engine can be preferable to a single long function or scattered queues.

Order creation example:

1. Validate order.
2. Reserve inventory.
3. Authorize payment.
4. Create shipment.
5. Confirm order.

If step 4 fails after step 3 succeeds, the workflow can run compensations such as releasing inventory or voiding authorization per business rules.

### 8.2. Orchestration vs. Choreography

| Model | Characteristics | When Appropriate |
| --- | --- | --- |
| Orchestration | A central workflow coordinator manages ordering, state, and retries | Multi-step processes needing end-to-end tracking and compensation |
| Choreography | Services react to each other's events without a central coordinator | Simple domain events, independent consumers, loose coupling |

Choreography can create hard-to-trace event chains without correlation/causation IDs. Orchestration clarifies overall state, though the coordinator becomes a component whose availability and versioning must be managed.

### 8.3. Timeouts and Compensation

A step timing out does not prove its side effect did not occur. Before running compensation, check the actual state of the previous step and use idempotency keys. Compensation is an explicit business-level counter-action, not automatic database rollback.

### 8.4. Durable Workflows

Long-running workflows should persist state durably outside function execution memory. Do not hold an invocation open for hours waiting for a callback. Use task tokens/callback patterns, timers, or persisted workflow state provided by the orchestrator.

## 9. Combining Sync and Async

### 9.1. Fast Acceptance, Background Processing Pattern

A common architecture:

```mermaid
flowchart LR
    C[Client] --> A[Sync API]
    A --> V[Validate + authorize]
    V --> O[(Operation store)]
    V --> Q[Queue / Event bus]
    Q --> W[Async worker]
    W --> D[(Business data)]
    W --> O
    C --> S[Status API]
    S --> O
```

The API validates and records operation state, then enqueues the work. Workers update status to `running`, `succeeded`, or `failed`. Clients use the operation ID to poll or receive callbacks.

### 9.2. Avoiding Dual-Write Issues Between Database and Queue

If an API writes the operation to a database and then publishes a message, failures can occur:

- Database commit succeeds but publish fails: the operation stalls with no worker.
- Publish succeeds but database commit fails: the worker receives a message for a missing operation.

Transactional outbox is a common solution: write business state and an outbox record inside the same transaction; a separate publisher reads the outbox, emits messages, and marks them sent. Consumers use inbox/deduplication to handle repeated events.

Do not assume a database transaction spans external queues/services unless the platform supports distributed transactions.

### 9.3. Sync API Waits Only Through Safe Steps

Certain steps should finish synchronously before returning 202:

- Authentication/authorization.
- Input validation and quota checks.
- Idempotency key checks.
- Durable persistence of the operation request/outbox.
- Confirming the request was accepted.

Heavy steps like rendering reports, processing video, or calling multiple external services can run asynchronously. Never return 202 before durable acceptance is proven.

### 9.4. When Must a Sync Result Return Despite Using a Queue?

You can use async internally while still waiting for a result within a short budget if operations usually finish fast. However, once the deadline expires, the API must have clear semantics: return an operation ID/status or a timeout indicating the operation may still continue. Never let clients assume a timeout means work was cancelled.

## 10. Error Handling and Dead-Letter Queues

### 10.1. Classifying Errors

| Error Type | Examples | Action |
| --- | --- | --- |
| Transient | Network reset, 429, temporary dependency outage | Retry with backoff/jitter |
| Permanent/business | Invalid input, closed account, unsupported operation | Mark failed; do not auto-retry |
| Compatibility | Unsupported event schema/enum | Quarantine/DLQ; fix consumer or schema |
| Poison message | Payload consistently crashes workers | Cap retries, move to DLQ, investigate |
| Infrastructure | Runtime outage, permission/service outage | Retry per policy and alert |
| Unknown | Unclassified error | Cap retries, log/trace, move to DLQ to prevent retry storms |

### 10.2. What Is a DLQ For?

A Dead-Letter Queue stores messages that fail processing after retry policies exhaust. A DLQ helps:

- Isolate poison messages from the main stream.
- Retain payloads/metadata for investigation per retention policy.
- Monitor failed message counts and ages.
- Replay after fixing consumers or data.
- Reconcile affected operations.

A DLQ is not a place to forget errors. It needs an owner, alerts, retention, triage rules, and replay criteria. Replays must verify idempotency and schema compatibility.

### 10.3. Safe Replay

Before replaying:

1. Confirm the root cause of failure is resolved.
2. Verify target consumer version/schema compatibility.
3. Verify the operation has not already completed in external systems.
4. Use the same event ID/idempotency key for deduplication.
5. Replay in small batches and monitor outcomes.
6. Audit who replayed, message counts, and timestamps.

Never replay an entire DLQ straight to production without triaging messages and evaluating side effects.

## 11. Event Schemas and Version Compatibility

### 11.1. Event Contracts Are Asynchronous APIs

Events are emitted by producers and read later by consumers; producers and consumers may deploy on different schedules. Thus, event schemas must be versioned and governed like public APIs.

Example event:

```json
{
  "eventId": "evt_01J...",
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "occurredAt": "2026-11-30T08:00:00Z",
  "aggregate": {
    "type": "Order",
    "id": "ord_123",
    "version": 7
  },
  "data": {
    "currency": "VND",
    "totalMinor": 12500000
  }
}
```

This is an illustrative example; never put personal data or payment secrets in events. Use clear conventions for minor units/decimal representations to avoid floating-point money errors.

### 11.2. Compatible Schema Changes

Usually safer when:

- Adding optional fields with explicit defaults.
- Consumers ignore unknown fields when allowed by contract.
- Existing field semantics remain intact.
- Introducing a new event type instead of changing the meaning of an old one.
- Maintaining consumers able to read old events across the retention/replay window.

High-risk when:

- Renaming/removing active fields.
- Changing data types or units.
- Adding enum values when old consumers switch exhaustively.
- Changing event semantics or ordering.
- Producers emitting new required fields before old consumers support them.

### 11.3. Expand–Migrate–Contract for Events

A compatible rollout can proceed as:

1. Deploy consumers capable of reading old and new schemas.
2. Test consumers against old, new, and out-of-order messages.
3. Deploy producers emitting the new schema or both fields during transition.
4. Monitor consumer version shares, parse failures, and DLQs.
5. Wait out old event retention/replay windows.
6. Remove old fields/formats only in a later release after all consumers have migrated.

Do not delete old fields as soon as the new producer deploys; queues may hold older messages and DLQs may be replayed days later.

### 11.4. Ordering Producer and Consumer Deployments

For most additive schema changes, deploy consumers able to read both formats first, then deploy producers emitting the new format. If producers emit new messages before consumers support them, messages can land in DLQs. With event fan-out, verify every subscriber, not just the primary consumer.

### 11.5. Rolling Back Consumers

If consumer v2 fails after receiving new-schema events, rolling back to v1 is safe only if v1 can read already emitted messages. Otherwise, keep the queue intact and deploy a hotfix/adapter or forward fix. Never delete messages to "clear the backlog" without a business decision.

## 12. Security and Access Control

### 12.1. Authenticating Producers and Consumers

- Producers may publish only to authorized queues/topics/event buses.
- Consumers may consume only from required subscriptions/queues.
- Use IAM/workload identities or short-lived service identities whenever possible.
- Encrypt in transit and at rest per policy.
- Restrict permissions to replay/purge queues and read DLQs.
- Separate operational permissions from access to sensitive payloads.

### 12.2. Validate Events Like Untrusted Input

Events can come from old services, retries, partners, or compromised sources. Consumers should:

- Validate schemas and payload sizes.
- Verify tenant/owner and operation permissions.
- Never trust producer data merely because a message arrived via an internal queue.
- Guard against injection and validate URLs/resources if workers fetch content.
- Avoid logging tokens, PII, or full payloads unnecessarily.

### 12.3. Poison Messages and Resource Exhaustion

Cap payload sizes, processing times, memory, and concurrency. A message pointing to a huge file or deeply nested structure can exhaust function resources or crash workers repeatedly. Enforce quotas, validation, and quarantine paths.

## 13. Observability for Sync and Async

### 13.1. Sync Path Metrics

- Request rate, success/error rate, and timeout rate.
- p50/p95/p99 end-to-end latency.
- Cold start/init duration and function duration.
- Throttles/concurrency saturation.
- Dependency call counts, latency, and retries.
- Client disconnects and response statuses.

### 13.2. Async Path Metrics

- Message publish/accept rate.
- Queue depth and age of oldest message.
- Consumer invocation rate and processing duration.
- Success/failure/retry/redelivery counts.
- DLQ depth/age.
- Operation completion latency from accepted to terminal state.
- Concurrency/throttles and dependency saturation.
- Duplicate/deduplication counts.

Low queue depth does not guarantee system health if messages are rejected before enqueueing or consumers fail before acking. Combine publish rates, accepted counts, and operation statuses.

### 13.3. Correlation and Distributed Tracing

Every operation should carry:

- `operationId`: identifies the business job.
- `eventId`/`messageId`: identifies a single event/message.
- `correlationId`: links steps of a workflow.
- `causationId`: the event/request that caused the current event.
- `traceId`/`spanId`: links distributed traces.
- `service.version`/release ID: identifies producer and consumer versions.

Propagate trace context via message headers/attributes using standards like W3C Trace Context when supported by SDKs/brokers. When an event fans out, branches can have separate trace/span relationships while preserving correlation/causation. Never put high-cardinality IDs in metric labels; keep them in logs/traces.

### 13.4. Tracking End-to-End Latency

For async, measure at least these intervals:

- **Queue wait:** from message publish/accept until consumer starts.
- **Processing duration:** from consumer start until completion.
- **Operation latency:** from API acceptance until terminal state.

Measuring only function duration lets backlogs grow for hours while dashboards still show fast workers. Alerts should fire on message age and operation completion SLOs.

## 14. Deploying New Versions of Functions and Event Consumers

### 14.1. Sync API Deployment

For synchronous APIs, weighted aliases/routing, canary, or blue-green can be used if supported by the platform. Monitor error rate, latency, throttles, cold starts, and dependency behavior by version. Clients may maintain connections to the old version briefly; schemas/API contracts must remain compatible.

### 14.2. Async Consumer Deployment

For queue consumers, during rollout both v1 and v2 may read messages concurrently. Determine:

- Which consumer receives messages and whether the event source mapping splits traffic.
- Whether messages already received by v1 finish on v1.
- Whether v2 can read old backlogged messages.
- Whether v1 can read new messages emitted by producers.
- Whether retries/DLQs can redeliver messages to a different version.
- Whether schema migrations and replay windows are compatible.

Do not assume changing a function version atomically migrates in-flight messages. Verify semantics of event source mappings, concurrency, and deployment controllers.

### 14.3. Canary for Consumers

Candidate consumers can be tested with a dedicated test queue/subscription, traffic mirroring, or controlled routing if supported by the broker. Never let two consumers execute side effects for the same message just to "compare outputs." With shadow processing, the candidate must be read-only/sandboxed or completely isolated from side effects.

### 14.4. Rolling Back Functions

Rolling back function code does not undo published events or executed side effects. Before reverting to an old version:

- Verify event schema compatibility.
- Stop/reduce concurrency if needed to avoid growing backlogs.
- Preserve operation state and idempotency records.
- Inspect in-flight messages and retries/DLQs.
- Reconcile payments, emails, webhooks, or written data.
- Verify function version/alias and event source mappings after rollback.

If the old version cannot read new messages, rolling forward the consumer or deploying an adapter is safer.

### 14.5. Feature Flags and Event Versions

Feature flags can toggle code branches, yet emitted event schemas outlive flags. Turning off a flag does not recall old messages. Manage event schemas, producer versions, and consumer compatibility independently of flag state.

### 14.6. Applying Recreate, Rolling Update, Blue-Green, and Canary

Strategy names describe how versions and traffic transition. Serverless platforms typically manage execution environments for operators, so implementations use function versions/aliases, revisions, traffic splits, or event source mappings rather than directly manipulating Pods/instances.

| Strategy | For HTTP / Sync Functions | For Async Queue / Event Consumers | Control Points |
| --- | --- | --- | --- |
| **Recreate** | Replace current implementation with new revision; if platform does not keep old revision ready, brief outage or cold-start spike may occur | Stop old consumer then start new consumer; must handle in-flight invocations/messages and backlogs | Availability during swap, in-flight requests, unacked messages, and ability to revert to old artifact |
| **Rolling Update** | Gradually shift execution capacity/traffic to new revision; both versions may serve concurrently | Replace workers in batches/concurrency; v1 and v2 may read the queue concurrently | API/event schema compatibility, idempotency, and per-version error/latency observation |
| **Blue-Green** | Prepare Green revision, test, then switch alias/route from Blue to Green; keep Blue for rollback | Prepare separate Green consumer or new mapping, test before switching message source; avoid dual side effects | Cutover, in-flight invocations, queue ownership, schemas, and generated side effects |
| **Canary** | Route a small share of requests to candidate via weighted alias/traffic routing if platform supports it | Shift a subset of messages/cohorts when broker/mapping supports it; otherwise use a dedicated queue/subscription with controlled routing | Actual traffic share, sample floor, observation window, duplicate side effects, and DLQ |

Not every queue trigger supports percentage traffic splitting between two function versions. For async consumers, a safe approach may be a test subscription/queue or message-attribute routing; verify broker semantics. Never let Blue and Green consume the same queue if doing so processes a message twice or breaks ownership.

### 14.7. Quality Gates for Both Processing Paths

Before raising traffic or concurrency for a candidate, apply guardrails suited to each invocation type:

| Gate | Sync API | Async Consumer |
| --- | --- | --- |
| Correctness | Status/response contract and business invariants | Event schema, operation state, and side effects accurate |
| Reliability | 5xx, timeouts, throttles, and dependency errors | Retries/redeliveries, processing failures, and DLQ rate |
| Latency | p95/p99 end-to-end response | Queue age and operation completion latency |
| Capacity | Concurrency, cold starts, downstream pools | Backlog, consumer concurrency, and dependency saturation |
| Compatibility | Client/API versions | Producer/consumer versions and event replay windows |

Promote only when request/message samples are sufficient and telemetry is fresh. If a sync candidate responds quickly while async backlogs rise, the release has not passed; if a consumer processes quickly while business invariants fail or duplicate payments climb, stop immediately per safety policy. When rolling back, verify both the version receiving invocations and previously emitted events/messages.

## 15. Cost and Performance

### 15.1. Sync

Sync can be simple and eliminate intermediaries, yet long invocation durations hold concurrency and can prompt callers to retry on timeouts. A slow dependency can stall entire requests and cause cascading latency.

### 15.2. Async

Async adds queue/event bus, state storage, callback/status endpoint, and observability costs. In return, workers scale with backlogs, retry independently, and avoid holding client connections open. If queue backlogs grow large, storage/retention and invocation retry costs can rise.

### 15.3. Cold Starts and Provisioned Concurrency

Interactive sync paths are sensitive to cold starts because users wait on responses. Provisioned/warm concurrency reduces startup latency at the expense of baseline cost. Async workers can usually tolerate higher startup latency, though real-time workloads or strict queue-age SLOs still require warm capacity.

### 15.4. Optimal Batching and Concurrency

Large batches reduce invocation overhead but increase single-invocation duration, memory use, and retry blast radius. High concurrency raises throughput yet can overload downstream systems. Choose batching and concurrency based on benchmarks, dependency capacity, message-age SLOs, and retry behavior.

## 16. Real-World Scenarios

### Scenario A — Report Generation API Times Out

An API calls a PDF report generator taking 90 seconds. The gateway times out after 29 seconds; the client gets an error while the function may continue and create the file.

**Resolution:** move to async. The API authenticates, generates an operation ID, durably writes the request, and returns 202. A worker generates the report, stores the result, and updates status. The client polls or receives a callback.

### Scenario B — Queue Message Delivered Twice

A worker captures a payment successfully yet times out before acking. The message is redelivered and a new worker captures it again.

**Resolution:** use idempotency keys at the payment provider, a processed-operations store with a unique constraint, and reconciliation. Do not rely on increasing visibility timeout as the sole defense.

### Scenario C — Consumer v1 Does Not Understand New Event

Producer v2 adds enum `PARTIALLY_FULFILLED`. Consumer v1 uses an exhaustive switch and sends messages to the DLQ.

**Resolution:** deploy compatible consumers before producers, define fallbacks for unknown enums or version events separately; test backlog/replay and monitor the DLQ.

### Scenario D — Queue Backlog Grows Continuously

Producers publish 2,000 messages/minute while consumers process 1,200 messages/minute. Queue age climbs even though the function throws no errors.

**Resolution:** evaluate throughput, batching, concurrency, and dependency capacity. Scale workers within bounds, optimize processing, or rate-limit producers; monitor oldest message age and downstream saturation.

### Scenario E — API Returns 202 Yet Message Is Lost

An API writes the operation to the database, returns 202, and then tries to publish to the queue. The process crashes between the two steps, leaving the operation permanently unprocessed by workers.

**Resolution:** use a transactional outbox or equivalent durable acceptance mechanism. A publisher retries outbox records; workers are idempotent and update operation status.

### Scenario F — Consumer Rollback Breaks Backlog

Consumer v2 already received schema v2 messages. After rolling back to v1, the queue redelivers v2 messages that v1 cannot parse.

**Resolution:** preserve the queue without purging; deploy an adapter/hotfix reading both schemas or roll forward the consumer. Reconcile DLQ messages and replay after verification.

## 17. Runbook for Sync and Async Issues

| Step | Sync Path | Async Path |
| --- | --- | --- |
| 1. Identify | Request ID, route, status, caller deadline | Operation ID, event/message ID, queue/subscription |
| 2. Scope | Request rate, latency, errors, and dependencies | Publish rate, queue age/depth, consumer throughput, DLQ |
| 3. Root cause | Trace from gateway through function/dependencies | Trace/event correlation across producer, broker, consumer |
| 4. Containment | Rate limits, circuit breakers, pause rollout, or fallback | Throttle producers/concurrency, pause consumer/replay, quarantine poison messages |
| 5. Recovery | Idempotent retries or explicit errors | Retry/backoff, DLQ, controlled replay, or consumer roll-forward |
| 6. Verify | Response latency/errors and business results | Terminal operation state, backlog age, duplicates, and side effects |
| 7. Close | Record request/trace and release version | Record event schema, consumer version, message IDs, and reconciliation |

### 17.1. When Sync Times Out

1. Determine whether the server received the request and committed side effects.
2. Look up request/trace IDs and operation state.
3. Do not retry writes without an idempotency key or status lookup.
4. Lower dependency timeouts / trip circuit breakers if downstream is failing.
5. If work is long-running, migrate to async with durable acceptance.

### 17.2. When Async Backlog/DLQ Grows

1. Check publish/accepted rates vs. consumer completion rates.
2. Inspect oldest message age and concurrency/throttling.
3. Classify transient, permanent, compatibility, and poison messages.
4. Throttle producers or adjust workers within dependency capacity.
5. Preserve the DLQ; verify idempotency and schemas before replaying.
6. Inspect version rollouts and consumer compatibility.

## 18. Design Checklist

### Sync Path

- [ ] Work can complete within the end-to-end timeout budget.
- [ ] Client, gateway, function, and dependency timeouts are consistent.
- [ ] Request/correlation IDs and traces are present.
- [ ] Writes have idempotency or post-timeout status lookup.
- [ ] Dependencies have appropriate timeouts, retry budgets, and circuit breakers.
- [ ] Responses clearly separate accepted, completed, and failed.

### Async Path

- [ ] Durable acceptance before returning 202.
- [ ] Operation ID/status resource or callback contract exists.
- [ ] Consumers are idempotent and tolerate duplicate/out-of-order delivery.
- [ ] Retries have backoff/jitter, max attempts/age, and error classification.
- [ ] DLQ exists with an owner, alerts, retention, and replay procedure.
- [ ] Concurrency/batching are capped per dependency capacity.
- [ ] Queue age, completion latency, and operation state are monitored.
- [ ] Event schemas are versioned and compatible between producers/consumers.

### Deployment and Operations

- [ ] Producers and consumers pass contract tests pre-rollout.
- [ ] Consumers supporting new schemas deploy before producers when needed.
- [ ] Canary/shadow runs create no duplicate side effects.
- [ ] Rollback checks emitted messages, in-flight work, DLQs, and schema compatibility.
- [ ] Logs/traces/metrics include release version and correlation IDs.
- [ ] Reconciliation exists for payments, notifications, and external side effects.

## 19. Practice Exercises

### Exercise 1 — Choosing Sync or Async

An API accepts report-export requests that can take 5 seconds to 4 minutes. Clients currently time out after 20 seconds. Propose an appropriate API contract and processing flow.

**Hint:** sync should only authenticate, create an operation, and durably enqueue; return 202 + operation ID/status URL. Workers process async and update status; clients poll with backoff or receive callbacks.

### Exercise 2 — Timeout Yet Payment May Have Succeeded

A client calls a capture-payment API, waits 5 seconds, and times out. It is unknown whether the provider captured payment. The client wants to retry.

**Hint:** use a stable idempotency key, query operation/provider status before retrying, and persist transaction state. Never generate a new key for each retry of the same business operation.

### Exercise 3 — Calculating Backlog

A producer emits 1,500 messages/minute; a consumer processes 1,000 messages/minute for 30 minutes. Estimate backlog growth assuming no messages are dropped. Name two mitigations and one risk of solely raising concurrency.

**Hint:** a 500 messages/minute deficit adds roughly 15,000 messages to the backlog. You can scale workers within bounds, rate-limit producers, or optimize processing. Raising concurrency without limits can overload databases/dependencies.

### Exercise 4 — Event Schema During Rollout

Producer v2 adds a required `currency` field and a new enum value. Consumer v1 is still running and the queue contains old messages. Plan a compatible deployment sequence.

**Hint:** expand consumers first to read old/new events and handle unknown enums; emit new events only once consumers are ready; keep old fields/formats through retention/replay windows; contract only in a later release.

### Exercise 5 — Safe DLQ Replay

A DLQ holds 4,000 messages from consumer timeouts. Some messages may have written to the database before timing out. Propose a replay procedure.

**Hint:** classify failures, check operation/event IDs and side effects, confirm the consumer fix is deployed, use idempotency/deduplication, replay in small batches, and monitor duplicates/DLQ/operation statuses. Audit everything and never purge the DLQ before reconciliation.

## Remember

- Sync fits when callers need immediate results and operations fit within timeout/latency budgets.
- Async decouples producers and consumers in time, absorbs bursts, and supports retries, yet requires operation state, queue monitoring, and DLQs.
- `202 Accepted` confirms durable acceptance only; it does not mean the work is done.
- A timeout does not prove side effects did not occur; write operations need idempotency and status lookup.
- Queues typically distribute tasks; event buses broadcast events to multiple subscribers. Events are not RPC.
- At-least-once delivery can duplicate messages; consumers must be idempotent and replays controlled.
- Backpressure must throttle producers/concurrency to dependency capacity; queues buffer load rather than erasing it.
- Long workflows need durable state, per-step timeouts, and business-level compensation.
- Event schemas are asynchronous APIs; consumers and producers must stay compatible across rollouts and replay windows.
- Rolling back a function does not recall emitted events or side effects; reconcile and verify old/new messages.
