# Defining Ordering, Deadline, and Idempotency Requirements

Asynchronous tasks allow services to decouple request intake time from work completion time. An API can acknowledge receipt of a request, after which workers process messages, update data, or call dependent systems. This architecture improves load absorption and fault isolation, yet introduces critical operational questions: must tasks execute in order, how long does a task remain useful, what happens when messages arrive late or repeatedly, and how do we ensure reprocessing does not cause duplicate side effects?

During an Operational Readiness Review (ORR), teams must define these requirements based on business needs and prove they are enforced in the system. Not every message requires global ordering, nor does every task share the same deadline. A profile update event may require per-customer ordering, whereas notification emails can be processed independently. A seat reservation command may expire after a few minutes, while a financial reconciliation request must be retained and processed even if delayed. Because a worker can receive the same message multiple times, safe repeatability must be designed in from the start.

For `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS`, the goal is to prove that asynchronous flows exhibit deterministic behavior under load spikes, consumer restarts, broker redeliveries, dependency timeouts, and out-of-order messages. Service owners, development teams, and operations must agree on ordering guarantees to protect, deadlines/SLAs, expiration policies, idempotency boundaries, error-handling behavior, and observability evidence. These requirements must be reflected in contracts, broker configurations, consumer logic, dashboards, alerts, and runbooks.

## 1. Defining the semantics of an asynchronous task

### 1.1. Messages, commands, and events

A message can represent a command or an event:

- **Command** requests an action to be performed, such as `ReserveInventory` or `SendInvoice`.
- **Event** announces something that has already happened, such as `OrderPlaced` or `PaymentCaptured`.
- **Scheduled task** requests work to run at or after a specific time, such as renewal reminders or closing expired sessions.
- **Work item** represents a unit of processing in a queue, such as thumbnail generation, file import, or report calculation.

Distinguishing message types helps define behavior when messages arrive late, duplicated, or are no longer valid. A command may need to be rejected if business state has already changed; an event usually still needs to be recorded even if received late; a scheduled task may be skipped if its deadline has passed and the action is no longer meaningful.

### 1.2. Identifying the business unit and state

Before selecting a broker or configuring retries, define what the task represents and which business state it modifies. For instance, `CapturePayment` affects a payment attempt; `OrderShipped` updates shipping status; `GenerateReport` creates an artifact for a reporting period.

Each task should have a stable identifier, task type, related aggregate/entity, occurrence timestamp, optional deadline, schema version, and correlation information. Do not generate a new random message ID on each producer retry if you need to recognize the same business intent.

### 1.3. Separating occurrence time from processing time

Two timestamps generally need to be distinguished:

- **Event time:** when the event or business intent occurred.
- **Processing time:** when the consumer actually starts or finishes processing.

The gap between these timestamps reflects queue delay and processing capacity. Recording only processing time makes it difficult for operations to notice that messages have sat in a queue too long. For late arrivals or replays, event time also reflects business ordering better than the moment a consumer receives the message.

Consider storing `published_at`, `received_at`, or `processed_at` when stage-level measurement is needed. Clocks across systems can drift; if strict ordering is required, prefer authoritative sequences/versions over timestamp comparisons alone.

## 2. Defining processing order requirements

### 2.1. Global, per-key, or unordered

No single ordering level fits all tasks. Ordering can be categorized as:

| Requirement level | Meaning | Example |
|---|---|---|
| No ordering required | Independent messages, safe for parallel execution | Generating thumbnails for unrelated images |
| Per-entity/key ordering | Messages for the same entity must be ordered; different entities run in parallel | Updating status of individual orders or accounts |
| Per-partition ordering | Messages within the same partition are ordered; partitions are independent | Event streams partitioned by customer ID |
| Global ordering | All messages must follow a single sequence | Certain ledger processes or specialized sequential orchestration |

Global ordering typically limits throughput and scalability. Choose it only when business rules strictly demand it. Most systems only need to protect ordering within the same aggregate or business key.

### 2.2. Choosing the ordering key

The ordering key should represent the scope within which operations are dependent. Examples:

- `order_id` for an order's lifecycle.
- `account_id` for balance changes on an account.
- `customer_id` for customer profile updates.
- `shipment_id` for shipping events on the same consignment.

Too broad a key reduces parallelism: using `tenant_id` for all tenant work can turn a large tenant into a bottleneck. Too narrow a key can allow two conflicting operations to execute concurrently. Choose the key based on business invariants, not just the easiest field to extract.

### 2.3. Ordering in queues and partitions

Some brokers guarantee ordering within a queue or partition, but that guarantee typically applies only within broker-defined boundaries and conditions. When multiple producers send concurrently, multiple partitions are processed in parallel, or a consumer runs multiple workers, completion order can differ from delivery order.

Distinguish between:

- The order in which producers create messages.
- The order in which the broker accepts and stores messages.
- The order in which consumers receive messages.
- The order in which consumers begin processing.
- The order in which side effects are committed.
- The order in which events are observed downstream.

A broker may preserve delivery order while the application still completes a later message first due to parallel processing. If business rules require ordered commits, serialize processing per key or use versions/sequences to detect and block out-of-order updates.

### 2.4. Sequence numbers and versions

For a given entity, a producer can emit monotonically increasing sequence numbers or aggregate versions. Consumers persist the latest applied version and accept only valid transitions.

Example:

```text
Order O-42
  version 7: OrderPlaced
  version 8: PaymentAuthorized
  version 9: OrderPacked
```

If a consumer receives version 9 before version 8, it can hold version 9 in a pending buffer, fetch the latest state from the source of truth, or apply a snapshot if allowed by the contract. Do not blindly apply a late-arriving event and overwrite newer state.

Sequences must have an explicit scope: per aggregate, per partition, or system-wide. Handle resets, migrations, missing events, and concurrent version assignment by multiple producers. For critical systems, sequence/version numbers should be issued by the authoritative data source atomically with the business change.

### 2.5. Handling out-of-order events

When events arrive out of order, consumers need an explicit policy:

- **Buffer and wait:** hold early events until missing sequences arrive, bounded by time and capacity.
- **Reject/defer:** temporarily reject so the broker retries later, if the broker and retry policy support it.
- **Fetch current state:** read the latest state from the source of truth and recompute, if events merely act as change notifications.
- **Version guard:** ignore events older than the already-applied version, if newer state supersedes them.
- **Compensate:** perform a compensating action if a late event has already caused an irreversible side effect.

The policy must match message semantics. You cannot drop an older event if it represents an independent financial transaction that must be recorded. Conversely, a cache-refresh event can be ignored if a newer snapshot has already been applied.

### 2.6. Ordering and concurrency

If the same key can be handled by multiple workers, enforce a mechanism ensuring only one write takes effect at a time or conflicts are detected. Options include partition affinity, per-key locks, optimistic version checks, or compare-and-set state machines.

In-process memory locks are insufficient across multiple instances. Distributed locks require leases, timeouts, and fencing so a stalled worker cannot keep writing after ownership has transferred. For many systems, optimistic concurrency via version numbers is easier to verify than long-lived locks.

## 3. Defining deadlines and acceptable latency

### 3.1. Deadlines, SLAs, and TTLs are distinct concepts

- **Deadline:** the latest point in time by which a task must complete to retain business value.
- **Processing SLA/SLO:** a measurable target for completion rate or duration over a period.
- **TTL (time to live):** how long a message or data item is allowed to exist before expiring under storage policy.
- **Retention:** how long the broker or system retains messages, which may differ from business deadlines.
- **Visibility/lease timeout:** how long a message is held by a consumer for processing before it can be redelivered.

Do not mechanically equate TTL with business deadlines. A message hitting retention may be deleted before processing; an expired deadline may dictate skipping an action; yet some events must still be stored for auditing or reconciliation even when the original action is no longer needed.

### 3.2. Classifying by time sensitivity

| Task category | Example | Timing requirement |
|---|---|---|
| Real-time/near-real-time | Payment confirmation, post-signup provisioning | Low latency, fast alerting when queue lag rises |
| Time-sensitive | Seat holds, verification codes, confirmation reminders | Must complete before deadline or expire |
| Bounded-latency | Sending emails, search index sync | Defined completion window |
| Batch/windowed | Report aggregation, end-of-day reconciliation | Complete before cutoff or next window |
| Best-effort | Secondary thumbnails, non-essential statistics updates | Can be delayed or dropped per policy |
| Durable/audit-critical | Transaction recording or audit events | Must never be silently dropped; retain and process/reconcile even if late |

Classification guides queue isolation, priority, retries, retention, and alerting. Sharing one queue across all work types allows best-effort tasks to starve time-sensitive tasks.

### 3.3. Calculating remaining deadline

Deadlines should be tied to an absolute timestamp or calculated from business occurrence time. When a consumer receives a message, calculate remaining time:

```text
remaining_time = deadline_at - current_time
```

If `remaining_time` is smaller than expected processing duration or already negative, the consumer must apply the expiration policy. Do not start an expensive operation if it is certain to miss the deadline and the result will no longer be useful.

For multi-step tasks, divide the deadline into budgets for queue wait, processing, dependency calls, and retries. Set per-step timeouts so total time does not exceed the business deadline.

### 3.4. Event time and late arrival

Messages may arrive late due to producer retries, broker backlogs, network partitions, or replays. Consumers need event time and deadline to distinguish "late but still required" from "no longer valuable."

For example, a late `PaymentCaptured` event still needs recording and reconciliation, whereas a `ReserveSeat` command may no longer be valid after an event starts. The same queue delay leads to different handling policies depending on message type.

### 3.5. TTL, expiry, and dead-lettering

TTL can be configured at the broker, queue, message, or application layer. Expiration behavior depends on the technology: messages may be deleted, routed to a dead-letter queue, or marked expired only when read by a consumer. Verify exact semantics on the platform in use.

If expired messages are silently deleted, operations may never know tasks were dropped. For critical work, add metrics/alerts for expired messages and an exception-handling workflow. For audit-critical events, retention must be sufficiently long and must not depend solely on the processing queue's TTL.

## 4. Designing idempotency for safe repeatability

### 4.1. Why can a message be delivered multiple times?

Queue systems usually favor redelivery when unsure whether a consumer succeeded. Messages can be delivered repeatedly when:

- A consumer finishes processing but crashes before acking.
- An ack is sent but the response is lost.
- A visibility timeout or lease expires mid-processing.
- A consumer disconnects or undergoes a rebalance.
- A producer retries after a successful publish whose confirmation was lost.
- An operator replays messages for recovery or investigation.
- A broker redelivers after failover or node recovery.

Therefore, most real-world systems provide at-least-once semantics. Consumers must assume the same business intent can arrive multiple times and protect side effects accordingly.

### 4.2. Idempotency keys

An idempotency key is a stable identifier for a business operation. It lets consumers recognize whether a request has already been processed or is currently in progress.

Example:

```text
idempotency_key = "capture-payment:payment-attempt-83421"
```

Do not use a message delivery attempt ID as an idempotency key if every redelivery generates a new attempt ID. The key should be derived from the business operation or durably persisted by the producer and reused across publish retries.

### 4.3. Recording processing markers atomically

An inbox/processed-message table can store processed message IDs or idempotency keys alongside processing outcomes:

```sql
CREATE TABLE processed_message (
    consumer_name TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    result_reference TEXT,
    PRIMARY KEY (consumer_name, idempotency_key)
);
```

If the side effect and processed record live in the same database, perform both within a single transaction:

```sql
BEGIN;

INSERT INTO processed_message (consumer_name, idempotency_key)
VALUES (:consumer_name, :idempotency_key)
ON CONFLICT DO NOTHING;

-- Proceed with business update only if INSERT actually created a new row.
-- Update business state within the same transaction.

COMMIT;
```

This SQL is a conceptual pattern; the application must check row count or `RETURNING` results to know whether the message was already processed. If the processed marker and side effect are not in the same transaction, a failure window exists where one succeeds and the other fails.

### 4.4. Idempotency is more than ignoring duplicates

If the first attempt fails midway, finding an idempotency key in the table does not necessarily mean the business operation finished. You may need states such as `STARTED`, `COMPLETED`, `FAILED_RETRYABLE`, or a lease. Design a state machine to distinguish received, in-progress, committed, and retryable states.

If the same key arrives with a different payload, do not silently treat it as a valid duplicate. Compare a payload hash or business parameters and route conflicts to error handling. One idempotency key must represent a single intent with consistent content.

### 4.5. Side effects outside transactions

Calling a payment provider, sending email/SMS, or invoking partner APIs cannot be rolled back by a local database transaction. Use provider-supported idempotency keys, store operation references, and query status after timeouts before resending.

If a provider does not support idempotency, establish a reconciliation workflow and strict retry limits. Never assume a timeout means the call did not happen—the request may have executed while the response was lost.

### 4.6. Retention of idempotency records

Idempotency records must be retained at least as long as messages can be redelivered, replayed, or resent by clients. If records are purged too early, an old message can be reprocessed as new. For financial transactions or audit-critical tasks, retention may need to far exceed the queue's retention period.

Define retention based on business rules, replay windows, and audit requirements. Keys/result references can be archived after the hot processing window, while preserving duplicate-prevention capability for the full required period.

## 5. Producers, publish retries, and transactional outbox

### 5.1. The dual-write problem

A producer might update a database and then publish a message. If the database commit succeeds but publishing fails, downstream misses the change. If publishing succeeds but the database rolls back, consumers receive an event inconsistent with source state.

This is the dual-write problem. Simple publish retries do not solve every case because the producer may not know whether the previous publish was accepted by the broker.

### 5.2. Transactional outbox

The transactional outbox pattern writes the business change and an outbox record within the same database transaction. A separate publisher reads the outbox and sends messages to the broker. Once published successfully, the outbox record is marked published.

```text
BEGIN DATABASE TRANSACTION
  update order state
  insert outbox event with stable event_id
COMMIT

Outbox publisher:
  read pending outbox rows
  publish event_id + payload
  mark published after broker confirmation
```

The publisher may emit duplicates if the broker accepts a message but confirmation is lost. Therefore, consumers still need idempotency. Outbox guarantees that the intent to emit an event is persisted with the source change, but does not by itself create end-to-end exactly-once processing.

### 5.3. Producer retries and stable event identity

When a producer retries publishing, preserve the same event ID and business operation ID. Do not generate a new event for each attempt of the same change. Record attempt count, last publish timestamp, and confirmation status.

If a producer emits events from a batch, track which batches are published, which events remain pending, and how to resume. Use an outbox or checkpointed manifest so messages are not dropped on process restarts.

## 6. Retries, backoff, and processing limits

### 6.1. Error classification

Not every error should be retried:

| Error type | Example | Action |
|---|---|---|
| Transient | Timeout, connection reset, temporary service unavailable | Bounded retry with backoff and jitter |
| Throttling | HTTP 429, broker quota, rate limit | Respect `Retry-After`, slow down, or pace load |
| Dependency outage | Database or external API unreachable | Circuit breaker, pause, or policy-driven retry |
| Validation/permanent | Missing payload fields, invalid schema, invalid state | Do not retry repeatedly; quarantine or dead-letter |
| Conflict/out-of-order | Stale version, state already advanced | Fetch current state, defer, or apply conflict policy |
| Permission/configuration | Expired credentials, wrong topic/role | Stop and escalate to owner; do not retry blindly |
| Unknown outcome | Timeout after side effect may have committed | Query idempotency/operation status before retrying |

### 6.2. Exponential backoff and jitter

Immediate retries can cause many consumers to slam a recovering dependency simultaneously. Exponential backoff increases wait intervals with attempt count; jitter adds randomness to spread out retries.

Illustrative formula:

```text
delay = random(0, min(max_delay, base_delay * 2^attempt))
```

Configure `max_attempts`, `max_delay`, and total retry duration caps. With deadlines, the next retry should run only if sufficient time remains and the task is still valuable. Some providers require honoring `Retry-After`; policy must respect dependency contracts.

### 6.3. Retry budgets and retry amplification

A retry budget caps the extra load generated by retries. If every layer in a call chain retries multiple times, a single request can trigger dozens or hundreds of downstream calls. Designate one primary retry owner per boundary or coordinate budgets across layers.

Track retry rate, attempts per message, oldest message age, and post-retry success rate. Sustained high retries usually indicate an unresolved root error, not normal operation.

### 6.4. Visibility timeouts and leases

In queues with visibility timeouts, a message being processed is temporarily hidden from other consumers. If processing exceeds the timeout, the message can be redelivered while the first worker is still running, creating concurrent duplicates.

Set timeouts based on processing duration distributions and renew leases when needed. Renewals must be bounded and must not hold messages indefinitely. Consumers still need idempotency because workers can crash or lose leases.

### 6.5. Retries can break ordering

If message A fails and moves to a retry queue, message B with the same key can be processed ahead of it. When ordering is mandatory, preserve order via partition pausing, per-key sequencing, or state/version guards. Do not route retries to an independent queue without evaluating ordering impact.

## 7. Deadlines, expiry, and overdue policies

### 7.1. Defining expiration behavior by task type

Once a deadline passes, options include:

- Skip the expired command and record the expiration reason.
- Perform a compensating action or notify the requester of failure.
- Process late because data completeness outweighs timeliness.
- Route to a low-priority queue for reconciliation.
- Escalate to manual review if business impact requires a decision.

Do not delete critical messages simply because they are overdue. The original action may no longer be needed, yet the event may still be required for auditing or reconciliation.

### 7.2. Deadline propagation

When a task calls multiple dependencies, propagate the deadline or remaining budget across steps. If 2 seconds remain, do not invoke a dependency with a 10-second timeout and keep retrying. Each step must check remaining budget and terminate per policy.

Do not blindly trust an absolute deadline derived from an untrusted client clock without validation. Pass UTC timestamps generated by an authoritative service, with range and clock-skew validation.

### 7.3. Queue delay and oldest-message age

Queue depth shows how many messages are waiting, not directly how long the oldest message has waited. A shallow queue with one critical message stuck for a long time can still breach deadlines. Track oldest message age, event-to-process latency, and on-time completion rate.

For batch/scheduled queues, calculate age from a reliable timestamp and distinguish messages that are retrying, delayed, or intentionally scheduled for the future. Do not treat future-scheduled messages as overdue backlog.

## 8. Dead-letter queues and exception handling

### 8.1. When to send a message to a DLQ?

A dead-letter queue (DLQ) holds messages that cannot be processed under normal policy—such as invalid payloads, exceeded retry limits, or business errors requiring human intervention. A DLQ is not a place to abandon processing responsibility.

Every DLQ message needs a reason code, error category, attempt count, first/last failure timestamps, source queue, schema version, and correlation ID. Protect payloads according to data classification; avoid storing unnecessary secrets or personal data.

### 8.2. Distinguishing retry queues and DLQs

Retry queues hold transient failures scheduled for re-attempts. DLQs hold messages that have exhausted retries or require investigation. Sending every error straight to a DLQ creates unnecessary manual toil; retrying infinitely consumes resources and causes loops.

### 8.3. Controlled redrive

Before redriving messages from a DLQ:

1. Confirm the root cause has been fixed.
2. Verify payloads and schemas are still valid.
3. Check whether the message has already produced partial side effects.
4. Identify the idempotency key and ordering key.
5. Select scope, rate, and redrive window.
6. Monitor retries, queue age, downstream load, and business outcomes.
7. Reconcile after redrive and record the approver.

Do not redrive an entire DLQ at once if it can trigger load spikes or break ordering. You may need to patch payloads, replay via a new consumer version, or invoke compensation workflows.

### 8.4. DLQ ownership and retention

Every DLQ must have an owner, alerts, dashboards, retention, triage workflow, and handling SLA. Alert on new message arrivals, oldest message age, and ingress rate. A DLQ must never become an unowned, indefinite dumping ground.

## 9. Balancing ordering, deadlines, and idempotency

These three requirements can conflict. For instance, message A must run before B, yet A hits a transient error; waiting for A may make B miss its deadline. Skipping A to run B may corrupt entity state. Retrying A repeatedly risks duplicate side effects.

Design must define priorities:

| Scenario | Decision required |
|---|---|
| Older message fails, newer message for same key waits | Hold ordering, defer newer message, or allow skip per state machine |
| Message arrives past deadline | Drop, process late, compensate, or manual review |
| Duplicate arrives while first attempt is still running | Use lease/lock/version and idempotency state to prevent concurrent execution |
| Event version lower than current state | Ignore, audit, or trigger reconciliation |
| Retries about to exceed deadline | Stop retrying and apply expiration policy |
| DLQ redrive contains multiple messages for same key | Replay in sequence or verify version before applying |

Broker settings alone cannot resolve every scenario. Consumers require explicit state machines and business invariants to decide valid actions.

## 10. Example: processing order and payment events

Suppose an Order service emits three events for an order: `OrderPlaced` (v1), `PaymentAuthorized` (v2), and `OrderPacked` (v3). Events are partitioned by `order_id` to preserve delivery order per order. Consumers update order state and forward fulfillment events.

**Ordering requirement:** events for the same order must be applied in ascending version order. Different orders can run in parallel. Consumers persist `last_applied_version` per order and neither apply lower versions nor skip missing versions without policy.

**Deadline requirement:** `OrderPlaced` requires near-real-time processing to initiate payment; `PaymentAuthorized` must update before the inventory hold expires; `OrderPacked` runs within warehouse operating windows. Deadlines are stored as business timestamps rather than inferred from consumer receive time.

**Idempotency requirement:** every event carries a stable `event_id`; payment calls use `payment_attempt_id` as the provider idempotency key. Consumers commit inbox/processed state alongside database updates in the same transaction. On provider timeout, the consumer queries payment attempt status before retrying.

**Out-of-order scenario:** the consumer receives v3 before v2 due to a retry queue. It must not mark the order packed if payment authorization is unconfirmed. Depending on the contract, it defers v3, fetches authoritative state, or routes to conflict handling. Once v2 arrives, it processes sequentially and resumes v3.

**Duplicate scenario:** the consumer commits to the database but crashes before acking. The broker redelivers v2. The inbox key confirms v2 was committed; the consumer suppresses the duplicate and acks without calling the provider again.

**Expired scenario:** an inventory-hold command exceeding its deadline can be marked expired and release the reservation. A `PaymentCaptured` event must still be persisted for reconciliation and may trigger compensation if funds were captured after the hold expired.

**Evidence:** the team rehearses duplicate delivery, v3 arriving before v2, provider timeouts after side effects, consumer restarts, and queue backlogs. They measure event-to-process latency, oldest message age, retry counts, duplicate suppression, and transactions requiring reconciliation.

## 11. Observability and alerting for ordering, deadlines, and idempotency

### 11.1. Ordering metrics

Track:

- Out-of-order events detected by consumer and event type.
- Aggregated version gaps or sequence gaps per partition/entity.
- Messages waiting on predecessors and age of the oldest waiting message.
- Conflicts caused by stale versions or invalid states.
- Processing duration per key/partition and partition skew.

Do not put raw entity IDs into metric labels if cardinality is unbounded. Use logs/traces with protected identifiers to investigate specific cases.

### 11.2. Deadline metrics

Track event-to-process latency, on-time completion rate, expired message count, deadline misses by task type, and age of the oldest eligible message. Distinguish messages not yet due from overdue messages.

Base alerts on breach rates and business severity rather than queue depth alone. For payment or reservation tasks, a handful of missed deadlines can be more severe than thousands of waiting best-effort messages.

### 11.3. Idempotency and retry metrics

Track duplicate deliveries, duplicates suppressed, idempotency conflicts, retry attempts, retry exhaustions, unknown outcomes, DLQ ingress, and redrive success. A sudden spike in duplicates may point to ack timeouts, slow workers, or broker/network issues.

Do not assume high duplicate suppression is wholly healthy—it may hide a producer over-publishing duplicates. Monitor both emission sources and consumer outcomes.

### 11.4. Traces and correlation

Traces can connect producer publish, broker receive, consumer process, and dependency calls. Record message IDs or correlation IDs in traces/logs per policy, avoiding unique IDs as metric labels. For retried messages, preserve trace links or causal links between prior and subsequent attempts.

### 11.5. Operational dashboards

Dashboards should cover queue depth, oldest eligible age, throughput, processing latency, deadline success rate, retry rate, DLQ metrics, duplicate suppression, partition lag, and dependency errors. Break down by service, queue, message type, and priority using bounded label sets.

## 12. Pre-production testing of requirements

### 12.1. Ordering tests

- Send multiple messages with the same key and verify commit order.
- Send messages across many keys to confirm parallelism causes no conflicts.
- Inject delays/retries on an earlier message and observe subsequent messages.
- Send duplicates and out-of-order events with sequence gaps.
- Restart consumers or trigger partition rebalances mid-processing.
- Verify state/version guards and conflict policies.

### 12.2. Deadline and expiry tests

- Send messages with ample budget and confirm normal completion.
- Send messages close to deadline against a slow dependency.
- Send messages already expired before consumer receipt.
- Verify actual broker TTL/expiry and DLQ behavior.
- Confirm retries stop when deadline budget is exhausted.
- Measure on-time completion rate under normal and peak load.

### 12.3. Idempotency tests

- Deliver the same message multiple times consecutively.
- Crash the consumer after commit but before ack.
- Drop the response after a dependency may have applied a side effect.
- Send the same idempotency key with a different payload to test conflict detection.
- Replay messages from DLQs or broker history.
- Verify idempotency records persist throughout the replay window.

### 12.4. Load and recovery tests

Increase producer rates, reduce consumer capacity, slow down dependencies, and gradually recover. Check whether backlogs drain, whether retries cause amplification, whether deadline misses spike, and whether per-key ordering holds. Measure capacity when a worker or node is lost and verify partitions do not stall permanently.

Every test needs a baseline, hypothesis, pass criteria, stop conditions, and an observer. Do not use real production messages or credentials to inject faults outside approved scope.

## 13. Runbook for queue or consumer incidents

The runbook should guide on-call engineers to:

1. Identify affected queues/topics, message types, partitions, and service owners.
2. Check oldest message age, backlog, throughput, retries, and dependency health.
3. Determine whether slowdowns stem from capacity, hot ordering keys, poison records, or dependencies.
4. Decide whether to scale consumers, throttle producers, pause partitions, or enable backpressure.
5. Check deadlines and expiration policies before replaying or redriving.
6. Verify idempotency state before retrying messages with side effects.
7. Inspect the DLQ and classify errors; never redrive everything without assessing load.
8. Reconcile business state after recovery.
9. Document timeline, decisions, message counts, and owners for remaining exceptions.

If per-key ordering is mandatory, the runbook must explain how to isolate a stuck key without halting all other keys. When deadlines have passed, responders must know which tasks can be dropped, which must be processed late, and which require business approval for compensation.

## 14. Evidence for Operational Readiness Review

| Item | Required evidence | Verification method |
|---|---|---|
| Message contract | Type, schema, event ID, key, timestamps, deadline, and version | Review producer/consumer contracts and compatibility |
| Ordering | Ordering scope, partition key, sequence/version, and conflict policy | Test same-key, cross-key, and out-of-order messages |
| Deadline | Deadline source, TTL, retention, timeout budget, and expiry behavior | Test late/expired messages and measure deadline success rate |
| Idempotency | Stable key, inbox/processed record, unique constraint, and retention | Redeliver after commit-before-ack and verify single side effect |
| Producer reliability | Outbox, publish retries, stable event ID, and publish status | Simulate database commit/publish failures |
| Consumer reliability | Ack timing, lease/visibility timeout, concurrency, and state machine | Restart, timeout, and concurrent duplicate tests |
| Retry/DLQ | Error classification, backoff, retry budget, DLQ owner, and redrive policy | Simulate transient/permanent failures and controlled replay |
| Observability | Queue age, lag, retries, duplicates, expiry, DLQs, and alerts | Queue backlog drill and verify on-call alerting |
| Capacity | Throughput, partition distribution, worker capacity, and recovery time | Load test, worker loss, and backlog drain exercise |
| Business verification | State invariants, reconciliation, and compensation paths | Reconcile business state after duplicate/late events |

### 14.1. Readiness criteria

An asynchronous flow can be considered ready when:

- Every message type has a defined ordering scope backed by business rationale.
- Partition/key strategies support required parallelism without uncontrolled hotspots.
- Deadlines, timeouts, TTLs, retention, and expiration behavior are clearly distinguished.
- Expired or late-processed messages have defined business behavior.
- Producer retries preserve stable event identities; consumers enforce idempotency on side effects.
- Ack, commit, and checkpoint ordering is safe; unknown outcomes are handled.
- Retries include error classification, backoff, jitter, budgets, and caps.
- DLQs have owners, alerts, retention, and redrive procedures.
- Dashboards expose queue age, deadline success, ordering conflicts, and duplicates.
- Duplicate, out-of-order, late-delivery, timeout, and restart scenarios have been tested.
- Runbooks and owners can resolve backlogs without breaking business invariants.

If how a message can be duplicated or expired is undefined, the consumer's readiness cannot be fully assessed.

## 15. Design and operations checklist

### Contract and ordering

- [ ] Messages distinguish commands, events, scheduled tasks, and work items.
- [ ] Stable event/operation IDs and schema versions exist.
- [ ] Event time and processing time are recorded separately when needed.
- [ ] Ordering scope is defined: none, per-key, per-partition, or global.
- [ ] Partition keys reflect business invariants.
- [ ] Sequence/version and out-of-order event policies are defined.
- [ ] Concurrency prevents conflicting side effects on the same key.

### Deadline and expiry

- [ ] Business deadlines or processing SLAs exist for each critical task type.
- [ ] Deadlines, TTLs, retention, and visibility/lease timeouts are distinguished.
- [ ] Step timeouts fit within the overall deadline budget.
- [ ] Late or expired messages have explicit handling behavior.
- [ ] Metrics exist for oldest eligible age and on-time completion rate.

### Idempotency and retry

- [ ] Stable idempotency keys represent the same business intent.
- [ ] Processed/inbox state commits atomically with internal side effects where possible.
- [ ] External side effects have idempotency or lookup/reconciliation workflows.
- [ ] Idempotency record retention covers the replay window.
- [ ] Retries classify errors and enforce backoff/jitter and caps.
- [ ] Unknown outcomes are queried before resending.
- [ ] DLQs have owners, redrive policies, and auditing.

### Operations and verification

- [ ] Dashboards track queue depth, age, lag, retries, expiry, and DLQs.
- [ ] Alerts target deadlines and oldest message age.
- [ ] Duplicate, out-of-order, late-event, and worker-restart scenarios are tested.
- [ ] Peak load, dependency slowdowns, and backlog recovery are tested.
- [ ] Runbooks cover pause/resume, replay, redrive, and reconciliation.
- [ ] Business owners are assigned for skip, late-processing, or compensation decisions.
- [ ] ORR evidence maps to exact message schemas, broker configs, and consumer versions.

## 16. Common mistakes

**Assuming queues always preserve order.** Delivery order does not guarantee commit order when consumers run in parallel. Define ordering scope and serialize by key or use version guards.

**Using a single queue/partition for all tasks.** Slow or best-effort tasks can block critical work. Classify priorities and isolate accordingly.

**Using timestamps as the sole ordering mechanism.** Clock skew and late events break timestamp-based ordering. Use authoritative sequences/versions where needed.

**Treating TTL as a business deadline.** Brokers may drop messages while business still requires auditing or reconciliation. Define application-level expiry behavior and separate retention.

**Treating message IDs as idempotency keys.** Producers can generate new messages for the same intent. Use stable business operation IDs preserved across publish retries.

**Acking before committing side effects.** A consumer crash after ack can lose work. Ack only after results commit under the chosen semantics.

**Marking processed before side effects complete.** Failures between steps can cause retries to skip incomplete business work. Use transactions or explicit state machines.

**Infinite retries or immediate retries.** These trigger retry storms and amplify failures. Classify errors and apply backoff, jitter, budgets, and DLQs.

**Ignoring concurrent duplicates.** Visibility timeouts can expire while an older worker is still running. Use leases, fencing, version guards, and idempotency.

**Redriving an entire DLQ at once.** This risks load spikes, duplicates, and broken ordering. Select scope, pace, key ordering, and reconcile afterward.

**Monitoring only queue depth.** Aged messages can breach deadlines even in small queues. Monitor oldest eligible age and event-to-process latency.

## 17. Maintaining asynchronous requirements over the service lifecycle

Ordering, deadlines, and idempotency requirements can shift as new consumers, partitions, message types, dependencies, or business rules are introduced. Every contract change must be reviewed for ordering keys, versions, deadlines, expiry, side effects, and replayability. Changes to concurrency or visibility timeouts can also expose race conditions hidden at low traffic.

Periodically review oldest message age, deadline success rates, duplicate suppression, retry exhaustions, DLQ age, and partition skew. After incidents, identify which messages arrived late, duplicated, dropped, or processed out of order; update policies and re-rehearse. Do not purge DLQs or processed records simply to save storage without checking replay windows and audit requirements.

Service owners are accountable for business semantics, deadlines, and overdue behavior; producer owners manage event identity, outbox, and publish retries; consumer owners manage ordering, idempotency, acks, and side effects; platform owners manage brokers, partitions, retention, and quotas; operations teams maintain dashboards, alerts, and runbooks. These responsibilities must have clear points of contact in handover documentation.

A production-ready asynchronous system must answer three questions for every task type: which order must be preserved, until when is the task valuable, and what happens if the same intent is delivered multiple times. Once these requirements are defined, tested, and observed with evidence, teams can recover workers, clear backlogs, and replay messages while protecting business state and service commitments.
