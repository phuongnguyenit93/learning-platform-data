# Handling Retries, Duplicates, and In-Flight Messages When Switching Versions

When deploying a new version of a serverless function, in-flight requests may still be executing on the old version while new invocations are already routed to the new version. With queues or event sources, messages may be actively processing, awaiting retry, received but unacknowledged, or sitting in a dead-letter queue. Merely switching an alias or traffic route without managing these states can cause the same business operation to execute twice, route messages through diverging logic, or make the new version reject older events.

This lesson belongs to the **Serverless Deployment** chapter of DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, the module comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level. Learners will understand invocation and message lifecycles during version transitions, design retries and idempotency, handle partial batch failures, preserve ordering with FIFO/streams, manage DLQs and replays, maintain schema compatibility, and build a runbook for safe serverless version transitions.

## 1. Why Can Switching Serverless Versions Cause Retries and Duplicates?

Serverless typically separates the moment an event is received from the moment processing finishes. The platform may accept an event, place it in a queue, invoke a function, wait for the result, and only then acknowledge the message or commit a checkpoint. Deploying a new version does not necessarily halt invocations that have already started.

A message can be in any of these states:

- Sitting in the queue not yet received by a consumer.
- Polled/received and actively executing in an invocation.
- Business logic completed, yet acknowledgment has not been recorded.
- Invocation timed out/crashed so the platform cannot tell whether side effects occurred.
- Retried after a transient error.
- Moved to a dead-letter queue (DLQ) after exhausting attempts.
- Sitting in a stream partition awaiting consumer checkpoint.

A classic scenario:

1. Function v1 receives an order-creation message.
2. v1 writes the order to the database and calls the payment provider.
3. The invocation times out before acknowledgment is recorded.
4. The queue considers the message incomplete and redelivers it.
5. Meanwhile, the alias switches to v2.
6. v2 receives the same message again and risks creating a duplicate order or double-charging without idempotency.

The problem is not that the new version received an old message; the problem is that the system cannot tell whether the event already produced side effects and fails to protect business invariants against repeated execution.

## 2. Distinguishing Invocation, Message Delivery, and Business Completion

These three concepts must be tracked separately:

| Concept | Meaning | Example |
| --- | --- | --- |
| Invocation | One platform execution of a function | Function v2 is invoked with event E123 |
| Delivery/receipt | Queue or event source hands a message to a consumer | Message E123 is received with a receipt/visibility lease |
| Business completion | Business work finished and state persisted durably | Order O123 created and payment authorization recorded |

An invocation returning success does not automatically prove every external side effect is consistent. Conversely, an invocation timeout does not prove side effects did not occur. Durable business state and an idempotency key are required to establish outcomes.

### At-Least-Once Is the Standard Safe Assumption

Many queues/event sources provide at-least-once delivery: messages can be redelivered if the consumer fails to acknowledge, times out, loses connection, or fails to commit a checkpoint. This trade-off prevents message loss at the cost of allowing duplicates.

Some platforms offer modes or features approaching exactly-once within a narrow scope, but never generalize that to all side effects. Databases, payment providers, email services, webhooks, and systems outside the queue do not automatically join the same transaction. Consumer designs must tolerate events being delivered multiple times.

## 3. Message Lifecycle When Deploying a New Version

For a queue-triggered function, a general cycle:

~~~text
Producer publishes event
          |
          v
      Queue / Stream
          |
          v
Event source receives message
          |
          v
Function version selected
          |
          v
   Execute handler
          |
     +----+----+
     |         |
     v         v
  Success    Failure / timeout
     |         |
     v         v
 Ack /       Retry / visibility
 checkpoint  timeout / redelivery
     |         |
     v         v
 Complete    Max attempts reached?
               |
          +----+----+
          |         |
          v         v
         No        Yes
          |         |
          v         v
        Retry      DLQ / failure destination
~~~

During a version change, exactly when the function version is resolved depends on the platform and how the trigger/alias is configured. Already-started invocations may continue on old code; new invocations may route to new code after routing updates. Previously received messages may retry later after the alias already points to a different version.

Consequently, during a transition window, both v1 and v2 may handle messages of the same event type. Compatibility must be designed across this window.

## 4. Identifying Queued, Running, and Retrying Messages

Before deploying, collect an inventory per queue/stream:

- Message count and oldest message age.
- Visible vs. invisible/in-flight message counts.
- Approximate receive count or delivery attempts.
- Consumer concurrency and invocation duration.
- Retry rate, timeouts, and failure rate.
- DLQ depth and age of oldest message.
- Stream consumer lag, partitions/offsets, or checkpoints.
- Version/alias currently handling invocations.
- Batch size and partial batch failures.

Not every platform exposes exact metrics or individual message states. For instance, queues may report approximate counts; streams report consumer lag and checkpoints rather than per-message states. Combine provider telemetry with application logs/traces to correlate event IDs with invocations and business records.

### State Tracking Table

| State | Risk During Version Change | Control |
| --- | --- | --- |
| Pending/visible | New messages may route to v2 | v2 must understand current schemas |
| In-flight | v1 invocations may still run as alias changes | Allow draining/completion or handle overlap |
| Retry pending | Next attempt may run on v2 | v2 must be compatible with old events and idempotent |
| Ack pending | Side effects happened yet message remains unacked | Deduplicate by event/business key |
| DLQ | Aged failed messages may replay on a different version | Record schema/version and replay policy |
| Stream lag | Older events processed after newer ones if partition/checkpoint misbehaves | Preserve ordering and consumer compatibility |

## 5. Retry Policy: Distinguishing Transient vs. Permanent Errors

Retries help when errors are likely to self-heal:

- Brief network timeouts.
- Rate limits or throttling.
- Database failovers.
- Temporarily unavailable dependencies.
- Short-lived cold starts or capacity shortfalls.

Retries do not fix permanent errors:

- Malformed payload schemas.
- Missing required fields.
- Violated business invariants.
- Expired credentials or persistent permission errors.
- Code bugs causing every execution to fail.
- Event versions unsupported by the consumer.

Retrying permanent errors infinitely lets poison messages stall other messages, inflates costs, and pounds dependencies.

### Exponential Backoff and Jitter

A common strategy increases wait time with retry count:

$$
delay_n = min(delay_{max}, delay_{base} \times 2^n)
$$

Random jitter can be added so many invocations do not retry at the exact same instant after an outage. Exact formulas depend on the platform; many services offer built-in managed retry policies.

### Error Classification

| Error Type | Examples | Action |
| --- | --- | --- |
| Transient | 503, connection reset, throttling | Retry with backoff and caps |
| Rate limited | HTTP 429 or quota exceeded | Respect Retry-After/quotas and lower concurrency |
| Permanent payload | Invalid schema, missing required field | Do not retry blindly; quarantine/DLQ and investigate |
| Business rejection | Order already cancelled or ineligible | Record intentional business outcome; do not treat every rejection as an infra failure |
| Dependency/config | Bad credentials, wrong endpoint | Alert and fix config; cap retries |
| Unknown | Timeout with unclear side-effect state | Safe retry via idempotency/reconciliation |

Never swallow exceptions and return success solely to prevent retries. If a handler cannot establish the business outcome, record reconcilable state or let the message retry under a safe policy.

## 6. Visibility Timeouts, Function Timeouts, and Message Leases

With visibility-timeout/lease queues, when a consumer receives a message, the queue temporarily hides it from other consumers. If processing exceeds the lease without extension, the message reappears while the first invocation is still running. Two consumers can then process the same event concurrently.

For visibility-timeout queues, maintain this relationship:

$$
T_{visibility} > T_{function} + T_{margin}
$$

Where:

- `T_visibility` is how long the message stays hidden after receipt.
- `T_function` is the maximum invocation timeout.
- `T_margin` is the buffer for scheduling, acknowledgment, and networking.

This is a standard configuration rule, not a substitute for idempotency. For long-running functions, extend the visibility/lease per provider capabilities or split the work.

### Example

If the maximum function timeout is 120 seconds, a 60-second visibility timeout is too short: the message can be redelivered while the first invocation is still running. Set visibility greater than the timeout plus margin per the queue provider's guidance, then measure actual processing time and consider recovery when workers hang.

### Lease Renewal

For long jobs, consumers can renew leases/visibility while actively processing. Renewals must have upper bounds and heartbeats. If the process dies, the lease eventually expires so the message can be reprocessed. Thus, duplicates can still happen after crashes; idempotency remains mandatory.

## 7. Idempotency: Processing an Event Multiple Times with One Business Outcome

Idempotency means executing the same request repeatedly produces no extra business side effects. Define a stable key representing the operation—never use the invocation ID, because every retry gets a new invocation ID.

Example keys:

- `event_id` if producers generate a unique ID preserved across retries.
- `order_id + operation_type` for a specific action.
- `payment_intent_id` for payment authorization.
- `tenant_id + external_request_id` for partner requests.

### General Idempotency Workflow

1. Receive event and extract the idempotency key.
2. Check whether the key is already completed or currently in progress.
3. If already completed, return the prior result without re-running side effects.
4. If not, claim the key atomically (e.g., unique constraint).
5. Execute business logic and compute the result.
6. Persist completed state and result durably.
7. Acknowledge the message only after business state is safely persisted.

### Example Idempotency Table

~~~sql
CREATE TABLE processed_events (
    event_id        VARCHAR(128) PRIMARY KEY,
    operation       VARCHAR(80) NOT NULL,
    status          VARCHAR(20) NOT NULL,
    result_ref      VARCHAR(128),
    created_at      TIMESTAMP NOT NULL,
    completed_at    TIMESTAMP
);
~~~

A unique key on `event_id` prevents two racing invocations from inserting duplicate processing records. Applications must handle duplicate-key conflicts by reading existing state rather than failing into endless retries.

### Beware the InProgress State

If an invocation claims a key and crashes before completing, the record can remain stuck in `InProgress`. Store a lease/owner/heartbeat or start timestamp so a recovery process can tell whether an operation is still running or stale. Do not clear `InProgress` records too aggressively, as the earlier invocation may still be executing side effects.

### Transaction Boundaries

When supported by the database, write the business record and idempotency completion in the same transaction. This prevents cases where an order commits yet the idempotency record fails to update, or vice versa. For external side effects, add mechanisms such as provider idempotency keys, transactional outboxes, or reconciliation.

## 8. Idempotency with External Side Effects

A database transaction cannot span email providers, payment gateways, shipping APIs, or webhook receivers. Example:

1. Function sends a payment capture request.
2. Payment provider captures successfully.
3. Network timeout prevents the function from receiving the response.
4. Function retries and sends capture again.

If the provider supports idempotency keys, pass the same key on every retry of that operation. If not, persist a request reference, query provider status before retrying, and maintain a reconciliation process.

| Side Effect | Duplication Prevention |
| --- | --- |
| Payment authorization/capture | Provider idempotency key, payment intent ID, and reconciliation |
| Shipment creation | External operation ID; check existing shipment before re-creating |
| Sending email/SMS | Outbox with unique event ID; provider dedup if supported |
| Webhooks | Stable delivery ID, receiver dedup, and retry signatures |
| Object/file writes | Deterministic object key and conditional writes |
| Publishing events | Transactional outbox and unique event ID |

If a side effect cannot be made idempotent natively, model the operation as a state machine with a status-verification step before retrying. Never treat a timeout as guaranteed failure.

## 9. Handling Concurrent Duplicates and Race Conditions

Two invocations can process the same event concurrently due to visibility timeout expiration, queue redelivery, or producer duplicates. Checking idempotency and writing results in two separate operations still leaves a race:

~~~text
Invocation A: SELECT event_id -> not found
Invocation B: SELECT event_id -> not found
Invocation A: create order
Invocation B: create order
~~~

Use unique constraints, conditional writes, compare-and-swap, transactions, or leased locks to claim the operation atomically. Only one invocation wins the transition from New to InProgress.

State transition example:

~~~text
NEW
 |
 | atomic claim
 v
IN_PROGRESS
 |
 +-------> COMPLETED
 |
 +-------> RETRYABLE_FAILURE
 |
 +-------> PERMANENT_FAILURE
~~~

Never hold distributed locks indefinitely. Locks need leases, owner IDs, and recovery when owners die. For ordered workloads, partition/aggregate keys help serialize operations per entity.

## 10. Batch Processing and Partial Batch Failures

Many serverless event sources deliver a batch of messages per invocation to cut overhead. If one message fails, platform behavior depends on the trigger and configuration:

- It may retry the entire batch.
- It may acknowledge the entire batch if the handler returns success.
- It may support reporting failed items so only failed items retry.
- For streams, it may halt at the failing record and retry from that checkpoint/sequence.

If a handler processes 9 of 10 messages successfully and one fails, retrying the whole batch re-runs the first 9 messages. Per-item idempotency is necessary even when the platform supports partial batch responses.

### Batch Processing Workflow

1. Parse the batch and validate each record.
2. Process each record with its own idempotency key.
3. Persist results durably for successful records.
4. Collect IDs/sequences of failed records.
5. Return a response matching the event source's partial-failure contract.
6. Ensure successful records do not repeat side effects if the batch retries.

### Conceptual Response Example

~~~json
{
  "batchItemFailures": [
    { "itemIdentifier": "message-008" }
  ]
}
~~~

Exact field names and formats depend on runtime/provider. Return only items that genuinely need retrying. Returning the whole batch inflates cost and duplicates; omitting failed items drops messages from retry flows.

### Batch Size and Duration Limits

Larger batches boost throughput yet:

- Increase invocation duration.
- Increase memory and payload size.
- Make retries costlier without partial-failure support.
- Increase concurrent operations hitting dependencies.
- Widen the blast radius of schema or code bugs.

Choose batch size based on p95 processing time, function timeout, payload limits, downstream capacity, and ordering semantics.

## 11. FIFO Queues, Ordering, and Message Groups

With ordered queues like FIFO, ordering is usually guaranteed within a message group or partition, not necessarily across the entire queue. Retries and poison messages can block subsequent messages in the same group.

When switching versions:

- v2 must understand old messages remaining in the queue.
- Do not change partition/group key semantics unexpectedly.
- Do not let v1 and v2 process the same group simultaneously if ordering requires a single consumer.
- Never acknowledge messages before side effects are durable.
- Preserve idempotency across redeliveries.
- Check provider deduplication windows and do not rely solely on them.

### Poison Messages in FIFO

A persistently failing message can block later messages in the same group. Define a quarantine/DLQ policy and rules for skipping, repairing payloads, or replaying after a fix. Dropping a message can lose a business step; record the business decision explicitly.

## 12. Stream Processing and Checkpoints During Deployments

With streams/event logs, consumers track offsets/sequences or checkpoints. During deployments, manage:

- Consumer groups and partition assignments.
- Last committed checkpoint.
- Records in progress when a process stops.
- Rebalances and handoffs between consumer instances.
- Retries of failing records.
- In-partition ordering.
- Event schema versions.

If a consumer commits a checkpoint before side effects complete, a crash loses work. If it commits side effects yet crashes before writing the checkpoint, records reprocess. This is why idempotency and transaction/outbox or proper checkpoint protocols are essential.

### Checkpoint Rules

Advance a checkpoint past a record only once every prior record in that ordering scope has been durably processed per system semantics. Never skip failing records just to drop consumer lag if doing so violates business rules.

### Rebalancing During Deployments

When consumer instances terminate or scale, partitions can be reassigned. An old consumer may have begun processing a record without committing the checkpoint, and a new consumer may receive it again. Use graceful shutdown to stop pulling new batches, safely finish or abort current work, commit checkpoints cleanly, and rely on idempotency for redeliveries.

## 13. DLQ: Isolating Messages That Fail After Retries

A dead-letter queue separates persistently failing messages from the main flow so they do not block healthy workloads. A DLQ is not a trash bin; it is a queue needing an owner, dashboard, retention, and triage procedures.

Each DLQ message should be traceable with:

- Original event/message ID.
- Source queue/topic/stream and partition/sequence if applicable.
- First received time and last attempt time.
- Receive/attempt count.
- Error category and sanitized error summary.
- Producer version and schema version if available.
- Consumer/function version that attempted processing.
- Correlation/trace ID.
- Business key and operation state.

Never log secrets, tokens, or sensitive payloads in error logs. If payloads contain personal data, enforce retention, encryption, and access control.

### When to Send to the DLQ?

- Retries exhausted per policy.
- Invalid payload or unsupported schema.
- Business error needing human intervention.
- Message age exceeds allowed processing window.
- Persistent dependency/config failure requiring isolation from the main flow.

Do not dump all errors straight into the DLQ during a recoverable transient outage. Conversely, never retry poison messages indefinitely.

## 14. Replaying DLQs After Switching Versions

Replaying DLQ messages can feed very old events into the current version. The new consumer must handle historical schemas or use a transformation/version adapter.

Before replaying:

1. Identify why messages entered the DLQ.
2. Confirm the root bug is fixed and dependencies are healthy.
3. Identify message schema and producer versions.
4. Verify the target consumer version supports the payloads.
5. Check whether operations already completed partially.
6. Verify idempotency keys and business state.
7. Choose full replay or small batches.
8. Monitor rate, errors, duplicates, and downstream capacity.

### Never Replay Blindly

If payment already captured yet the message failed while writing order status, replaying the whole event could capture again. Before replaying, query providers or reconcile to establish transaction state and execute only missing steps.

### Version-Aware Replay

Options include:

- Replaying through the current consumer version if backward compatibility is tested.
- Routing to a pinned consumer version dedicated to old schemas.
- Transforming old events into the new canonical schema via a versioned adapter.
- Redriving message groups after business-owner approval.

Record the replay batch ID, operator, message count, source DLQ, target version, and results. Replays must be pauseable and resumable without creating duplicates.

## 15. Event Schema Compatibility During Function Version Transitions

Messages sitting in queues may have been emitted by producers days or multiple releases ago. Never assume every payload conforms to the latest schema.

Principles:

- Version event schemas.
- Prefer additive changes.
- Consumers accept optional fields and unknown values per policy.
- Never change the meaning of an existing field without changing the version.
- Keep readers for old schemas as long as queues/DLQs still contain old events.
- Use a schema registry/contract tests where appropriate.
- Maintain adapters or upcasters for historical events.
- Define support windows and how expired events are handled.

### Versioned Event Example

~~~json
{
  "event_id": "evt-9021",
  "event_type": "OrderCreated",
  "schema_version": 2,
  "occurred_at": "2026-11-30T08:00:00Z",
  "data": {
    "order_id": "ord-102",
    "currency": "VND",
    "total_minor_units": 1250000
  }
}
~~~

Consumers should dispatch on `schema_version` or parse into a canonical model. Never use application version as event schema version; producers and consumers deploy independently.

### Expand–Migrate–Contract for Events

1. Deploy consumers reading both old and new schemas.
2. Verify new consumers handle backlogged messages.
3. Deploy producers emitting the new schema.
4. Monitor consumer lag, DLQ, and parse errors.
5. Wait until old queues/streams/DLQs drain or have a replay plan.
6. Drop old schema support only once no events remain to be processed.

## 16. Shifting Traffic Between Function Versions

Many serverless platforms support immutable versions and aliases/stages pointing to versions. An alias can switch from v1 to v2 or distribute a share of invocations to each version if the provider supports weighted routing.

Concepts:

- **Unqualified/latest function:** mutable state updated on deploy.
- **Published version:** identified code/config snapshot.
- **Alias/stage:** stable name pointing to a version or routing config.
- **Event source mapping/trigger:** connects queues/streams to functions.
- **Concurrency/reserved capacity:** limits simultaneous invocations.

### Alias Cutover

Before switching:

- v2 is published with an immutable version ID.
- Config/secret revisions are correct.
- Event schemas are compatible.
- v2 has passed smoke tests and dependency checks.
- Idempotency store is shared or semantically consistent across v1/v2.
- Concurrency and downstream capacity are sufficient.
- The actual executing version of each invocation can be identified.

After switching the alias, pending or retrying messages may route to the new version. In-flight invocations may finish on the old version per platform semantics. Check your specific provider to know whether the alias is resolved at invoke time, event source polling, or per batch; never assume cutover migrates running invocations.

### Weighted Routing and Canary

If the platform supports weighted aliases, a small percentage of invocations can go to v2. However, with queue triggers, invocation percentage does not necessarily equal business message share:

- Batch sizes vary.
- Retries cluster on specific messages.
- Function versions may have different processing times.
- Event source mappings have separate concurrency/pollers.
- Message groups/partitions enforce ordering.

To canary event processing, observe message counts, business operation counts, and retries by version—not just invocation ratios.

## 17. Handling In-Flight Invocations During Version Transitions

Not all serverless platforms provide VM-style draining. For managed functions, the platform may let already-started invocations run until completion or timeout while routing new invocations to the current version.

Handler design:

- Each invocation operates within a clear timeout bound.
- Never store business state solely in execution-environment memory.
- Persist checkpoints/state durably before acknowledgment.
- Use idempotency for retries and overlap.
- Set dependency timeouts sufficiently below function timeout to allow cleanup.
- Propagate cancellation/deadlines if supported by the runtime.
- Never start new side effects once safe processing time has expired.

### Deployment Window

When switching aliases:

1. Record pre-cutover alias/version.
2. Publish new version.
3. Run validation on the new version with test events.
4. Shift a small share or switch the alias per plan.
5. Monitor invocations by version, retries, and message lag.
6. Wait for old invocations to finish or time out within bounds.
7. Verify no old executions remain outside rollback/compatibility windows if the platform exposes that data.
8. Continue promoting or revert the alias.

You cannot conclude v1 has stopped processing merely because the alias now points to v2. Prior invocations, separate triggers, or other consumers may still invoke v1.

## 18. Controlling Concurrency and Backpressure

After cutover, v2 may receive traffic faster than downstream databases or APIs can handle. Retries further amplify load.

Mechanisms to inspect:

- Reserved/provisioned concurrency or equivalent concurrency caps.
- Queue maximum concurrency or event source scaling.
- Batch size and batching window.
- Rate limits toward dependencies.
- Circuit breakers and timeouts.
- Backpressure, pausing triggers, or throttling poll rates.
- Retry backoff and maximum attempts.

### Retry Storms

If a dependency fails, many invocations may fail around the same time and retry simultaneously. This creates a retry storm, prolonging dependency overload.

Mitigate using:

- Exponential backoff with jitter.
- Caps on retries and concurrency.
- Circuit breakers/admission control.
- Queue buffering and DLQs.
- Batch size caps.
- Not retrying payload/permanent errors.
- Monitoring retry rates alongside dependency saturation.

Never raise concurrency just to shrink queue lag if databases or downstream services are already saturated. That can widen the outage.

## 19. Rolling Back Function Versions While Keeping Messages Safe

Rolling an alias back to v1 does not revert already-processed messages. It affects only invocations routed after the alias changes. In-flight, retrying, and DLQ messages must be tracked separately.

### Rollback Sequence

1. Pause promotion and record current version/alias.
2. Identify whether errors come from v2 code, config, schema, or dependencies.
3. Check whether v1 understands messages/events created or updated by v2.
4. Check how far v2 side effects progressed.
5. If compatible, switch the alias/traffic back to v1.
6. Preserve the shared idempotency store and business state.
7. Monitor retries, in-flight work, queue lag, and DLQs.
8. Reconcile operations in indeterminate states.
9. Record which version processed which events and open an incident/follow-up for any data issues.

### When Not to Roll Back

- v2 wrote state that v1 cannot read.
- New event schemas were emitted that v1 cannot parse.
- A destructive migration completed.
- External side effects occurred with no way to query state.
- v1 contains bugs or vulnerabilities making rollback unsafe.

In these scenarios, prioritize pausing triggers/lowering concurrency, preserving messages, fixing v2, or releasing a compatible version. An adapter or roll-forward may be needed instead of reverting the alias to v1.

## 20. Hands-On Exercise: Switching Order Processor Versions with Queued Messages

**Context:** Order Processor v1 processes messages from a queue. The team prepares v2 to add a delivery window field and alter the Notification Service call. The queue has pending messages, several in-flight messages, and old events in the DLQ. The function has a 90-second timeout, and the queue uses a visibility timeout. The database uses a `processed_events` table to prevent duplicates.

### Part A — Pre-Deploy Assessment

1. Record visible, in-flight, oldest age, and receive counts.
2. Record queue retry policy, visibility timeout, DLQ, and retention.
3. Identify schema versions of pending and DLQ messages.
4. Verify v2 reads old events and v1 is unaffected by data written by v2.
5. Check the shared idempotency key across v1/v2.
6. Check whether the Notification provider supports idempotency or delivery-status lookup.

### Part B — Preparing v2

1. Publish v2 as an immutable version.
2. Run test events for both old and new schemas.
3. Verify duplicate events return the old result without resending notifications.
4. Check timeouts, batch size, concurrency, and dependency limits.
5. Verify visibility timeout exceeds max function duration plus margin per queue policy.
6. Confirm metrics/logs include event ID, function version, and attempt count.

### Part C — Switching Versions

1. Route a small share of invocations or a consumer cohort to v2.
2. Monitor successes/errors/retries by version.
3. Check message age, in-flight count, queue lag, and DLQ.
4. Compare business operation counts with message delivery counts.
5. Increase traffic once samples suffice and no duplicate/ordering regressions appear.
6. Wait for running v1 invocations to finish within bounds before ending release watch.

### Part D — Error Handling and Replay

1. If an old-schema event fails, keep it in the DLQ and identify root cause.
2. Inspect order/payment/notification state before replaying.
3. Pick a compatible consumer version or transform events through an adapter.
4. Replay in small batches with original idempotency keys.
5. Verify no duplicate orders/payments/notifications occur.
6. Record replay batch ID, processing version, and reconciliation outcomes.

### Part E — Rollback Drill

1. Simulate a v2 failure using a test flag in the lab environment.
2. Verify v1 is compatible with state and events generated by v2.
3. Switch the alias back to v1 if compatibility gates pass.
4. Monitor running invocations, retries, and pending messages.
5. Reconcile business state and verify queue progress resumes.

### Results Log

| Item | Evidence to Record |
| --- | --- |
| Versions | Function version, alias, config revision, and cutover timestamp |
| Queue state | Visible, in-flight, oldest age, receive count, and lag |
| Retries | Attempts, backoff, timeouts, and failure categories |
| Idempotency | Keys, state transitions, duplicates detected, and result references |
| Batch/ordering | Batch size, partial failures, partitions/groups, and checkpoints |
| DLQ | Message IDs, schema versions, errors, attempts, and replay status |
| Compatibility | v1/v2 reading old/new events and shared data state |
| Side effects | Payment/notification/provider operations and reconciliation |
| Observability | Invocation versions, errors, duration, concurrency, and downstream saturation |
| Recovery | Alias rollback/roll-forward, trigger pauses, and message handling |

## 21. Runbook for Version Transitions with Queues or Streams

### Pre-Deploy

1. Identify queues/topics/streams and owners.
2. Record baseline queue depth, oldest age, in-flight, retries, and DLQ.
3. Identify remaining event schema versions.
4. Check idempotency and external side effects.
5. Verify timeouts, visibility/leases, batching, and retry policies.
6. Confirm old/new versions are compatible with pending messages.
7. Identify how to pause triggers or cap concurrency during an incident.

### During Deploy

1. Publish an immutable function version.
2. Run contract/smoke tests with old and new events.
3. Shift the alias or event source by batch/cohort.
4. Monitor invocations by version and message processing.
5. Do not promote when retries, duplicates, DLQs, or lag breach gates.
6. Keep the ability to reroute or pause consumers per the runbook.

### Post-Deploy

1. Verify queues/streams continue making progress.
2. Compare delivery counts with business completion counts.
3. Monitor DLQ and oldest message age.
4. Reconcile side effects and `InProgress` states.
5. Confirm no old invocations/versions remain beyond expected windows.
6. Update runbooks, event schema support windows, and release records.

## 22. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating invocation timeout as no side effects | Retries can duplicate payments/orders | Query state and enforce idempotency |
| Using invocation ID as idempotency key | Every retry gets a new key | Use stable event ID / business operation ID |
| Visibility timeout shorter than processing time | Two invocations process one message simultaneously | Adjust lease/timeout and maintain idempotency |
| Infinite retries on poison messages | Queue stalls and costs spike | Cap attempts, classify errors, and use DLQ |
| Retrying entire batch on single item failure | Succeeded records re-execute | Partial batch failure and per-item idempotency |
| Committing checkpoint before side effects | Crashes can lose business work | Commit via safe transaction/semantics |
| Replaying DLQ without reconciliation | Completed side effects repeat | Query business/provider state before replay |
| v2 cannot read old events | Backlogged messages fail en masse | Schema compatibility and versioned adapters |
| Deleting v1 immediately after alias switch | In-flight calls or rollback lose recovery path | Retain versions through rollback window |
| Raising concurrency during an outage | Retry storms overload dependencies | Backpressure, jitter, circuit breakers |
| Separate idempotency stores across versions | Same event treated as new on each version | Shared keyspace/store or controlled migration |
| Swallowing exceptions and returning success | Messages acked despite incomplete work | Persist explicit state, retry, or quarantine |

## 23. Exercise Completion Criteria

Learners complete the lesson when they can:

1. Describe the lifecycle of invocation, delivery, acknowledgment, and business completion.
2. Explain at-least-once delivery and why duplicates appear.
3. Design retry policies distinguishing transient and permanent failures.
4. Configure timeouts, visibility/leases, and heartbeats aligned with processing duration.
5. Build stable idempotency keys and persist state atomically.
6. Prevent concurrent duplicates and external side effects.
7. Handle batch partial failures, FIFO ordering, and stream checkpoints.
8. Manage DLQs, version-aware replays, and pre-replay reconciliation.
9. Maintain event schema compatibility while v1/v2 coexist.
10. Shift aliases/traffic while monitoring in-flight invocations and message retries.
11. Control concurrency/backpressure and detect retry storms.
12. Write a rollback/roll-forward runbook for function versions and queue state.

Switching serverless versions does not make pending messages, in-flight invocations, or executed side effects vanish. A safe release must handle both old and new events, retries and duplicates, preserve proper ordering/checkpoints, and inspect business state before replaying. When idempotency, schema compatibility, DLQs, and per-version observability are prepared upfront, teams can shift traffic between versions without turning routine retries into duplicate transactions or lost messages.
