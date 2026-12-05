# Controlled replay

In systems using application events, replay is the deliberate redelivery of a stored event so a listener or consumer processes it again. Replay helps recover from failures, rebuild read models, and reprocess data after logic fixes. However, a redelivered event can re-trigger side effects such as deducting inventory, sending emails, or charging payments. Therefore, replay requires a clear scope, preconditions before running, load limits, and an audit trail.

In Spring Modulith, the Event Publication Registry supports tracking incomplete publications and resubmitting them. The registry serves the delivery lifecycle of events to listeners within the application; it is not a full event store for replaying all completed historical events. When historical data replay is needed, the application must have an event store or outbox that meets retention, lookup, and contract versioning requirements.

This lesson distinguishes retry, replay, and compensation; walks through replay planning, selecting the right set of events and listeners, protecting side effects, throttling throughput, monitoring outcomes, and testing the recovery workflow.

## 1. Distinguishing retry, replay, and compensation

These three operations may appear in the same recovery process, but they serve different goals.

| Operation | Goal | Input | Expected outcome |
|---|---|---|---|
| Retry | Re-attempt a failed delivery or processing caused by a recoverable error | Pending publication/message or failed attempt | Complete the original work |
| Replay | Proactively replay a stored event within a selected scope | Historical event or incomplete publication | Listener/consumer reprocesses the event under defined policy |
| Compensation | Execute compensating business logic to address an outcome that already occurred and is no longer appropriate | Business state and completed steps | Bring workflow to an acceptable business state |

Example: a service committed an order and recorded the `OrderPlaced` publication. The inventory reservation listener timed out. Retry is attempting to redeliver the still-incomplete publication. If the listener completed, yet a read model was built incorrectly due to a bug, replay is re-reading historical events to rebuild the read model. If funds were already captured but the order was canceled, compensation may issue a refund request; replaying `OrderPlaced` cannot undo a payment capture on its own.

Do not treat replay as a "re-run everything" button. Before executing, know who will receive the events, which side effects may repeat, and what data will be created or modified.

## 2. Where does replay fit in Spring Modulith?

### 2.1. Event Publication Registry tracks publications to listeners

When an application event is published inside a transaction and matching transactional listeners exist, the Spring Modulith Event Publication Registry records a publication per listener. With a durable store participating in the same transaction, publication records commit alongside business data.

After a listener processes successfully, the corresponding publication is marked completed. If the listener fails, the publication remains in an incomplete state so the system can recover it. Spring Modulith provides the `IncompleteEventPublications` API to query and resubmit incomplete publications.

This is a useful recovery mechanism for situations such as:

- A listener throws an exception because a dependent service is temporarily unavailable.
- The application stops after commit but before the listener finishes.
- A configuration error is fixed and incomplete publications need to be redelivered.

Resubmitting incomplete publications is retry/recovery within the publication lifecycle. It is not synonymous with replaying every event ever published.

### 2.2. The registry is not an event store

The Event Publication Registry stores event-delivery state to registered listeners. Once a publication completes, whether the record is kept or purged depends on configuration and retention policy. Never assume the registry always holds the application's complete event history.

If you need to replay an already-completed event, you must have an appropriate historical data source, for example:

- An outbox storing integration events in the business transaction and retaining records per retention policy.
- A dedicated event store persisting immutable events by aggregate and sequence.
- A dedicated archive/audit store with clear payload contracts, identifiers, and timestamps.

An outbox record already marked `SENT` can serve as a replay source if payloads are retained long enough and can be read safely. However, never turn replay into bulk-flipping `SENT` records back to `PENDING`. That approach easily causes the relay to resend messages without a dedicated replay request, scope, or audit record.

### 2.3. Choosing the mechanism by scenario

| Scenario | Appropriate mechanism |
|---|---|
| Publication incomplete due to listener failure | Resubmit publication via `IncompleteEventPublications` |
| A read model needs rebuilding from historical events | Replay into a separate projection/read model from an event store or archive |
| An integration message needs resending to a broker | Controlled replay from outbox/archive via a dedicated replay pipeline |
| A completed business step needs reversing | Compensation via a new business command/event |
| A specific data bug needs fixing | Evaluate source data, select relevant events/aggregates, and create a controlled replay request |

If you only need to recover incomplete publications, prefer Spring Modulith's built-in recovery API. If you need to replay historical events, design a dedicated storage source and replay pipeline rather than treating the registry as a full historical event log.

## 3. Defining replay target and scope

A good replay request answers: why replay is needed, which events are selected, which listeners/consumers receive them, which target data is affected, and what conditions stop the process.

### 3.1. Selecting by stable identifiers

You can narrow the event set using one or more criteria:

- Specific event ID or list of event IDs.
- Aggregate ID and aggregate sequence range.
- Event type and schema version.
- `occurredAt` range, if timestamps carry clear business meaning.
- Tenant or data partition in multi-tenant applications.
- Target consumer/projection to rebuild.

Prefer stable identifiers such as event ID and aggregate sequence. Time ranges can accidentally include or exclude boundary events, especially when multiple events share the same timestamp or clocks skew across nodes.

If selecting via a dynamic query, results may shift while replay is running. Build a fixed manifest containing the list of event IDs and processing order before starting. A manifest supports preview, resume, audit, and count reconciliation.

### 3.2. Verifying data before running

Before delivering events, verify:

1. Events exist in the source store and payloads are readable.
2. Event types and schema versions are supported by the target consumer.
3. Aggregate/sequence gaps do not exist if the flow requires ordering.
4. Events do not cross permitted tenant or data boundaries.
5. Target consumer is healthy and has adequate capacity.
6. Replay will not re-trigger disallowed side effects.
7. Event count and payload volume fall within approved limits.

If an event cannot be deserialized or the consumer does not support its schema, place it on an error list before running. Do not skip format errors and continue without recording rejected events.

### 3.3. Previewing before execution

Preview mode only reads the source and returns a plan:

- Replay request ID and reason.
- Event type, schema version, target consumer/projection.
- Number of selected events and rejected events.
- Sequence/time range and affected aggregates.
- Number of events already processed previously by the consumer.
- Expected rate, duration, and concurrency limit.
- Unmet preconditions or warnings needing operator review.

Preview must not emit events or write side effects. After approval, freeze the manifest so the live run processes the exact event set that was previewed.

## 4. Replay request model and audit

Replay is an operational activity capable of mutating system state. Represent it as a request with its own lifecycle rather than an ad-hoc command run in a console.

A replay request can store the following fields:

| Field | Meaning |
|---|---|
| `replay_id` | Unique identifier of the replay run |
| `reason` | Business/technical justification |
| `source` | Event store, outbox archive, or publication registry |
| `selection` | Approved filter and event ID manifest |
| `target` | Target listener, consumer, or projection |
| `requested_by` / `approved_by` | Requester and approver per policy |
| `requested_at` / `approved_at` | Request and approval timestamps |
| `status` | `PREVIEWED`, `APPROVED`, `RUNNING`, `PAUSED`, `COMPLETED`, `FAILED`, or `CANCELLED` |
| `cursor` | Processed position within the manifest |
| `counters` | Total, succeeded, skipped, failed, retried |
| `rate_limit` | Throughput and concurrency caps |
| `correlation_id` | Identifier linking logs, traces, and events generated by the replay |

These states are a reference model; systems may use different names, yet must clearly separate approval, execution, and terminal states.

Overview state flow:

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PREVIEWED: Check scope
    PREVIEWED --> APPROVED: Approve
    PREVIEWED --> DRAFT: Adjust scope
    APPROVED --> RUNNING: Start
    RUNNING --> PAUSED: Pause
    PAUSED --> RUNNING: Resume
    RUNNING --> COMPLETED: Complete
    RUNNING --> FAILED: Unrecoverable error
    FAILED --> RUNNING: Controlled restart
    DRAFT --> CANCELLED: Cancel
    PREVIEWED --> CANCELLED: Cancel
    APPROVED --> CANCELLED: Cancel
~~~

Audit records must keep the requester, approver, reason, scope, manifest, rate configuration, outcomes, and resume history. Do not overwrite an old request when changing scope; create a new request or store a new manifest version linked to the original request.

### 4.1. Example request structure

This is an illustrative Java model for the application layer; persistence and access control must be implemented according to your infrastructure:

~~~java
public record ReplayRequest(
        UUID replayId,
        String reason,
        String target,
        List<UUID> eventIds,
        Instant requestedAt,
        String requestedBy,
        String correlationId
) {
    public ReplayRequest {
        if (replayId == null) {
            throw new IllegalArgumentException("replayId is required");
        }
        if (reason == null || reason.isBlank()) {
            throw new IllegalArgumentException("reason is required");
        }
        if (target == null || target.isBlank()) {
            throw new IllegalArgumentException("target is required");
        }
        eventIds = List.copyOf(eventIds);
        if (eventIds.isEmpty()) {
            throw new IllegalArgumentException("eventIds must not be empty");
        }
    }
}
~~~

In real systems, requests typically reference a separately stored manifest rather than embedding a huge list in a single object. Limit request size and enforce access control by target, tenant, and event type.

## 5. Designing the replay execution flow

A replay worker should separate planning from execution. This enables pausing, resuming, and investigating without regenerating the scope from scratch.

### 5.1. Batch reading and checkpointing

Do not load the entire event history into memory. Read the manifest in small batches—for instance, tens or hundreds of events depending on payload size and capacity. After each batch, save the cursor and counters in a dedicated transaction.

The cursor should rely on a stable position in the manifest or sequence, not merely a query offset that might shift. When a worker restarts, it resumes from the latest committed checkpoint.

Execution sequence:

1. Claim the replay request with a lease so only one worker owns it at a time.
2. Read the next batch of events from the manifest.
3. Validate event type, schema, target, and idempotency preconditions.
4. Deliver events to the target consumer within concurrency limits.
5. Record per-event or per-batch outcomes.
6. Commit the checkpoint after processing status has been durably persisted.
7. Repeat until the manifest finishes or the request is paused/canceled.

Never update the cursor before batch outcomes are recorded. If a worker stops between processing and writing the checkpoint, some events may be redelivered; consumers must still be idempotent.

### 5.2. Isolating replay from live event streams

A large replay can consume workers, connection pools, and broker resources needed by the live event stream. Separate queues or executors, apply independent concurrency limits, and prioritize live traffic if business requirements dictate.

If replay feeds the same listener as live events, define an ordering policy. You can route replayed events into the same aggregate partition/queue to serialize execution, or run into a separate projection. Never assume reading events in order from a database guarantees ordered listener execution when multiple asynchronous workers run.

### 5.3. Rate limiting and backpressure

Replay throughput must adjust to the capacity of consumers and downstream dependencies. Common limits include:

- Events per second.
- Concurrent batches in flight.
- Batch size by event count or total bytes.
- Concurrent retries.
- Consumer backlog and latency thresholds.
- Per-tenant or per-aggregate limits where needed.

When consumer latency climbs, queues grow rapidly, or error rates exceed thresholds, the worker should slow down automatically or pause. Once the system stabilizes, throughput can step back up within approved settings.

A simple controller can start with fixed limits; introduce adaptive rate control only once metrics are reliable and rules are explicit. Avoid unbounded speed-up when queues shrink, as that can create sudden load spikes.

### 5.4. Pause, resume, and cancel

Pause stops pulling new batches while letting in-flight batches finish or stopping at a safe boundary. Resume continues from the saved checkpoint. Cancel marks the request so it stops running; it does not erase already-processed results and does not automatically undo side effects that already occurred.

If a worker loses its lease, another worker can claim the request after the lease expires. Each batch must verify ownership/lease before committing a checkpoint so a stale worker cannot keep updating after losing ownership.

## 6. Idempotency and side effects during replay

Replay frequently redelivers events that have already been processed once. Therefore, consumers must have a clear strategy for duplicate events and for the purpose of the replay.

### 6.1. Deduplication during delivery recovery

For retries or redeliveries due to network errors, the same event ID must never produce side effects twice. Consumers can record processed event IDs with a unique constraint:

~~~sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(150) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Within the same transaction as the business update, the consumer records the event ID. If the unique key already exists, the event is treated as processed. Do not separate writing the deduplication marker from the business update; otherwise the system could mark an event processed even though side effects rolled back, or vice versa.

Example:

~~~java
@Transactional
public void handle(OrderPlaced event) {
    boolean firstDelivery = processedEvents.tryRegister(
            "inventory-reservation",
            event.eventId()
    );

    if (!firstDelivery) {
        return;
    }

    inventory.reserveFor(event.orderId());
}
~~~

`tryRegister` must rely on an insert guarded by a unique constraint and return `false` when the key already exists. Recording the event and updating inventory must share the same database transaction.

### 6.2. Replaying read models vs. replaying side effects

For read models, the safest approach is typically rebuilding a new projection from scratch:

1. Create a new projection generation or a new table/namespace.
2. Read historical events in the required order.
3. Write data into the new projection.
4. Reconcile record counts, sequences, and invariants.
5. Cut queries over to the new projection in a controlled switch step.
6. Retain the old projection long enough to support rolling back the cutover.

A new generation provides an isolated idempotency space for the projection. Reusing the current projection's deduplication table would skip all historical events and prevent rebuilding the new projection.

For side effects such as charging funds, sending emails, creating shipments, or deducting inventory, replaying historical events can repeat real-world actions. Never disable deduplication just to "let it re-run." Define the business objective and use a new command with its own idempotency key, or an approved compensation workflow.

### 6.3. Calling external systems

A consumer might update its local database and then call a payment API or send an email. A database transaction cannot wrap external HTTP calls. If the consumer stops after the external service executed the call but before recording the outcome, the next replay may call it again.

Prefer application-generated idempotency keys passed to external APIs whenever the provider supports them. Store request IDs, response IDs, and outcome statuses for reconciliation. If an API lacks idempotency support, design a lookup or reconciliation step before resending.

## 7. Ordering, versioning, and consistency

### 7.1. Preserving ordering within an aggregate

Events belonging to the same aggregate may need to be processed in ascending sequence order. Replaying events of the same aggregate in parallel can cause a newer version to arrive before an older one and corrupt state.

Use aggregate sequence or version to:

- Sort events per aggregate.
- Detect missing or duplicate sequences.
- Maintain sequential processing per aggregate when needed.
- Persist per-aggregate checkpoints when partitioning replay.

Do not enforce global ordering if business rules only require per-aggregate ordering. Global ordering usually lowers throughput and increases contention.

### 7.2. Managing schema versions

Historical events may have been produced by older application versions. Replay consumers must understand the corresponding schema versions or transform payloads through a controlled upcaster/adapter layer.

Never edit original payloads inside the event store to match a new consumer. Keep events immutable and apply transformations upon reading. Test both old and new payloads, including missing fields, default values, and enum changes.

If safe conversion is impossible, place the event in a manual-handling state and record the exact reason. Skipping events silently can leave projections incomplete; continuing recklessly can produce invalid state.

### 7.3. Late and out-of-order events

If historical events are replayed concurrently with live events, a consumer may receive an older event after already processing a newer one. Define a clear policy:

- Projections can rebuild from a fixed snapshot/sequence and then catch up on newer events.
- Consumers can reject events with sequences lower than the current checkpoint.
- The replay stream can target a separate projection generation to avoid colliding with the live stream.

Never use `occurredAt` as the sole criterion for deciding whether an event is newer or older. System clocks can drift; sequence or aggregate version is more reliable when available.

## 8. Compensation when replay is not the right fix

Replay does not reverse business state. When a step has already produced an external outcome, the system usually needs a compensating action with its own semantics.

Order placement workflow example:

~~~mermaid
sequenceDiagram
    participant O as Order
    participant P as Payment
    participant I as Inventory
    participant S as Shipping

    O->>P: Capture payment
    P-->>O: PaymentCaptured
    O->>I: Reserve inventory
    I-->>O: ReservationFailed
    O->>P: Request refund
    P-->>O: RefundCompleted
    O->>O: Mark order as compensation completed
~~~

`RefundRequested` is a new business action, not a replay of `PaymentCaptured`. Compensation can fail or time out, so it likewise requires durable publication, retries, idempotency, and audit trails.

Key principles:

- Compensation must have its own identifier and reference the original action.
- Do not assume compensation always restores the exact starting state; some domains only allow an approximately equivalent offsetting action.
- Determine compensation order in reverse of completed workflow steps.
- Each compensating step must be idempotent and have dedicated tracking state.
- If compensation cannot complete automatically, raise an alert and route to manual handling.

For long-running workflows across multiple modules, a saga/process manager can track progress, timeouts, retries, and compensation. Events describe outcomes that occurred; commands request next steps; compensation is a dedicated business command/event addressing consequences.

## 9. Monitoring and investigating a replay run

All replay logs and metrics must carry `replay_id` and `correlation_id`. For each event, record `event_id`, `aggregate_id`, `sequence`, `event_type`, `schema_version`, `target`, and processing outcome.

Metrics to monitor:

- Total events in manifest, processed, skipped, failed, and pending.
- Throughput in events/second and batch sizes.
- Consumer latency, queue depth, and active worker count.
- Duplicate events deduplicated.
- Events failing deserialization or schema support checks.
- Retry counts and age of the oldest failing event.
- Progress per aggregate/partition and current checkpoint.

A dashboard should show whether a replay request is running, paused, or failed; which events are failing; and the most recent failure reason. Logs should contain enough context to trace back to the source event without logging sensitive payloads.

Once replay finishes, reconcile:

- Total events in the manifest against succeeded, skipped, and failed counts.
- Start/end sequences and any missing gaps.
- Record totals or projection checksums where available.
- Critical business invariants.
- Live event backlog after replay completes.

Never treat `COMPLETED` status as sole proof of data correctness. It only indicates the worker finished processing the manifest under the request's policy; outcome reconciliation is still required.

## 10. Testing controlled replay

Test event selection logic, worker controls, and consumer behavior upon duplicate events. Key scenarios:

| Scenario | Outcome to verify |
|---|---|
| Preview a fixed event set | Manifest has exact event IDs, target, and count |
| Unsupported schema event | Marked failed prior to delivery or routed to error handling |
| Worker crashes after delivering batch before checkpoint | Events can be redelivered without duplicating side effects |
| Pause during processing | No new batches accepted past a safe boundary |
| Resume after restart | Continues from durable checkpoint |
| Lease expires and another worker claims | Old worker cannot commit checkpoints after losing ownership |
| Two events for same aggregate | Sequence ordering preserved when business rules require |
| Consumer already processed event | Duplicate delivery is deduplicated |
| New projection generation | Historical events apply cleanly to the new generation |
| External API side effects | Idempotency key or reconciliation prevents duplicate actions |
| Compensation fails | State persisted, retried, and alerted |
| Cancel request | Stops at safe boundary and preserves audit/existing outcomes |

Tests should use real storage and transactions for critical guarantees. Mocking a replay service only proves the coordinator calls the right port; it does not prove checkpoints, unique constraints, or atomic commits behave as intended.

## 11. Sample operational workflow

A production replay procedure can be organized as follows:

1. Identify the failure and objective: recover incomplete publications, rebuild a projection, or resend integration messages.
2. Choose the appropriate event source and verify retention, schema, and sequence.
3. Create a replay request with specific reason, target, and scope.
4. Run preview, generate a fixed manifest, and reconcile counts.
5. Verify consumer idempotency, side-effect guards, rate limits, and ordering.
6. Approve the request per operational policy.
7. Execute in batches, persist checkpoints, and monitor metrics and logs.
8. Pause if load thresholds are exceeded or data errors appear; resume after fixing root causes.
9. Reconcile outcomes, live backlog, and business invariants.
10. Close the request, save audit records, and retain the report for traceability.

If replay fails, do not automatically widen the scope or crank up speed to "catch up." First inspect the failing event, side-effect state, and last committed checkpoint.

## 12. Common design mistakes

**Using the Event Publication Registry as an event store.** The registry tracks publications to listeners; it does not inherently keep every completed event forever. Use a separate historical source when long-term replay is needed.

**Resubmitting all publications without filtering.** This can cause load spikes and invoke listeners outside the scope needing recovery. Filter by age, event, or listener where APIs support it and throttle throughput.

**Replaying directly from a shifting time-range query.** The event set may change between preview and execution. Freeze a manifest by ID/sequence.

**Skipping idempotency because a `replay_id` exists.** A replay ID identifies the run; it does not prevent the same event from firing side effects twice. Consumers still need proper deduplication keys.

**Disabling deduplication to rebuild projections.** That risks repeating side effects. Use a separate generation/namespace for read models.

**Replaying historical events to reverse business state.** Old events describe what already happened. Use new commands and compensation for offsetting actions.

**Running unbounded replay.** Replay can overwhelm listeners and downstream dependencies. Use batching, rate limits, backpressure, and pause controls.

**Omitting audit trails.** Without knowing who replayed, why, and what scope, investigating side effects or explaining data changes becomes hard. Persist requests, manifests, approvers, and outcomes.

**Neglecting event version checks.** Old payloads may be incompatible with current consumers. Use schema versions and tested upcasters.

Controlled replay is an operational workflow with explicit state, a fixed scope, duplicate-safe consumers, and reconcilable outcomes. Spring Modulith supports recovering incomplete publications; replaying historical events requires suitable storage and a dedicated execution flow. When the goal is to correct an already-occurred business outcome, build a semantically explicit compensating action rather than replaying old events.
