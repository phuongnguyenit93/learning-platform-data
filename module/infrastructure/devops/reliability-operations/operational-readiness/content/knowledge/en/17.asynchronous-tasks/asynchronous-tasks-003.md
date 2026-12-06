# Verifying Behavior for Duplicate, Late, or Malformed Messages

Asynchronous processing systems must accept that a message can be delivered multiple times, arrive out of order, appear past its business deadline, or fail to match the schema currently supported by a consumer. These are normal occurrences in distributed environments: producers retry after timeouts, brokers redeliver when consumers disconnect, partitions process concurrently, and newer application versions can emit payloads that older consumers do not yet understand. Without designing and verifying for these scenarios, systems can create duplicate transactions, overwrite newer state with stale updates, process expired data, or allow one bad message to block an entire queue.

In the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, asynchronous handling ties directly to data integrity, capacity, observability, dependencies, and incident response. This lesson covers defining delivery semantics, designing idempotency and deduplication, handling ordering and late arrivals, validating schemas/payloads, classifying retries, quarantining poison messages, managing dead-letter queues, and executing controlled replays. The goal is to prove a service handles duplicate, late, or malformed messages properly without losing critical data, repeating side effects, or letting backlogs exceed bounds.

## 1. Why don't messages always arrive once and in order?

A message broker or event transport typically provides certain storage and delivery guarantees, but end-to-end business outcomes depend on producers, consumers, databases, and external systems.

Common scenarios:

- A producer sends a message and misses the acknowledgement due to a timeout; the producer resends even though the broker already accepted the first copy.
- A broker delivers a message to a consumer, which writes to the database and then disconnects before acknowledging; the broker redelivers the message.
- A consumer takes longer to process than the visibility timeout or lease; the message is delivered to another consumer while the first is still running.
- Consumers process multiple partitions or same-key messages in parallel, causing completion order to differ from emission order.
- Retry delays cause an older message to arrive after a newer one.
- Producers and consumers deploy asynchronously, causing new payload versions to reach older consumers.
- Messages are delayed by backlogs, partition rebalances, slow dependencies, or repeated retries.
- Payloads lack required fields, have wrong data types, use invalid encoding, or violate business rules.

Therefore, distinguish three layers:

1. **Delivery:** how many times the broker delivers a message, in what order, and when it considers the message handled.
2. **Processing:** how the consumer validates, deduplicates, checks versions, and executes logic.
3. **Business effect:** how many times databases, payment providers, email services, or other systems can be impacted.

A broker may provide exactly-once guarantees within a specific transaction or stream-processing boundary, yet that does not automatically make external side effects happen once. Consumers still require idempotency, transaction boundaries, and reconciliation.

### 1.1. Delivery semantics models

| Semantics | Meaning | Consequence for consumer |
|---|---|---|
| At-most-once | Messages may be lost, but are not redelivered once confirmed per transport semantics. | Consumers must tolerate missing events or reconcile against the source. |
| At-least-once | Messages are redelivered until acknowledged or a termination policy is met. | Duplicates must be expected; handlers must be idempotent. |
| Scoped exactly-once | System guarantees single processing outcome within a specific transaction/boundary. | Boundary must be clearly understood; external side effects still need protection. |

Do not simply write "broker supports exactly-once" in a design doc. Explicitly state semantics for producer, broker, consumer offsets, database transactions, and external APIs. Any step outside the transaction boundary must be designed to tolerate retries or reconcile.

## 2. Designing verifiable message contracts

A consumer can only process safely when messages contain identifiers, versions, and metadata sufficient to establish origin, order, and business timing.

### 2.1. Recommended metadata fields

| Field | Purpose | Notes |
|---|---|---|
| `message_id` / `event_id` | Uniquely identifies a logical event. | Do not generate a new ID when retrying the same event. |
| `event_type` | Identifies event type and corresponding handler. | Use stable names; avoid inferring solely from topic name. |
| `schema_version` | Identifies payload structure and semantics. | Pair with a compatibility policy and registry where appropriate. |
| `aggregate_id` / `entity_id` | Identifies the impacted entity or aggregate. | Often used as partition key when per-entity ordering is needed. |
| `aggregate_version` / `sequence` | Represents order of changes within an entity. | Must be generated by an authoritative source. |
| `occurred_at` | When the event occurred in the business domain. | Not necessarily equal to publish time. |
| `published_at` | When the producer emitted the message. | Useful for measuring producer delay. |
| `correlation_id` / `trace_id` | Connects steps across a workflow. | Avoid putting personal data or secrets in metadata. |
| `causation_id` | Traces the command/event that triggered this event. | Aids root-cause and causal-chain investigations. |
| `idempotency_key` | Deduplication key for a business operation. | Scope and retention duration must be defined. |
| `expires_at` / `deadline` | Timestamp after which the message loses processing value. | Driven by business policy, not just broker TTL. |
| `tenant_id` | Partitions data and policy by tenant. | Must be authenticated; never trust unverified client claims. |

### 2.2. Event envelope example

```json
{
  "message_id": "evt-01JEXAMPLE8W2",
  "event_type": "OrderStatusChanged",
  "schema_version": 3,
  "aggregate_id": "order-48291",
  "aggregate_version": 17,
  "occurred_at": "2026-12-01T09:14:22Z",
  "published_at": "2026-12-01T09:14:23Z",
  "correlation_id": "checkout-req-7f21",
  "causation_id": "cmd-approve-order-128",
  "idempotency_key": "order-48291:status:17",
  "expires_at": "2026-12-01T10:14:22Z",
  "payload": {
    "previous_status": "PENDING",
    "new_status": "CONFIRMED"
  }
}
```

This is an illustrative example. Actual IDs, timestamps, and payloads must follow organizational data contracts. Do not use `occurred_at` as an absolute ordering signal across producers when clocks can drift; authoritative sequences are better suited for controlling aggregate order.

### 2.3. Contracts must define semantics, not just data types

A payload can pass structural schema validation yet remain invalid for business logic. For example, `amount` is a valid number yet negative in a capture event; `new_status` is a string yet outside the state machine. Contracts should specify:

- Required/optional fields and default semantics.
- Data types, formats, enums, and size limits.
- Null, empty, and unknown-field rules.
- Units, currencies, timezones, and precision.
- Meaning of timestamps, sequences, and versions.
- Backward/forward compatibility rules.
- Business invariants and rejection conditions.
- Sensitive data and masking policies.

## 3. Handling duplicate messages: idempotency and deduplication

Consumers should be designed so that reprocessing the same message causes no additional business effect. This is idempotency: executing the same operation multiple times for the same logical identity yields an end result equivalent to executing it once.

### 3.1. Distinguishing event ID and idempotency key

- `event_id` identifies a specific message/event in a stream.
- `idempotency_key` identifies a business intent or operation to protect against repetition.

Two messages can have different event IDs yet share the same idempotency key if a producer regenerates an event for the same operation. Conversely, the same event ID delivered multiple times must still be treated as one logical event.

The scope of an idempotency key must be explicit: global, tenant, aggregate, operation, or API endpoint. If keys are unique only per tenant, the dedup store must include tenant in the unique key to prevent cross-tenant collisions.

### 3.2. Inbox/deduplication table

A common pattern is storing processed event IDs in a database with a unique constraint. Recording completion and updating business data should share the same transaction when supported by the same database.

```sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(100) NOT NULL,
    message_id VARCHAR(200) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    result_reference VARCHAR(200),
    PRIMARY KEY (consumer_name, message_id)
);
```

Conceptual flow:

```text
BEGIN TRANSACTION
  INSERT processed_messages(consumer_name, message_id, processed_at)
  If unique conflict: message already processed -> skip business effect
  If insert succeeds:
      validate business preconditions
      update business records
      store result/reference if needed
COMMIT
ACK message
```

If the database commits but ACK fails, the broker may redeliver; the unique constraint lets the consumer detect that the message was already handled. If ACK happens before commit and the consumer crashes, the message may be lost before the business transaction completes. Commit/ACK ordering and transaction boundaries must therefore be verified.

### 3.3. Atomicity between dedup and business effect

Do not commit the dedup marker in one transaction and update business data in another without a recovery mechanism. If the consumer crashes after committing the marker but before the business update, redeliveries will be skipped even though the business effect never occurred.

Prefer:

- Dedup marker and business updates in the same database transaction.
- Unique constraints to prevent race conditions across concurrent consumers.
- Explicit processing/completed states for multi-step long-running work.
- Outbox or idempotency-key-enabled APIs for external side effects.
- Reconciliation to detect intermediate states or unknown outcomes.

### 3.4. Idempotency with external APIs

When a consumer calls a payment provider, email service, or partner API, a local database transaction cannot cover the external HTTP request. Pass a stable idempotency key if the provider supports it, persist request/result references, and implement a status lookup flow for timeouts.

For example, a timed-out call to a payment provider does not mean the transaction failed. The consumer must not submit a new charge with a fresh key. It must look up the transaction using the existing key/reference or retry per the provider's contract to avoid double-charging.

### 3.5. Outbox pattern for producers

Producers often need to update business state and publish an event. If the database commit succeeds but publishing fails, consumers miss the event; if publishing succeeds but the database transaction rolls back, the event describes non-existent state.

The transactional outbox writes the business update and outbox record in the same transaction. A relay reads the outbox and publishes messages; because the relay may republish if it crashes before marking records sent, consumers still require idempotency.

```mermaid
flowchart LR
    C[Command] --> T[Database transaction]
    T --> B[(Business state)]
    T --> O[(Outbox record)]
    O --> R[Outbox relay]
    R --> Q[(Message broker)]
    Q --> I[Consumer inbox/dedup]
    I --> D[(Consumer business state)]
```

## 4. Handling late and out-of-order messages

In distributed systems, arrival time at a consumer does not necessarily mirror event occurrence order. Retries, partitioning, parallelism, and network delays can cause older messages to arrive after newer ones.

### 4.1. Distinguishing time dimensions

- **Event time / occurred time:** when the event happened in the business domain.
- **Publish time:** when the producer emitted the message.
- **Ingest time:** when the broker accepted the message.
- **Processing time:** when the consumer starts or finishes processing.

Differences between these points measure producer delay, broker delay, and consumer lag. Never replace sequence numbers with timestamps when ordering is critical.

### 4.2. Per-key/aggregate ordering

If events for the same order must remain ordered, the producer can use `aggregate_id` as the partition key to keep them within one partition, depending on broker semantics. Consumers must still inspect `aggregate_version` because retries, replays, or multiple sources can create unexpected sequences.

Global ordering is expensive and restricts concurrency. Define the required ordering scope: per aggregate, account, tenant, partition, or system-wide. For most workflows, entity-level ordering suffices.

### 4.3. Using sequence/version to detect stale events

Suppose a consumer has applied version 18 of an order, and version 17 arrives late. Depending on semantics, the consumer can:

- Ignore it if semantics permit and version 18 already subsumes the older state.
- Route it to reconciliation if the event carries a side effect not derivable from current state.
- Quarantine it if sequence gaps or invalid versions occur.

Do not blindly drop every lower-version event. Some events represent distinct transactions rather than state snapshots; dropping them can lose audit trails or side effects. Contracts must clarify whether events represent state snapshots, deltas, or immutable facts.

### 4.4. Handling sequence gaps

If a consumer is at version 18 and receives version 20, version 19 may be missing. Depending on the domain:

- Temporarily hold message 20 in a bounded buffer/queue while waiting for 19.
- Request replay from the producer/source or query authoritative state.
- Transition the aggregate to a state requiring reconciliation.
- Quarantine the message if wait limits expire or the gap is unrecoverable.

Buffers must have strict limits on count, bytes, and age; otherwise, prolonged gaps can cause unbounded memory or backlog growth.

### 4.5. Late events and business deadlines

A late message may still be valid for historical recording while no longer allowed to trigger actions. For example, a cancellation event arriving after delivery can be recorded for auditing without automatically issuing a refund or reverting state illegally.

Distinguish:

- **Late but valid:** arrived late yet still applicable under business rules.
- **Expired:** past its deadline and barred from executing side effects.
- **Stale:** lower version than already-known state.
- **Out-of-order:** arrived out of sequence/causality order.
- **Unprocessable:** cannot be handled due to missing data or contract violation.

Consumers must evaluate `expires_at` or business deadlines using reliable clocks rather than relying solely on broker TTL. When expired, record an `expired` outcome, emit a result event, or route to quarantine per policy instead of silently deleting.

## 5. Inspecting malformed or invalid messages

Invalid payloads can fail at multiple layers. Distinguish parsing/schema failures from business validation failures and environment errors to choose the right response.

### 5.1. Failure categories

| Category | Example | Typical action |
|---|---|---|
| Encoding/serialization | Unparseable JSON, invalid UTF-8 byte sequence. | Quarantine/DLQ; do not infinitely retry the same payload. |
| Schema mismatch | Missing required field, wrong type, unsupported version. | Controlled rejection; inspect producer/contract; DLQ if unprocessable. |
| Semantic validation | Negative amount, invalid state, unsupported currency. | Reject/quarantine and route to business owner. |
| Referential validation | Missing entity or invalid reference. | Bounded retry if data may arrive later; otherwise quarantine. |
| Authorization/tenant | Invalid tenant, principal unauthorized for event. | Security handling; do not retry like a transient error. |
| Resource/size limit | Oversized payload, excessive nesting, disallowed attachment. | Reject/quarantine; protect parser and memory. |
| Transient dependency | Database timeout, network reset, provider rate limit. | Retry with backoff/jitter and budget. |
| Consumer defect | Bug in handler or mapping logic. | Pause/throttle consumer, fix code, and replay under control. |

### 5.2. Multi-layered validation

Consumers should validate in an order that fails fast and protects resources:

1. **Transport envelope:** message has minimum metadata, valid size, and valid encoding.
2. **Authentication/trust:** producer identity, signature, or source queue/topic is valid.
3. **Schema:** version, fields, types, enums, and required constraints.
4. **Semantic validation:** values satisfy business rules.
5. **Authorization/tenant:** event is allowed to affect this aggregate/tenant.
6. **State transition:** current state allows transitioning to the new state.
7. **Idempotency/ordering:** check whether already processed, stale, or gapped.
8. **Execution preconditions:** dependencies, resources, and business locks are ready.

Do not log entire invalid payloads if they may contain personal information, tokens, or sensitive data. Log message IDs, schema versions, classified errors, and restricted-access payload references, applying redaction/masking per policy.

### 5.3. Schema evolution and unknown fields

Consumers may receive new fields from a producer deployed earlier. If schema policy permits, older consumers should ignore unknown fields that do not alter semantics. However, unknown enums or new status values can affect logic; do not coerce them to defaults without explicit rules.

Schema management requires:

- Clear compatibility policies (backward, forward, or full).
- Versioning and a schema registry/contract repository.
- Consumer-driven contract tests where applicable.
- Compatible producer/consumer rollout procedures.
- Overlap windows and retirement plans for old versions.
- Safe handling of unknown enums/fields.

### 5.4. Parser limits and resource protection

Enforce limits on payload size, nesting depth, collection length, decompressed size, and processing time. Do not blindly trust `Content-Length` or producer-supplied metadata if the transport does not enforce them. Protect against zip bombs, deeply nested payloads, and high-element messages that exhaust memory or CPU.

## 6. Classified retries, backoff, and limits

Retries are suited for transient errors. Retrying a message with an invalid schema or business invariant violation rarely fixes it; it only prolongs backlogs and wastes capacity.

### 6.1. Retryable vs. non-retryable classification

| Error | Retry? | Notes |
|---|---|---|
| Network timeout/reset | Bounded | Outcome may be unknown; requires idempotency. |
| Database unavailable/deadlock | Bounded | Backoff; check whether transaction already committed. |
| Provider 429/temporary 503 | Per contract | Honor `Retry-After` and quotas. |
| Consumer process crash | Broker redelivery | Handler must be idempotent with proper visibility/lease settings. |
| Invalid JSON/schema | Usually no auto-retry | Quarantine/DLQ and fix producer/contract. |
| Business rule rejected | Usually no retry | Record rejection outcome or await a valid command. |
| Unauthorized/tenant mismatch | Do not retry as transient | Security review and audit. |
| Missing reference that may arrive late | Time-bounded retry | Use delay/deadline and attempt limits. |
| Unknown internal error | Cautious retry | Cap attempts; alert on bug and prevent retry storms. |

### 6.2. Exponential backoff and jitter

Wait intervals can grow with the attempt count:

\[
delay_n = min(maxDelay, baseDelay \times 2^n) + jitter
\]

Jitter prevents consumers from retrying in lockstep when a dependency recovers. Cap total retry duration and attempt counts; actual implementations can use full jitter or equal jitter depending on library support.

### 6.3. Retry budgets and deadlines

A retry budget caps the extra load created by retries. Once exhausted, messages can be held, moved to a DLQ, or flagged for investigation per policy. Never let retries consume all capacity meant for new traffic.

Each message needs an appropriate deadline or TTL. Continuing infinite retries after work loses value only inflates backlogs. Upon expiration, record an explicit `expired` result and execute compensation or notification per the business contract.

### 6.4. Avoiding multi-layer retry amplification

If a producer retries publishing 5 times, the broker redelivers 5 times, and the consumer retries an API 5 times, downstream call volume multiplies rapidly. Define the retry owner at each boundary, total retry budgets, and attempt metadata. Avoid uncoordinated retries across layers.

## 7. Poison messages, quarantine, and dead-letter queues

A poison message repeatedly causes a consumer to fail or cannot be processed safely. Causes include corrupt payloads, incompatible schemas, handler bugs, or missing reference data.

### 7.1. Distinguishing retry queues, quarantine, and DLQs

- **Retry queue/delayed retry:** holds messages for re-attempts after a delay.
- **Quarantine:** isolates suspect messages for inspection without allowing them back into normal processing.
- **Dead-letter queue (DLQ):** stores messages that exceeded retry policies or were rejected by rules.

Specific names and mechanisms vary by broker. What matters is that messages are never silently lost and responsible owners can locate, classify, fix root causes, and decide on redrives.

### 7.2. Metadata to retain in a DLQ

- Original message ID, event type, schema version, and aggregate key.
- Source topic/queue, partition, and offset/sequence if applicable.
- First seen, last attempt, and dead-letter timestamps.
- Attempt count and retry history.
- Normalized error category/code.
- Consumer name, handler version, and correlation/trace ID.
- Payload or secure reference to original payload.
- Redrive status, operator/approver, and reason if reprocessed.

DLQ payloads may hold sensitive data. Apply encryption, access controls, retention, auditing, and masking; do not grant broad DLQ read access to all developers.

### 7.3. Preventing poison messages from blocking partitions

A failing message can be redelivered endlessly and block subsequent messages on the same partition if consumers lack isolation policies. Decide when to retry, when to move to a DLQ, whether ordering must hold, and the impact of skipping a message.

If messages for the same aggregate require ordering, moving one event to a DLQ and processing later ones can corrupt state. You may need to pause the partition/aggregate, buffer subsequent events within limits, or require reconciliation before resuming.

### 7.4. Safe redrive

Before redriving:

1. Identify the root cause and confirm it is resolved.
2. Verify payloads and schemas remain valid.
3. Check whether the event already caused partial side effects.
4. Preserve the original event ID/idempotency key when redriving the same logical event.
5. Select bounded scope, rate, partitions, and batch size.
6. Obtain owner approval for critical data or external side effects.
7. Monitor duplicates, errors, lag, and business invariants during replay.

Do not alter payloads in a DLQ and redrive them without preserving the original, change rationale, and audit trail. If payload conversion is required, build a versioned transformation with test evidence.

## 8. Handling expired or obsolete messages

A message can match the schema yet no longer be timely. For example, a reminder past its send window, an expired reservation, or a status update superseded by a newer state.

Consumers must establish:

- Is the deadline defined by the producer or the business owner?
- Is expiration evaluated using event time, expiry time, or authoritative state?
- When expired, must an expired/cancelled event be emitted?
- Must reservations be undone or resources released?
- Should the message be retained for audit or deleted per retention policy?
- Can late events update history without triggering side effects?

Broker TTL normally governs transport storage duration or eviction timing; it does not replace business rules. A message dropped by broker TTL can vanish without executing compensation. For critical tasks, implement explicit expiry handling and expired-message metrics.

## 9. Observing and alerting on anomalous messages

Monitoring queue depth alone is insufficient. You need visibility into which messages are late, why they are failing, how often they are redelivered, and whether business outcomes are affected.

Useful metrics:

- Published, consumed, acknowledged, and failure rates.
- Redelivery/duplicate rates by consumer and event type.
- Processing latency and end-to-end event age.
- Oldest message age, queue depth, and consumer lag.
- Retry attempts, retry delays, and retry budget usage.
- DLQ/quarantine counts, oldest age, and ingress rates.
- Invalid schema/payload counts by error category and schema version.
- Stale, out-of-order, and sequence-gap counts.
- Expired message counts and business outcomes.
- Idempotency conflict and dedup hit rates.
- Consumer concurrency, saturation, and dependency latency.
- Redrive/replay rates, duplicate side effects, and reconciliation results.

Do not put individual message IDs or user IDs into metric labels if cardinality is unbounded. Use event type, consumer, topic, partition group, tenant tier, or error category; rely on sampled, access-controlled logs/traces to inspect individual messages.

### 9.1. Actionable alerts

Alert on:

- Oldest message age exceeding business deadlines or freshness objectives.
- Consumer lag growing continuously without draining.
- Spikes in DLQ ingress or new critical messages entering the DLQ.
- Duplicate rates exceeding baseline or abnormal idempotency conflicts.
- Schema validation failures spiking after a producer release.
- Sequence gaps or out-of-order events impacting critical aggregates.
- Exhausted retry budgets or sustained 429/503 dependency responses.
- Rising expired messages preventing workflows from completing.
- Audits showing unapproved redrives or anomalous DLQ access.

Alerts must identify the consumer, topic, error class, dashboard, and runbook. Some DLQ entries may represent legitimate rejections; do not page solely because DLQ count is non-zero without a severity policy.

## 10. Order event handling example

Suppose Order Service emits `OrderStatusChanged` with an aggregate version. Fulfillment consumer updates shipping state; Notification consumer emails the customer.

### 10.1. Duplicate delivery

Fulfillment consumer receives event version 17, updates the database and commits, then loses ACK. The broker redelivers the same event ID. The consumer checks its inbox table, sees the event is already processed, and ACKs without creating a second shipment or deducting inventory again.

### 10.2. Out-of-order delivery

The consumer already processed version 18 (`SHIPPED`) and then receives version 17 (`CONFIRMED`). Because the event represents a state transition, version 17 is stale; the consumer must not regress the order to `CONFIRMED`. It logs the stale event and verifies authoritative order state. If the event carries an independent unapplied side effect, check semantics before ignoring.

### 10.3. Late delivery

A `READY_FOR_PICKUP` notification event arrives after the order is already `DELIVERED`. The Notification consumer checks the deadline and current state; it can record the late event without sending an obsolete pickup notification.

### 10.4. Malformed payload

A producer emits `schema_version=5`, but the consumer only supports up to version 4; or `order_id` is missing. The consumer classifies this as a schema error and avoids infinite retries. The message is routed to quarantine/DLQ with metadata and a controlled-access payload reference, and the producer owner is notified to fix the contract.

### 10.5. Redrive after remediation

Once the consumer supports version 5, the owner confirms the messages remain valid. An operator redrives a small batch while preserving event IDs/idempotency keys, verifies deduplication and order state, and then ramps up speed. Events past their deadlines are not redriven for side effects; they follow the expiry policy.

## 11. Testing duplicate, late, and malformed scenarios

Tests must simulate both delivery mechanics and business effects. Handler unit tests alone are insufficient without verifying broker redelivery, transaction/ACK ordering, and consumer concurrency.

| Scenario | How to test | Expected result |
|---|---|---|
| Duplicate delivery | Send the same message ID multiple times, including concurrently. | Business effect occurs per idempotency contract; duplicates are ACKed/recorded. |
| Crash after DB commit before ACK | Deliberately kill the consumer at this boundary. | Broker redelivers; inbox/unique key prevents reprocessing. |
| Crash before DB commit | Kill the consumer before commit. | Message is retried; no partial business update remains. |
| Duplicate idempotency key with different event ID | Send two messages representing the same business operation. | Scope policy detects duplication or triggers reconciliation. |
| Out-of-order | Emit version 18 before version 17. | State does not regress; gap/stale policy executes. |
| Sequence gap | Skip version 19, emit version 20. | Consumer waits, reconciles, or quarantines per policy; buffer stays bounded. |
| Late/expired | Send event past deadline. | No expired side effects occur; expired outcome is recorded. |
| Invalid syntax/schema | Corrupt payload, missing fields, or unsupported version. | Classified rejection; no infinite retry; DLQ/quarantine records metadata. |
| Invalid business value | Negative amount or illegal state transition. | Reject/quarantine; business state stays unchanged. |
| Transient dependency failure | Database/provider timeout, 429, or 503. | Retry with backoff/jitter, budget, and idempotency. |
| Poison message | A message consistently crashes the handler. | After retry policy, message is isolated; partitions/aggregates are not unexpectedly blocked. |
| DLQ redrive | Fix root cause and replay a small batch. | Event identity preserved, no duplicate side effects, full audit trail. |
| Consumer rebalance | Restart/rebalance mid-processing. | Offsets/acks do not lose messages; duplicates handled safely. |
| Load/backlog | Drive producer rate above consumer capacity. | Backpressure, queue bounds, and alerts engage; backlog recovers cleanly. |

### 11.1. Testing deduplication race conditions

Deliver the same event ID simultaneously to multiple consumer instances. Unique constraints or atomic claims must guarantee only one handler performs the business update. If using locks/leases, test lease expiration while the old handler is still running; fencing/version checks or equivalent guards must prevent both from committing.

### 11.2. Testing deduplication key retention

If dedup records are deleted too early, a message replayed days later can repeat side effects. Dedup store TTL must exceed the broker's redelivery/replay window and align with event retention and business rules. Financial transactions may require keeping idempotency records longer than queue retention.

### 11.3. Testing rate-limited replay

Large replays can overload consumers or dependencies. Test rate/concurrency caps, pause/resume controls, and observe lag, errors, retries, and live-traffic SLOs. Replays must support checkpointing and safe continuation.

## 12. Runbook for message failures or growing backlogs

### Step 1: Determine scope

Inspect affected topics/queues, consumer groups, event types, partitions, tenant scope, and start time. Determine whether a single message/aggregate or an entire flow is impacted.

### Step 2: Classify errors

Review error categories, schema versions, attempt counts, and traces. Distinguish transient dependency issues, invalid payloads, business rejections, duplicates, stale events, sequence gaps, and consumer defects.

### Step 3: Protect the processing flow

During retry storms or poison-message blockages, pause/throttle consumers or route to quarantine per policy. Preserve messages and checkpoints; never purge backlogs just to turn queues green.

### Step 4: Inspect business effects

Check inbox/dedup stores, business records, external provider references, and audits. Determine whether messages already committed, created side effects, or are in an unknown state.

### Step 5: Remediate the root cause

Fix dependencies, consumer bugs, schema compatibility, or reference data. For invalid messages, coordinate with producer/data owners to decide how to patch or discard them.

### Step 6: Decide to retry, quarantine, or redrive

Verify deadlines, idempotency, ordering, and aggregate state. Redrive only after the root cause is fixed and required approvals are obtained based on criticality.

### Step 7: Replay in rate-limited batches

Preserve event IDs, checkpoints, and audit logs. Start with a small batch; monitor duplicates, errors, lag, dependency capacity, and business invariants before scaling speed.

### Step 8: Reconcile and close the incident

Reconcile against sources of truth, consumer state, DLQs, external side effects, and workflow completions. Record dropped, expired, replayed, or compensated messages; update runbooks and alerts.

## 13. Evidence required in the ORR package

| Area | Evidence | What reviewers must verify |
|---|---|---|
| Message contract | Envelope, schema version, required fields, and semantics. | Messages carry proper IDs, versions, sequences, and deadlines. |
| Delivery semantics | Broker/producer/consumer config and ACK model. | At-least-once/at-most-once/exactly-once boundaries are understood. |
| Idempotency | Inbox/dedup schema, unique constraints, and key retention. | Duplicates never repeat side effects. |
| Transaction boundary | DB transactions, ACK ordering, outbox/inbox flows. | Crashes between commit and ACK are handled safely. |
| Ordering/late handling | Partition keys, sequences/versions, expiry policies. | Stale, gapped, and late events have clear behavior. |
| Validation | Schema/semantic/authorization validation and payload limits. | Bad messages are safely rejected without exhausting resources. |
| Retry policy | Error classification, backoff, jitter, retry budget, and deadlines. | Retries apply only to eligible errors and remain bounded. |
| DLQ/quarantine | Routing, metadata, access, retention, and ownership. | Poison messages are neither lost nor blocking flows indefinitely. |
| Redrive | Approvals, rate limits, checkpoints, identity preservation, and audits. | Replays avoid duplicate side effects and overload. |
| Observability | Lag, age, duplicates, retries, DLQs, invalid payloads, and alerts. | On-call can detect failures and scope quickly. |
| Test evidence | Duplicate, crash, out-of-order, malformed, late, and recovery tests. | Critical failure modes have been rehearsed. |
| Runbook/ownership | Producer/consumer owners, escalations, and response steps. | Clear accountability and recovery procedures exist. |

Evidence must record environment, broker/cluster, topic/queue, consumer version, schema version, timestamps, test IDs, outcomes, and limitations. Do not store sensitive payloads or secrets in tickets; use masked payloads or access-controlled references.

### 13.1. Consumer policy template

```yaml
consumer_policy:
  name: fulfillment-order-events
  topic: order-events
  delivery_semantics: at_least_once
  idempotency:
    key: [consumer_name, message_id]
    atomic_with_business_update: true
    retention_days: 45
  ordering:
    key: aggregate_id
    sequence_field: aggregate_version
    on_gap: hold_and_reconcile
    max_gap_wait: 5m
  validation:
    supported_schema_versions: [3, 4]
    max_payload_bytes: 1048576
    invalid_payload_action: quarantine
  retry:
    max_attempts: 8
    strategy: exponential_backoff_with_jitter
    max_delay: 15m
  dead_letter:
    queue: order-events-dlq
    owner: fulfillment-oncall
    retention_days: 30
  redrive:
    approval_required: true
    rate_limit_per_second: 20
```

This structure is illustrative, not a set of default values. Retention, retry counts, gap waits, payload limits, and redrive rates must reflect business deadlines, broker behavior, capacity, security policies, and test results.

## 14. Acceptance criteria for anomalous messages

| ID | Acceptance criterion | Evidence |
|---|---|---|
| ASYNC-DUP-01 | Duplicate delivery of the same event ID does not repeat business effects. | Duplicate/concurrency tests and inbox/dedup records. |
| ASYNC-ACK-02 | Crashes around commit/ACK neither lose nor duplicate processing. | Fault injection before/after commit and broker redelivery tests. |
| ASYNC-KEY-03 | Idempotency keys have appropriate scope, retention, and unique constraints. | Schema, policy, and replay-after-TTL tests. |
| ASYNC-ORDER-04 | Ordering per aggregate/partition is defined and sequence-checked. | Partition key, version checks, and out-of-order tests. |
| ASYNC-LATE-05 | Late/expired messages produce no side effects past deadlines. | Expiry tests, state machine, and business audits. |
| ASYNC-GAP-06 | Sequence gaps are handled with bounded buffers and reconciliation. | Gap injection tests and recovery records. |
| ASYNC-SCHEMA-07 | Schema/semantically invalid payloads are classified and safely isolated. | Contract tests, malformed payload tests, and DLQ records. |
| ASYNC-RETRY-08 | Retries enforce classification, backoff, jitter, deadlines, and budgets. | Retry tests, attempt metrics, and dependency load results. |
| ASYNC-DLQ-09 | Poison messages enter quarantine/DLQ with metadata, owner, and retention. | DLQ configs, access reviews, and alert tests. |
| ASYNC-REDRIVE-10 | Redrives require approval, rate limits, checkpoints, and preserved identity. | Redrive rehearsals, audits, and duplicate side-effect checks. |
| ASYNC-OBS-11 | Lag, age, duplicates, retries, expired messages, and DLQs are monitored. | Dashboards, alert rules, and notification drills. |
| ASYNC-OPS-12 | Runbooks support triage, pause, resume, reconcile, and incident closure. | Runbook exercises and ORR owner sign-off. |

Thresholds for retries, deadlines, retention, and rate limits must derive from service requirements. Never adopt illustrative values from this lesson as generic configuration. Criteria pass only when tests cover actual consumer versions, schemas, broker configurations, and dependencies.

## 15. Common mistakes

**Believing the broker delivers messages strictly once.** Timeouts and redelivery create duplicates. Design idempotent consumers and test crashes around ACKs.

**Committing dedup markers separately from business updates.** Crashes between transactions can drop work or leave inconsistent state. Combine them in one transaction or use a clear recovery workflow.

**Generating a new event ID when retrying the same operation.** Consumers fail to recognize logical duplicates. Keep IDs/idempotency keys stable per event/operation.

**Using timestamps to establish absolute order.** Clock skew and retries break order. Use authoritative sequences/versions scoped to the aggregate.

**Dropping all lower-version events.** This can lose unapplied facts or side effects. Distinguish snapshots from delta/fact events and reconcile when needed.

**Infinitely retrying malformed payloads.** Bad messages never fix themselves and can block partitions. Classify failures and quarantine/DLQ poison messages.

**ACKing before the business transaction commits.** Consumer crashes can lose messages. Verify commit/ACK ordering and redelivery behavior.

**Replaying DLQs with fresh event IDs.** Deduplication fails and side effects repeat. Preserve event identity or link replay references.

**Redriving an entire DLQ at once.** Consumers and dependencies can overload. Use batches, rate limits, checkpoints, and monitor SLOs.

**Deleting expired messages without recording outcomes.** Workflows lose traceability and cannot reconcile. Record expired outcomes or execute compensation per policy.

**Logging entire failed payloads.** This risks leaking PII/secrets and inflating costs. Mask payloads, restrict access, and retain essential metadata.

**Monitoring only queue depth.** Small queues can still hold very old or poison messages. Monitor oldest age, lag, retries, and DLQs.

## 16. Pre-ORR practical checklist

- [ ] Message contracts define event IDs, schema versions, aggregate keys/sequences, and timestamp semantics.
- [ ] Delivery semantics and transaction boundaries across producer, broker, and consumer are documented.
- [ ] Consumer idempotency enforces unique keys and is tested under concurrent duplicates.
- [ ] Dedup markers and business updates are atomic or have a clear recovery strategy.
- [ ] External side effects use idempotency keys, outboxes, or reconciliation.
- [ ] Policies cover ordering scope, stale events, sequence gaps, and late events.
- [ ] Deadlines/expiry are enforced by business rules rather than transport TTL alone.
- [ ] Payloads undergo envelope, schema, semantic, authorization, and size-limit validation.
- [ ] Compatibility policies address unknown fields/enums and schema evolution.
- [ ] Retries separate transient vs. non-retryable errors with backoff, jitter, budgets, and deadlines.
- [ ] Poison messages route to quarantine/DLQ with metadata, retention, and ownership.
- [ ] Redrives enforce approvals, rate limits, checkpoints, and preserved event identities.
- [ ] Consumers handle crashes before/after commit and ACK safely.
- [ ] Dashboards/alerts cover queue age, lag, duplicates, retries, expired messages, and DLQs.
- [ ] Tests cover malformed payloads, out-of-order, duplicates, sequence gaps, and dependency failures.
- [ ] Runbooks document pausing, inspecting, reconciling, redriving, and resuming.
- [ ] Evidence lists test IDs, brokers/topics, consumer/schema versions, timestamps, and limitations.
- [ ] Producer/consumer owners and escalation paths are confirmed.

An asynchronous system is operationally ready when consumers withstand redeliveries, late or out-of-order messages, invalid payloads, and transient dependency failures while preserving business outcomes. This requires identified and versioned contracts, idempotency tied to transaction boundaries, bounded retries, owned quarantine/DLQs, and controlled replays. These behaviors must be proven through fault injection and documented as evidence so on-call engineers can handle anomalous messages without losing data or triggering secondary incidents.
