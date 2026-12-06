# Rolling Back Invocation Points and Auditing Events Delivered to the New Version

## 1. Why Must Serverless Rollbacks Check Both Invocation Points and Events?

In serverless, a function can be triggered by API Gateway, HTTP endpoints, queues, event buses, object storage, streams, or workflows. Many platforms allow publishing immutable versions and then using aliases, revisions, traffic rules, or endpoints to pick which version handles requests.

When a new release fails, rolling back typically means pointing the invocation target back to the previous version. Examples:

- Alias `orders-live` points to Lambda version 42; switch the alias back to version 41.
- A Cloud Run service splits 90% traffic to the new revision and 10% to the old revision; shift traffic back to the old revision.
- An API route or event subscription points to a candidate endpoint; update it back to the stable endpoint.

This operation governs future invocations per the platform's routing mechanism. It cannot recall an event already delivered, an invocation already started, a message already acknowledged by a consumer, or a side effect already written to an external system.

For instance: the new version receives an `OrderPaid` event, sends a shipment creation request, and then errors before persisting completion status. Next, the alias rolls back to the old version. The created shipment still exists; the queue may redeliver the event, and the old version may create a second shipment if idempotency is missing.

Therefore, serverless rollback requires two parallel verification tracks:

1. **Invocation routing:** which function version/revision will receive new requests or events after rollback?
2. **Event disposition:** what state are events already received, queued, dispatched, processed, retried, or completed by the new version in?

Never treat changing an alias or traffic weight as proof that all events have reverted to their pre-deployment state.

## 2. Distinguishing Version, Alias, Revision, and Invocation Point

| Component | Meaning | Role During Rollback |
| --- | --- | --- |
| Function version | Published function build, typically immutable | Specific execution target |
| Alias | Stable name pointing to a version or routing config | Target can be switched to redirect calls passing through the alias |
| Service revision | Immutable deployment of a serverless service | Version eligible to receive traffic |
| Traffic rule | Percentage or conditions routing to each revision | Controls traffic between stable/candidate |
| Trigger binding | Event source configuration invoking a function/service | Determines which endpoint/ARN the event source calls |
| Event source mapping | Bridge polling/consuming a stream or queue to invoke a function | Controls how events are fetched and passed to the function |
| Invocation | A single function execution | May be running, succeeded, failed, or timed out |
| Event/message | Event payload sent to a consumer | May be waiting, processing, processed, or retrying |

**Versions and revisions** should be treated as deployment artifacts. **Aliases and traffic rules** are mutable routing controls. **Trigger bindings** connect event sources to invocation points; they may point to an alias, service URL, revision URL, or specific function ARN.

Before rolling back, map every invocation point. If the API uses an alias while an SQS event source mapping calls a version ARN directly, reverting the alias restores API traffic without changing that consumer's target.

## 3. Event Lifecycle: How Far Did the Event Go?

An asynchronous event typically passes through multiple states. Exact state names depend on the queue, stream, event bus, and provider, yet require at least this classification:

| State | Meaning | Action Needed During Rollback |
| --- | --- | --- |
| Produced | Producer created the event | Identify event ID, schema, and timestamp |
| Accepted | Platform accepted the event | Confirm storage source and delivery contract |
| Queued/Buffered | Event waiting in queue/buffer | Identify which consumer/target will receive it upon dispatch |
| Dispatched | Event handed to endpoint/function | Record target version and delivery attempt |
| In-flight | Invocation currently running | Monitor completion/timeout; do not assume cancelled |
| Succeeded | Handler reported completion per contract | Verify side effects and business state |
| Failed | Invocation errored or timed out | Check retry policy, visibility timeout, and retry count |
| Retried | Event redelivered | Use idempotency to avoid duplicate side effects |
| Dead-lettered | Event moved to DLQ/failure destination | Retain for analysis; never auto-delete |
| Replayed | Event deliberately re-emitted | Control cohort, ordering, and idempotency |

~~~mermaid
flowchart TD
    P[Producer creates event] --> Q[Queue / stream / event bus]
    Q --> D[Dispatch to trigger target]
    D --> V[New function version]
    V --> R{Invocation result}
    R -->|Success| S[Event acknowledged]
    R -->|Error / timeout| T[Retry per delivery policy]
    T --> D
    T -->|Retries / max age exhausted| DLQ[DLQ / failure destination]
    V --> FX[Side effects: DB / payment / email]
    S --> AUD[Event audit and reconciliation]
    DLQ --> AUD
    FX --> AUD
~~~

Rolling back the invocation target does not reverse arrows in this diagram. Events already dispatched to the new version may still be running or have already created side effects.

## 4. Mapping All Invocation Points Before Rollback

A serverless service can have multiple concurrent entry points:

- HTTP/API Gateway or load balancers.
- Queue triggers such as SQS, Pub/Sub, Service Bus.
- Stream triggers such as Kinesis, DynamoDB Streams, Event Hubs.
- Event buses or event routers such as EventBridge, Eventarc.
- Object storage notifications.
- Scheduled triggers or cron jobs.
- Workflows/orchestrators invoking functions.
- Other services directly calling a function ARN, revision URL, or endpoint.
- Operators or operational scripts invoking manually.

Build an inventory:

| Source | Trigger/Integration | Current Target | What to Verify |
| --- | --- | --- | --- |
| Public API | API route | Alias/service URL | Does the route point via a stable pointer? |
| Orders queue | Event source mapping/subscription | Alias, ARN, or URL | When do queued messages resolve their target? |
| Event bus | Rule/target | Function/service endpoint | Are there retries, archives, or DLQs? |
| Workflow | Task definition | Alias/version/URL | Which target do running executions retain? |
| Schedule | Timer trigger | Function endpoint | Which target will the next tick call? |
| Manual invocation | CLI/SDK/operator | May be a specific version | Do callers bypass aliases? |

Hunt down direct version ARNs/revision URLs as well. An alias rollback does not affect callers bypassing the alias and pinning a fixed version. Similarly, a service traffic split does not necessarily govern requests sent directly to a revision's dedicated URL.

## 5. Scoping the Rollback

You do not always need to roll back all event processing. Classify symptoms:

| Symptom | Common Approach |
| --- | --- |
| New HTTP requests fail due to new code | Shift API alias/traffic back to stable |
| New events dispatch to candidate and process wrongly | Halt promotion, switch trigger target, reconcile events/side effects |
| Queue backlog grows before candidate processes events | Switch target per binding semantics, control drain rate |
| Candidate actively processing long events | Monitor in-flight work, let complete or follow cancellation contract |
| Events fail repeatedly and retry | Check retry budgets, idempotency, and DLQ |
| Events completed with corrupted business state | Run compensation/reconciliation; switching alias does not undo side effects |
| Incompatible event schemas | Retain events, switch to compatible consumer, or controlled transform/replay |
| Single tenant/route affected | Consider isolating cohort or toggling feature rather than flipping every target |

Scope the blast radius by function version, event type, tenant, region, queue partition, and release window. Explicitly state whether rollback applies to new requests, new events, backlogged events, or all three.

## 6. Safe Rollback Workflow

A general sequence:

1. **Freeze promotion:** stop increasing traffic and stop deploying further candidates.
2. **Capture evidence:** save release ID, versions, alias/traffic configs, event source configs, logs, and metrics.
3. **Inventory triggers:** identify every invocation point and actual target.
4. **Stop new candidate deliveries:** switch aliases/routes/triggers back to stable or pause consumers per policy.
5. **Handle in-flight:** monitor running invocations, timeouts, and active batches.
6. **Classify events:** group queued, dispatched, succeeded, failed, retried, and DLQ events.
7. **Verify side effects:** reconcile databases, payments, emails, shipments, and external APIs.
8. **Resume stable processing:** allow stable consumers to receive events at a controlled rate.
9. **Replay or compensate:** replay only selected events or execute compensations for erroneous side effects.
10. **Observe and close:** track backlogs, duplicates, errors, business KPIs, and record audits.

~~~mermaid
flowchart TD
    A[Detect candidate failure] --> B[Freeze promotion]
    B --> C[Inventory API, queue, stream, event bus, workflow]
    C --> D[Capture routing and event evidence]
    D --> E[Restore stable invocation pointers]
    E --> F[Inspect in-flight and queued events]
    F --> G[Reconcile completed side effects]
    G --> H{Events needing reprocessing?}
    H -->|No| I[Resume stable delivery]
    H -->|Yes| J[Controlled replay or compensation]
    J --> I
    I --> K[Verify SLO, backlog, duplicates, business state]
    K --> L[Close incident and audit]
~~~

Exact sequencing depends on provider and event source. With some queues, pausing triggers grows backlogs while keeping messages safe; with streams, preserve offsets/checkpoints and retention; with HTTP pushes, manage producer retries. Never purge queues or reset offsets just to shrink backlogs.

## 7. Rolling Back Aliases or Traffic Pointers

### 7.1. Using Aliases as Stable Invocation Contracts

Callers should target a stable alias rather than pinning versions directly in caller code. Aliases allow changing the target version without modifying every producer. However, all callers must genuinely use that alias.

Illustrative example:

~~~text
orders-live -> version 42  (current candidate)
orders-prev -> version 41  (rollback target)

Rollback:
orders-live -> version 41
~~~

Record pre/post alias targets, version numbers, routing weights, timestamps, and actors. Verify the alias points to the right version after updating; do not merely trust an update command returning success.

### 7.2. Weighted Routing

When an alias/service splits traffic:

| State | Stable | Candidate |
| --- | ---: | ---: |
| Initial canary | 95% | 5% |
| Expansion | 50% | 50% |
| Candidate failed | 100% | 0% |

Traffic weight does not mean exact percentage invocation counts over short windows. Caching, connection reuse, sampling, concurrency, and provider-specific routing can make observed shares diverge from expectations. Measure actual traffic per version.

### 7.3. Checking for Callers Bypassing the Alias

Search inside:

- API integration configurations.
- Event source mapping/subscription targets.
- Environment variables and service discovery.
- Workflow definitions.
- IaC/CloudFormation/Terraform/ARM manifests.
- CI/CD variables and operational scripts.

If direct version ARNs or revision URLs exist, decide explicitly whether they need updating. Never assume an alias rollback covers the entire system.

## 8. Queued or In-Flight Events

### 8.1. Queued Events

Events not yet pulled by consumers may route to the current target upon dispatch, or bind to a specific target depending on the integration. Verify provider semantics and source settings:

- Which service URL does the queue subscription call?
- Does the event source mapping invoke a function name, alias ARN, or version ARN?
- Does the trigger cache targets or hold separate endpoints?
- Is the target resolved at publish time, poll time, or invocation time?

Never guess from alias names. Confirm via configuration and controlled testing in a test environment.

### 8.2. Dispatched Events

Events already delivered to the new function may have entered the runtime or an internal platform queue. Switching the alias does not necessarily move that invocation back to the old version. Record request/event ID, executed version, attempt, start time, and completion status.

If an invocation has not finished:

- Monitor remaining execution time and timeouts.
- Check whether a cancellation API/contract exists.
- Avoid forcefully terminating runtimes if partial side effects may have occurred.
- If forced to stop, design handlers so operations can safely retry.

### 8.3. Completed Events

If a function reported success, do not automatically replay simply because the release rolled back. First check business state and side effects. The event may have created an order, captured payment, sent an email, or updated another system.

If the outcome is wrong, run controlled compensation/reconciliation. If the outcome is valid, keep the event marked completed and do not redeliver.

### 8.4. Retrying or DLQ Events

Preserve retry and DLQ metadata. Before redriving, classify:

- Did the event fail due to a candidate bug or a dependency?
- Can the stable version process the event?
- Does the payload have a schema stable understands?
- Could side effects have executed partially?
- Will retries cause duplicates or reorder events?

A DLQ is a quarantine zone for investigation and remediation, not temporary storage to wipe on rollback.

## 9. Idempotency and Duplicate Delivery

Many event-driven systems offer at-least-once delivery. An event may be delivered multiple times due to timeouts, lost acknowledgments, retries, or consumer crashes after side effects succeed yet before acking.

Handlers should be idempotent:

1. Producers generate a stable, unique event ID per business event.
2. Consumers store idempotency keys alongside processing outcomes in a suitable transaction.
3. Before executing side effects, check whether the event already completed.
4. Persist processing state and side effects via transactions/outboxes or equivalent consistency mechanisms.
5. Retrying the same event ID creates no second side effect.

Example:

~~~text
eventId = order-paid:ORD-1042
idempotencyKey = payment-shipment:ORD-1042

if key already completed:
    return previous result
else:
    create shipment
    persist result and idempotency key
~~~

This pseudocode illustrates logic only. In practice, checking keys and writing side effects must avoid race conditions; if side effects target external APIs, pass the idempotency key to those APIs when supported.

Idempotency does not replace event ordering, transaction design, or reconciliation. When two versions run concurrently, both must share identical namespace/key semantics to recognize already-processed events.

## 10. Event Schema Compatibility Across the Rollback Window

An event emitted by the candidate may be consumed by the stable consumer after rollback. Therefore, producer and consumer schemas must remain compatible across the coexistence window.

### 10.1. Expand–Contract for Event Contracts

A safe sequence:

1. Expand schemas additively: add optional fields or new explicitly versioned event types.
2. Deploy consumers capable of reading both old and new payloads.
3. Deploy producers emitting the new payload.
4. Monitor consumer lag and parse errors.
5. Remove old fields only after all old consumers upgrade and retention/replay windows expire.

Never change the meaning of an active field while keeping the same schema version. Fields sharing names with changed semantics cause silent corruption.

### 10.2. Recording Schema Version and Event Type

~~~json
{
  "eventId": "evt-01J...",
  "eventType": "OrderPaid",
  "schemaVersion": 2,
  "occurredAt": "2026-11-30T10:15:00Z",
  "producer": {
    "service": "orders",
    "releaseId": "orders-2.8.0"
  },
  "data": {
    "orderId": "ORD-1042",
    "amountMinor": 125000,
    "currency": "VND"
  }
}
~~~

Event metadata should identify event type/schema version and producer release. Do not put personal data or secrets into metadata unnecessarily.

### 10.3. Consumer Compatibility Matrix

| Producer | Old Consumer | New Consumer | Decision |
| --- | --- | --- | --- |
| Payload v1 | Readable | Readable | Can coexist |
| Payload v2 additive | Readable if ignoring new fields | Readable | Usually safe if contract allows |
| Payload v2 breaking | May fail or misread | Readable | Do not emit while stable consumer must still read |
| New event type | Old consumer may ignore or fail | New consumer handles | Needs explicit routing/filtering policy |

Test backward/forward compatibility before emitting new event schemas. Rolling back code does not roll back messages stored in queues or archives.

## 11. Retries, Timeouts, Batching, and Dead-Letter Handling

### 11.1. Retry Policies

Each event source has distinct retry semantics. Verify:

- Maximum retry attempts.
- Delay/backoff intervals and jitter.
- Message visibility timeout or ack deadline.
- Maximum event age/retention.
- Batch size and batch window.
- Partial batch failure semantics.
- Concurrency and maximum in-flight items.
- DLQ or failure destination.

During rollback, never raise retries infinitely to force stable to cope. Overly aggressive retries overload dependencies and cause retry storms.

### 11.2. Batches Can Contain Multiple Events

A batch invocation can partially succeed. If the handler signals a generic batch failure, the entire batch may redeliver even though some records already generated side effects.

Prefer partial batch responses when supported by the provider; report specifically which records succeeded/failed. Implement idempotency per event, not just per batch ID.

### 11.3. DLQs and Failure Destinations

Retain payload/reference, event ID, error type, attempt count, source, target version, and timestamp. Restrict access permissions and retention per data policies.

Before redriving:

1. Fix the root cause.
2. Confirm the consumer version can read the schema.
3. Test on a small cohort.
4. Check idempotency and business state.
5. Monitor duplicates, retries, and backlogs.
6. Scale redrives in controlled batches.

## 12. Tracking Events Processed by the New Version

To make rollbacks auditable, every event invocation should record audit fields:

| Field | Purpose |
| --- | --- |
| `eventId` | Identifies the business event |
| `source` / `subscription` | Origin and trigger |
| `functionName` / `service` | Invoked handler |
| `executedVersion` / `revision` | Actual executing version |
| `releaseId` | Release identifier |
| `invocationId` / `requestId` | Execution run identifier |
| `attempt` | Delivery/retry attempt number |
| `eventTime` / `receivedAt` / `startedAt` / `completedAt` | Timeline |
| `outcome` | Success, failure, timeout, partial |
| `idempotencyKey` | Key preventing duplicate side effects |
| `sideEffectReference` | Reference ID for payment/order/shipment |

Avoid logging full payloads if they contain PII or secrets. You can store event ID, schema version, hashes, and pointers to access-controlled stores.

### 12.1. Event Reporting per Release

Build queries/dashboards answering:

- How many events did the candidate receive?
- How many invocations succeeded/failed/timed out?
- How many events retried or entered the DLQ?
- How many events generated side effects?
- Are any events in an unknown state?
- Which events require replay or compensation?
- What is the current backlog and age of the oldest event?

Segment by event type, source, tenant/region where appropriate, release ID, and schema version.

### 12.2. Event Ledgers or Processing Tables

A processing ledger can store event ID, handler version, status, attempts, and side-effect references. Ledgers aid reconciliation after alias rollbacks, though they do not replace transactions/idempotency. Define retention, access controls, and how indeterminate states are resolved if a consumer crashes mid-execution.

## 13. AWS Lambda: Versions, Aliases, and Event Source Mappings

### 13.1. Publishing Versions and Pointing Aliases

Lambda versions are published to freeze code/config versions per Lambda's model. Aliases are mutable names pointing to versions. Callers should invoke alias ARNs for a stable invocation point.

Conceptual example:

~~~text
orders:41          immutable published version
orders:42          immutable published version
orders:live        alias -> version 42

Rollback:
orders:live        alias -> version 41
~~~

When updating aliases, verify `FunctionVersion` and routing configuration afterward. Save pre/post alias states for auditing.

### 13.2. APIs and Asynchronous Invocations

API Gateway or SDK callers can be configured to invoke alias ARNs. Verify whether every integration uses the alias or calls a specific version.

For asynchronous invocations, Lambda maintains an internal queue, retries, and event age limits. An accepted event bound to an execution may follow that invocation's semantics even after the alias changes. Never assume accepted events automatically switch back to the old version.

### 13.3. Event Source Mappings

SQS, Kinesis, and DynamoDB Streams typically connect via event source mappings. Verify which `FunctionName`/ARN the mapping uses: unqualified function ARN, alias ARN, or version ARN; also verify batch size, maximum batching window, retries/record age, bisect batch, and partial batch responses if used.

If a mapping invokes an alias, updating the alias can affect subsequent invocations per Lambda's target-resolution semantics. Already-polled events, active batches, or running invocations must be tracked separately. If a mapping invokes a version ARN directly, changing the alias leaves the mapping target unchanged.

### 13.4. Retries and Destinations

Check asynchronous invocation retry policies, maximum event age, and on-failure destinations or DLQs. For stream/queue mappings, verify checkpoint/iterator behavior, partial batch failures, and source retention. These settings vary by event source; do not apply one generic redrive workflow across all sources.

Never delete an event source mapping or purge a queue to "finish rollback." If disabling a mapping to halt the candidate, document backlog impact and resume steps.

## 14. Google Cloud Run and Other Function Platforms

### 14.1. Cloud Run Revisions

A Cloud Run service creates a new revision whenever configuration or image changes. Traffic can split across revisions. Rollback usually involves updating traffic allocation to send most or all traffic back to the previous revision.

Check:

- Whether the service URL uses traffic splitting.
- Whether callers invoke revision-tagged URLs directly.
- Whether Eventarc/Pub/Sub push targets point to the service URL or a revision URL.
- Whether running requests are allowed to finish.
- Which events source retries might redeliver.

Changing traffic allocation does not cancel requests already sent to the new revision. If callers hit a revision-specific URL, service traffic splits may not govern them; update those targets separately.

### 14.2. Azure Functions and Deployment Slots

Deployment slots support testing and swapping configs/code, yet slots should not be assumed identical to Lambda version aliases. Triggers, host IDs, storage bindings, and slot-specific settings have their own semantics.

Before swapping/rolling back, verify which slot owns event triggers, whether concurrent consumers exist, whether host IDs prevent duplicate processing, and which messages are acked or retrying. For queue triggers, ensure two slots do not process the same workload unintentionally.

### 14.3. Cross-Platform Principles

| Question | What to Verify |
| --- | --- |
| What is the stable invocation point? | Alias, service URL, route, slot, or subscription |
| When is the target resolved? | At event publish, dispatch, poll, or invocation |
| Are in-flight events affected? | Timeouts, cancellation, and completion semantics |
| Where do retries live? | Provider queue, event source, SDK, or application |
| Can acked events be replayed? | Archives, retention, offsets, or DLQ |
| Does rollback change triggers? | Alias updates, traffic rules, subscription targets |

Always validate against official docs and configuration for the exact provider version in use. Never assume two platforms share identical semantics merely because both are called serverless.

## 15. Replay and Compensation: Two Different Actions

### 15.1. Event Replay

Replay means redelivering an event for a consumer to reprocess. Replay only when:

- The event genuinely failed to process or projections need rebuilding.
- The consumer is fixed and schema-compatible.
- Idempotency is verified.
- Rate limits and cohorts are defined.
- Event/partition ordering is preserved if required by business rules.

Replay is not undo. If an event created a shipment or charged a payment, replaying can cause a second side effect.

### 15.2. Compensation

Compensation is a new business action offsetting an already executed side effect. Examples:

- Cancelling a mistakenly created shipment.
- Refunding an erroneous payment charge.
- Emitting an `OrderCorrected` event to repair downstream projections.
- Reverting workflow state via an audited command.

Compensations must obey business invariants, authorization approvals, and idempotency. Never edit databases manually to hide side-effect history.

### 15.3. Reconciliation

Reconciliation compares state across systems to detect missing, duplicate, or corrupted events. It can uncover:

- Succeeded events missing corresponding business records.
- Existing business records whose event ledger still shows pending.
- One event causing multiple side effects.
- Mismatched payment/shipment references.
- Consumer checkpoints advancing past improperly processed records.

Reconciliation provides essential proof before declaring an incident resolved.

## 16. Runbook: Rolling Back Invocation Targets and Auditing Events

### Before Changing Invocation Points

1. Record incident ID, service, release ID, and candidate version/revision.
2. Save current alias/traffic configurations and trigger bindings.
3. List API, queue, stream, event bus, schedule, and workflow callers.
4. Snapshot backlog, oldest event age, in-flight count, retries, and DLQ.
5. Identify the stable target and verify schema compatibility.

### During Rollback

1. Freeze promotion and stop ramping candidate traffic.
2. Switch alias/traffic pointer back to stable per runbook.
3. Verify each trigger genuinely resolves to the stable pointer.
4. If pausing consumers, preserve queue/stream data and checkpoints.
5. Monitor running invocations and incomplete batches.
6. Do not replay succeeded events before reconciling side effects.

### After Rollback

1. Verify new events dispatch to the stable target.
2. Classify candidate-received events by state.
3. Reconcile succeeded events against databases and external side effects.
4. Fix failing events/schemas before redriving.
5. Replay selectively, idempotently, and under rate limits.
6. Compensate bad side effects following business workflows.
7. Monitor backlogs, duplicates, retries, DLQs, and business KPIs.
8. Save audits and close the incident once event dispositions are clear.

### When Event State Cannot Be Determined

Keep events quarantined/on hold if supported, record IDs and evidence, and avoid bulk deletion or replay. Inspect idempotency ledgers, invocation logs, external references, and source checkpoints before deciding.

## 17. Hands-On Exercise: Rolling Back Orders Processor Without Duplicate Events

**Context:** `orders processor` v2 was released via the `orders-live` alias. Both API and queue triggers invoke the processor. The candidate partially processed an `OrderPaid` event, created a shipment, and then timed out before acknowledging the message. On-call needs to roll back to v1.

### Part A – Inventory Invocation Points

1. List API routes, queue mappings, schedules, and workflow callers.
2. Identify whether each target is an alias, version ARN, or specific URL.
3. Record candidate/stable release IDs and routing configs.
4. Snapshot backlog, in-flight invocations, retry counts, and DLQ.

**Output to record:** invocation map and event inventory.

### Part B – Roll Back Pointers

1. Freeze promotion.
2. Switch alias `orders-live` back to v1.
3. Verify API invokes v1.
4. Verify whether queue mapping calls the alias or a direct version.
5. If pausing triggers, record checkpoints/backlog and a resume plan.

**Output to record:** before/after routing and proof of actual targets.

### Part C – Reconcile Events

1. Locate event IDs received by the candidate.
2. Classify queued, in-flight, succeeded, failed, retried, and DLQ states.
3. Cross-check shipment/payment references in business databases.
4. Identify events that caused side effects despite invocation timeouts.
5. Verify the shared idempotency key between v1 and v2.

**Output to record:** event disposition table and side-effect reconciliation.

### Part D – Resume, Replay, and Compensate

1. Let the stable consumer process new events at a controlled rate.
2. Redrive failed events only after fixing root causes and checking schemas.
3. Do not replay events that already succeeded with valid shipments.
4. Run compensations for erroneous shipments/payments if needed.
5. Monitor duplicates, backlogs, oldest event age, and order completions.

**Completion criteria:** learners roll back the proper invocation points; demonstrate queued/in-flight/succeeded/failed events are classified; avoid blind replays; prevent duplicates via idempotency; and verify business state after rollback.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Changing only the alias | Other triggers keep calling old/new versions directly | Inventory every invocation point |
| Assuming alias rollback cancels in-flight invocations | Side effects complete or fail mid-way | Monitor in-flight runs and completion |
| Replaying all candidate events | Duplicate orders/payments/shipments | Classify events and enforce idempotency |
| Purging queues to clear backlogs | Data loss and broken audits | Retain events; pause/throttle consumers safely |
| Resetting stream checkpoints arbitrarily | Missed or duplicated data | Track offsets and retention |
| Skipping schema checks | Stable consumer fails to parse new payloads | Expand–contract and compatibility tests |
| Retrying too aggressively | Retry storms overload dependencies | Backoff, jitter, and concurrency caps |
| Ignoring partial batch failures | Succeeded records redeliver | Partial failure responses and per-event idempotency |
| Failing to reconcile external side effects | Incident persists post-rollback | Ledgers, reconciliation, and compensation |
| Logging full payloads | Leaks PII/secrets | Log IDs, versions, hashes, and references |

## 19. Checklist for Serverless Rollback and Event Disposition

### Invocation Routing

- [ ] Stable and candidate versions/revisions identified.
- [ ] APIs, queues, streams, event buses, schedules, and workflows inventoried.
- [ ] Callers using direct version ARNs or revision URLs located.
- [ ] Aliases/traffic pointers switched and verified post-update.
- [ ] Trigger bindings inspected individually rather than inferred from API routes.

### Event Disposition

- [ ] Backlogs, oldest event age, in-flight runs, retries, and DLQ recorded.
- [ ] Queued/dispatched/succeeded/failed/retried states classified.
- [ ] Events handled by the candidate identified.
- [ ] Invocation timeouts not blindly assumed to lack side effects.
- [ ] Succeeded events not replayed without explicit reason.

### Data Safety

- [ ] Stable consumer reads event schemas throughout the rollback window.
- [ ] Idempotency keys remain consistent across versions.
- [ ] Side effects reconciled against business databases/external systems.
- [ ] Replays are selective, rate-limited, and order-preserving where needed.
- [ ] Compensations have approvals, audits, and idempotency.

### Recovery and Observability

- [ ] Retries/backoff/visibility timeouts/ack deadlines verified.
- [ ] DLQ/failure destinations preserved with a redrive plan.
- [ ] Event logs capture event ID, source, release/version, attempt, and outcome.
- [ ] Backlogs, duplicates, errors, latency, and business KPIs monitored.
- [ ] Audit records kept for before/after routing and event disposition.

**Remember:** rolling back an alias or traffic pointer changes only the destination of calls governed by that pointer. Dispatched events, running invocations, and completed side effects require separate verification. Inventory every trigger, classify events by state, preserve queues/checkpoints, enforce idempotency, replay selectively, and compensate when business rules require.
