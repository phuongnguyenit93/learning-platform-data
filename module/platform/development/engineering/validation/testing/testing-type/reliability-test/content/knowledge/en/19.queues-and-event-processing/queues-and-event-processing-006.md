# Retry Queues, Dead-Letter Queues, and Unprocessable Messages

In event-processing systems, a message may fail because a dependency is temporarily unavailable, a consumer restarts, input data is invalid, or a handler hits a business error. If the broker and consumer only have two choices—acknowledge or immediately requeue—a failing message can loop continuously, tie up workers, amplify dependency load, and block other messages.

Retry queues and dead-letter queues (DLQs) decouple retries from the main processing flow. A retry queue holds messages for reprocessing after a delay; a dead-letter queue holds messages that exceeded retry policies or cannot be processed automatically for investigation and next-step decisions. Both mechanisms are useful only when paired with error classification, attempt limits, idempotency, ordering protection when needed, and controlled replay procedures.

This lesson belongs to the **Queues and Event Processing** chapter of the **Reliability Testing** module, focusing on **Retry queues, dead-letter queues, and unprocessable messages**. It covers message lifecycles, delayed retries, poison messages, DLQs, redrive/replay, ordering, deduplication, observability, and operations. Test scenarios verify that messages are neither lost nor duplicated outside contract, backlogs recover within bounds, and SLIs/SLOs alongside RTO/RPO are proven with evidence.

## 1. Message Lifecycle and Processing Decisions

A message typically transitions through these states:
1. Producer creates a logical event and publishes it.
2. Broker receives the message and stores it per the durability contract.
3. Consumer receives the message or acquires a delivery lease/lock.
4. Handler checks schema, permissions, and business preconditions.
5. Handler executes side effects or moves the message to the next processing state.
6. Consumer acknowledges once completion criteria are satisfied.
7. On processing failure, the message is retried, deferred, rejected, or routed to DLQ per policy.

Clearly define when a message is considered complete. If a consumer acknowledges before side effects are durable, a process crash can lose work. If side effects commit while ack is not sent, the broker may redeliver and the handler needs idempotency to avoid executing twice.

### 1.1. Delivery Does Not Equal Logical Processing

One logical message may be delivered multiple times. Each broker delivery is a delivery attempt; the handler may generate additional downstream attempts when calling dependencies.

Distinguish:
- **Message ID:** stable message identifier.
- **Event ID:** business event identifier.
- **Logical operation ID:** identifier of the operation to complete.
- **Delivery count:** number of times the broker delivered the message, per broker semantics.
- **Handler attempt:** number of times the application actually executed the handler.
- **Dependency attempt:** number of times the handler called a dependency.
- **Redrive count:** number of times the message was moved from DLQ back into processing.

Never sum these different attempt types into a single number. A message delivered 3 times, processed by the handler twice, and calling a dependency 4 times per run can produce 8 downstream calls while remaining a single logical operation.

### 1.2. Acknowledge, Reject, and Retry

Operation names vary across brokers, yet their semantics must be understood:
- **Ack/commit offset:** confirms the message was processed per contract.
- **Nack/reject with requeue:** rejects delivery and asks the broker to redeliver; may trigger immediate redelivery.
- **Nack without requeue/dead-letter:** rejects the message and routes it per dead-letter policy if supported by the broker.
- **Visibility timeout/lease expiry:** message becomes eligible for redelivery if the consumer neither completes nor extends the lease.
- **Delayed retry:** message is held in a dedicated queue/topic or scheduler until retry time.

Never assume all brokers share identical DLQ or retry mechanisms. Inspect specific configurations for acks, visibility, delivery counts, TTLs, dead-letter exchanges/policies, offset commits, and ordering.

## 2. Classifying Errors Before Sending Messages to Retry

Not every error should be retried. A sound policy distinguishes at least four categories.

### 2.1. Transient Errors

Errors that may resolve once infrastructure or dependencies recover:
- HTTP 503 or gRPC UNAVAILABLE from a dependency.
- Connection reset or temporary DNS failure.
- Database failover in progress.
- Rate limit with a recovery window.
- Temporary storage/network interruption.
- Consumer interrupted while the broker still retains the message.

Can be retried with backoff, jitter, deadlines, and a retry budget if the operation is safe.

### 2.2. Permanent or Deterministic Errors

Errors that will recur if the exact same message is sent under identical conditions:
- Malformed payload schema or missing required fields.
- Event version unsupported by the consumer.
- Invalid enum or field value.
- Invalid signature/checksum.
- Permanent business rule rejection.
- Wrong or permanently nonexistent resource ID per contract.
- Message missing metadata needed to identify tenant or operation.

Do not place these errors into infinite retry loops. Route to DLQ or quarantine with reason codes and evidence.

### 2.3. Conflict Errors Requiring State Changes

Some errors can succeed on retry after reading fresh state or waiting for a condition:
- Optimistic concurrency conflict.
- Database serialization failure or deadlock victim after rollback.
- Resource not yet in the required state.
- Event arriving ahead of a prerequisite event.
- Unsatisfied version precondition.
- Partition or key currently locked by another owner.

Retries must include conflict resolution—such as reloading state, waiting for dependency events, or using ordering keys. Resending identically in a tight loop rarely makes progress.

### 2.4. Unknown Outcomes

The consumer may not know whether the side effect committed:
- Database committed, but consumer died before ack.
- External API created the payment, yet the response was lost.
- Downstream publish succeeded, yet producer timed out waiting for confirmation.
- Consumer finished processing, yet broker disconnected before offset commit.

This is not proof that the operation failed. Use idempotency, inbox/deduplication, or reconciliation before executing the side effect again.

## 3. What Is a Retry Queue?

A retry queue holds messages for re-execution after a delay or once a condition holds. Rather than nacking and immediately requeuing onto the main queue, the consumer can forward the message to a retry queue with attempt metadata and the next due time.

A typical architecture includes:
- **Main queue/topic:** receives incoming messages.
- **Consumer group:** processes primary messages.
- **Retry queue/topic:** holds messages awaiting retry.
- **Scheduler/delay mechanism:** determines when messages become eligible again.
- **DLQ:** holds messages exceeding policy or unprocessable.
- **Replay/redrive worker:** returns eligible messages to the main flow.

Retry queues may be implemented via separate TTL queues, delayed messages, scheduled delivery, tiered retry topics, or a scheduler tracking due timestamps. The choice depends on broker capabilities, ordering needs, throughput, and timing precision.

### 3.1. Why Not Retry Immediately Inside the Consumer?

If a consumer holds its thread and retries continuously:
- Workers stay occupied while waiting on dependencies.
- Other messages are delayed.
- Multiple consumers can synchronize retries.
- Retry traffic spikes precisely when dependencies are weak.
- Visibility timeouts may expire, causing duplicate broker deliveries.
- Shutdowns/restarts make attempt state hard to preserve.

Retry queues let consumers release workers and delegate retry timing to the scheduler/broker. However, moving to a retry queue is itself a publish operation; ensure messages are not lost between publishing the retry and acking the original message.

### 3.2. Atomic Handoff Between Main Queue and Retry Queue

A critical failure risk:
1. Consumer publishes message to retry queue.
2. Retry publish succeeds.
3. Consumer crashes before acking the original message.
4. Broker redelivers the original message.
5. Consumer publishes another retry copy.

Mitigate using idempotent publishing, outbox/inbox, deduplication keys, or safe repeatable retry transfers. Ack the original message only after retry handoff is durably confirmed per contract.

Without cross-broker transactions, accept at-least-once handoff and make the queue-transfer step idempotent.

## 4. Designing a Retry Schedule

A retry schedule determines when and up to how many times a message is retried.

### 4.1. Fixed Delay

For example, retrying after 5 seconds on every attempt. Simple, yet can create synchronized retry waves if many messages fail together.

Suitable for:
- Brief, low-frequency transient errors.
- Consumers with added jitter.
- Dependencies returning explicit retry timestamps.

Avoid short fixed delays for prolonged outages or millions of concurrent messages.

### 4.2. Exponential Backoff

Wait duration grows with attempt number:

\[
d_n = \min(d_{\max}, d_0 \times 2^n)
\]

For example, 1-second base, 5-minute cap:
- Attempt 1: up to roughly 1 second.
- Attempt 2: up to roughly 2 seconds.
- Attempt 3: up to roughly 4 seconds.
- Subsequent attempts grow up to the cap.

Exponential backoff slows retry pressure during prolonged failures. Explicitly define whether attempt index starts at 0 or 1 to prevent schedule drift.

### 4.3. Jitter

Jitter adds randomness so multiple consumers do not retry simultaneously. With full jitter:

\[
wait_n \sim U(0,d_n)
\]

Equal jitter or decorrelated jitter may be used per policy. Regardless of formula, enforce a cap and a deadline. Jitter never replaces retry limits.

### 4.4. Retry-After and Server-Directed Delays

If a dependency returns `Retry-After` or a structured retry timestamp:
- Never retry earlier than specified.
- Check message deadlines and business expiry.
- Cap server values exceeding operational limits.
- Avoid scheduling bursts of messages onto the exact same timestamp.
- Record both requested delay and actual scheduled time.

If the retry time exceeds message expiry, route to terminal handling or DLQ per policy; do not hold messages indefinitely.

### 4.5. Retry Tiers

Some systems use tiered retry queues:
- Fast retries for brief network glitches.
- Medium-delay retries for dependency recovery.
- Slow retries for errors needing longer remediation windows.
- DLQ after exhausting attempts or exceeding message age.

Example:
- Tier 1: 5–30 seconds.
- Tier 2: 1–5 minutes.
- Tier 3: 15–60 minutes.
- Then DLQ.

These are illustrative only. Schedules must reflect dependency recovery profiles, business deadlines, queue throughput, and SLOs.

## 5. Attempt Limits and Message Age

Each message needs explicit bounds:
- Maximum delivery/handler attempts.
- Maximum retry age.
- Business expiry/deadline.
- Maximum redrive count.
- Maximum in-flight duration.
- Retry budget per queue or dependency.

Broker delivery count does not always equal handler executions. For instance, a consumer may receive a message and crash before starting the handler, or the broker may redeliver on visibility timeout. Define attempt counters intentionally and persist application-level attempts separately if needed.

### 5.1. Max Attempts

If max attempts is 5, clarify:
- Does total deliveries include the initial delivery?
- Does the counter increment only when the handler runs or on every broker delivery?
- Do pre-handler errors count toward the limit?
- Does DLQ redrive reset or preserve retry history?
- How many downstream calls can one attempt issue?

Inconsistent counting causes systems to retry far more than policy intends.

### 5.2. Message Age and Expiry

Messages can lose business value after a point in time:
- Price quote expired.
- Reservation already cancelled.
- Notification no longer relevant.
- Job exceeded deadline.
- Older event version superseded.
- Command no longer valid under current state.

Once expired, do not continue retrying merely because the dependency recovered. Assign a clear terminal outcome: expired, cancelled, superseded, or dead-lettered.

## 6. Dead-Letter Queue (DLQ)

A DLQ stores messages that cannot or should not continue automated retry processing per policy. DLQs isolate poison messages, preserve evidence, and enable investigation or controlled replay.

A DLQ does not fix messages or prove completion. A message in a DLQ usually remains unfinished work under the business contract until repaired, discarded per policy, or reconciled.

### 6.1. When to Route to DLQ?

Common triggers:
- Max attempts exceeded.
- Message exceeded max age or business deadline.
- Invalid payload/schema.
- Unsupported event version.
- Invariant violation.
- Missing required reference.
- Deterministic, non-self-healing error.
- Message requires manual intervention.
- Automatic replay is unsafe.

Do not send every failure straight to DLQ. Brief transient errors can recover via retries. Conversely, do not retry poison messages for hours when errors are deterministic.

### 6.2. DLQ Must Preserve Original Metadata

Retain:
- Original message ID and event ID.
- Logical operation ID.
- Original queue/topic/partition.
- Original key/ordering key.
- Original timestamps and expiry.
- Payload or secure reference to payload.
- Schema/event version.
- Delivery count and handler attempt history.
- First/last failure timestamps.
- Error class/code and reason.
- Consumer group, handler version, and build.
- Correlation/trace ID.
- Retry schedule executed.
- Run ID or incident ID if applicable.

Never store only exception text. Retain enough context to diagnose why it failed and whether replay is safe.

### 6.3. Poison Messages

A poison message consistently fails consumers or causes unsafe behavior. Examples:
- Unparseable JSON.
- Unsupported schema version.
- Payload field triggering handler crashes.
- Event referencing permanently missing state.
- Message containing invariant-violating data.
- Handler bug crashing the worker on every attempt for that message.

Poison messages can cause head-of-line blocking in ordered queues. Detect them quickly, limit attempts, and quarantine/DLQ per policy.

### 6.4. DLQ Is Not a Trash Can

Messages in a DLQ require:
- An owner or responsible team.
- A reason code.
- Severity/impact rating.
- Age and retention tracking.
- Business disposition.
- Replay eligibility.
- An audit trail.
- Alerts when depth or oldest age crosses thresholds.

Never purge messages merely to reset a DLQ dashboard to 0. If messages are discarded per business policy, document the reason and decision evidence.

## 7. How Do Retry Queues and DLQs Differ?

| Attribute | Retry Queue | Dead-Letter Queue |
|---|---|---|
| Purpose | Wait for scheduled reprocessing per policy | Isolate messages that cannot be processed automatically |
| Entry criteria | Recoverable errors or transient waits | Exhausted attempts, permanent errors, or investigation needed |
| Next action | Automatic per schedule | Typically requires triage or controlled redrive |
| Metadata | Attempts, due time, error | Full history and failure reason |
| TTL | Per retry schedule/expiry | Per retention and audit policy |
| Alerts | Retry rate, delay, backlog | DLQ depth, oldest age, severity |
| Risk | Retry amplification and ordering issues | Stagnant messages, unsafe replay, or lost work |

Some brokers use the term dead-letter exchange or dead-letter topic for general rejections. That does not mean every routed message exhausted business retries. Document the system's exact routing rules.

## 8. Message Envelope and Retry Metadata

Message envelopes should separate business payload from operational metadata.

Example:

~~~json
{
  "message_id": "msg-019",
  "event_id": "evt-order-482",
  "logical_operation_id": "order-482",
  "correlation_id": "corr-7f2",
  "event_type": "inventory.reservation.requested",
  "schema_version": 3,
  "occurred_at_utc": "2026-12-10T04:00:00Z",
  "expires_at_utc": "2026-12-10T04:30:00Z",
  "ordering_key": "item-91",
  "delivery": {
    "handler_attempt": 2,
    "retry_tier": 1,
    "scheduled_at_utc": "2026-12-10T04:05:00Z",
    "first_failure_at_utc": "2026-12-10T04:01:00Z"
  },
  "payload": {
    "reservation_id": "res-482",
    "item_id": "item-91",
    "quantity": 1
  }
}
~~~

This structure is illustrative. Broker-managed delivery counts may reside in separate headers. Never trust arbitrary producer-supplied metadata for authorization or attempt limits without consumer validation.

### 8.1. Keeping Message Identity Stable

When moving to a retry queue:
- Preserve message ID and logical operation ID.
- Generate a new delivery/attempt ID if needed.
- Increment attempt counters from one authoritative source.
- Preserve ordering key and event sequence.
- Record retry reason and due time.
- Never mint a new event ID for the same logical event.

When redriving from DLQ, attach a separate redrive ID while preserving original identity so deduplication continues working.

## 9. Idempotency and At-Least-Once Processing

Many brokers and consumer architectures provide at-least-once delivery. Messages may be redelivered; consumers must tolerate duplicates.

### 9.1. Inbox/Deduplication Pattern

Consumers can store event IDs or message IDs in an inbox table with a unique constraint. Within the same transaction:
1. Check whether the event has already been processed.
2. If already processed, skip side effects and ack.
3. If not, insert the inbox record.
4. Apply business state updates.
5. Commit transaction.
6. Ack message.

Inbox records and business updates must share an atomic boundary when using a shared database. Otherwise, implement a recoverable, reconcilable protocol.

### 9.2. Side Effects Outside the Database

If handlers call payment providers, send emails, or emit downstream events, an inbox transaction alone does not protect external side effects.

Options:
- Provider-side idempotency keys.
- Transactional outbox.
- Downstream consumer inbox.
- Workflow state machine.
- Reconciliation by operation ID.
- Compensation when side effects cannot be rolled back.

Do not ack messages merely after dispatching a dependency call; know which contract state the side effect reached.

### 9.3. Exactly-Once and Practical Limits

A broker may offer transactions or exactly-once processing within a bounded scope, yet this does not automatically guarantee end-to-end exactly-once across all databases, HTTP APIs, and external side effects.

Describe guarantees by boundary:
- Exactly-once consume/produce within broker transactions.
- At-least-once delivery with idempotent consumers.
- Deduplicated business operations in the database.
- External side effects protected by provider idempotency.
- Reconciliation for unknown outcomes.

Avoid blanket “exactly-once” claims without stating boundaries.

## 10. Ordering and Retries

Retries can alter message order. This matters when events for the same entity must be applied sequentially.

Example:
- Event 1: account opened.
- Event 2: balance credited.
- Event 3: account closed.

If Event 1 enters a retry queue while Event 2 keeps processing, consumers may receive the credit before the account is opened.

### 10.1. Ordering Keys

Use partition keys or ordering keys to route ordered messages into the same lane. However, a separate retry queue can break messages out of their original order.

Decide:
- Should later messages with the same key be blocked while one retries?
- Can messages be skipped/deferred by sequence?
- Is a per-key retry lane needed?
- Can different keys execute concurrently?
- When an older message goes to DLQ, may newer messages for that key proceed?

### 10.2. Head-of-Line Blocking

Strict ordering can let a single poison message stall an entire partition. Skipping failed messages can corrupt state. Options include:
- Pausing the partition or key until resolved.
- Routing failed messages to DLQ and marking the key blocked.
- Allowing later events only if independent or version-guarded.
- Using snapshots/rebuilds to recover state.
- Enforcing sequence validation at the consumer.

Do not “solve” ordering simply by pushing every failing message to DLQ and continuing when subsequent events depend on earlier ones.

## 11. Retry Queues and System Load

Retry traffic is additive load. During dependency degradation, new arrivals continue while older messages retry. Without limits, total load can far exceed normal arrival rates.

Guardrails:
- Per-dependency or per-queue retry budgets.
- Max in-flight retries.
- Delayed queues instead of immediate requeues.
- Backoff and jitter.
- Consumer concurrency caps.
- Per-key/per-tenant isolation.
- Circuit breakers.
- Bounded queues and admission control.
- Policy-driven load shedding or consumption pausing.
- Retry expiry and dead-letter thresholds.

### 11.1. Retry Amplification

When each attempt triggers multiple downstream calls, load multiplies across layers.

Example:
- Producer retries publish 3 times.
- Consumer retries handler 4 times.
- Handler calls dependency with 3 attempts each time.
- One logical message can generate up to 36 downstream calls in the worst case, excluding redeliveries and replays.

Configure retry policies across layers with awareness of logical operations. Avoid independent nested retry loops lacking shared deadlines or budgets.

### 11.2. Consumer Pause and Backpressure

When dependencies overload:
- Lower consumer concurrency.
- Pause partitions or subscriptions if supported by the broker.
- Keep messages in the broker rather than immediately churning them into retry queues.
- Use delayed retries for errors needing wait time.
- Isolate independent queues.
- Monitor backlog age and retention.

Pausing consumption is not always safe; account for retention, leases, partition rebalances, and business deadlines.

## 12. Redrive and Replay from DLQ

Redrive moves messages from a DLQ back into a queue/topic for reprocessing. Replay may mean re-reading historical events to rebuild projections or re-run workflows. Distinguish the two, as their impact and semantics differ.

### 12.1. Pre-Redrive Preconditions

Before redriving:
- Root cause is identified or reason the message can now succeed is verified.
- Consumer version supports the schema.
- Current business state permits the operation.
- Message has not expired, or expiry handling policy is in place.
- Idempotency/deduplication state remains intact.
- Dependencies are healthy with sufficient capacity.
- Ordering/sequences are preserved.
- Rollback or batch-abort plan is ready.
- Owner approval obtained when critical data is affected.

Do not redrive an entire DLQ merely because a dependency just turned green. Some messages may be poison messages or carry invalid payloads.

### 12.2. Bounded Batch Redrive

Recommended steps:
1. Filter messages by reason, age, tenant, or schema.
2. Preview counts and sample payloads.
3. Run a small pilot batch.
4. Limit rate/concurrency.
5. Monitor duplicates, error rates, and queue age.
6. Halt if errors climb or invariants fail.
7. Scale batch size gradually once results stabilize.

Never replay millions of messages simultaneously into a freshly recovered dependency.

### 12.3. Preserving Lineage on Replay

During redrive, record:
- Original DLQ message ID.
- Original message/event ID.
- Redrive ID and batch ID.
- Operator/service identity.
- Reason and approval reference.
- Consumer version.
- Replay timestamp.
- Outcome and attempt count.
- Link to original evidence.

Do not overwrite failure history with the new state. You must know that a message failed, was investigated, how many times it was redriven, and its final outcome.

### 12.4. Expired Messages

Messages can lose business relevance. Do not redrive if:
- Reservation expired.
- Payment already reconciled.
- Notification is obsolete.
- Command was superseded.
- Consumer state is no longer compatible.

Archive, mark expired, or trigger compensation per business policy. Every discard decision must be audited and never disguised as success.

## 13. Schema Evolution and Incompatible Messages

Messages may land in DLQ because consumers do not support the schema version—due to rollout ordering or compatibility contract violations.

Check:
- Producer and consumer versions.
- Schema registry compatibility modes.
- Event versions and required fields.
- Unknown enum handling.
- Default values.
- Consumer deployment ordering.
- Retrying after consumer upgrades.
- Message retention long enough for deployment recovery.

Never manually edit DLQ payloads without recording transform version, source payload digest, and audit trail. If transformation is required, emit a transformed copy retaining lineage to the original message.

### 13.1. Poison Messages from Code Bugs

If a build has a bug causing specific payloads to crash handlers:
- Cap retries to stop crash loops.
- Route messages to quarantine/DLQ.
- Preserve stack trace, build ID, and secure payload reference.
- Fix the consumer.
- Verify compatibility.
- Redrive a small batch.
- Confirm no duplicate side effects occurred during earlier runs.

If the handler produced partial side effects before crashing, reconcile before replaying.

## 14. Queue Retention, DLQ Retention, and Capacity

Accumulated messages consume storage and may expire before processing. Distinguish:
- Broker retention.
- Retry delay.
- Message TTL.
- Business expiry.
- DLQ retention.
- Audit/evidence retention.

DLQ retention should span operational triage and business recovery windows. Unlimited retention, however, drives up storage costs and retains sensitive data too long.

Monitor:
- Queue depth and bytes.
- Oldest message age.
- Ingress/egress rates.
- Retry queue due counts.
- DLQ depth and oldest age.
- Expired message counts.
- Storage/quota utilization.
- Consumer lag.
- Redrive throughput.

When storage nears exhaustion, enforce clear policies: pause producers, throttle, reject, archive, or scale capacity. Never drop unprocessed messages without an explicit disposition.

## 15. Observing Retry Queues and DLQs

Key metrics:
- Messages received/processed/acked.
- Delivery attempts and handler attempts.
- Scheduled retry counts.
- Retry delay histogram.
- Retry success rate.
- DLQ ingress/egress.
- DLQ depth and oldest age.
- Poison message counts.
- Expired message counts.
- Redrive counts and redrive success.
- Suppressed duplicate counts.
- Consumer lag and partition blocked duration.
- Dependency error rate and saturation.
- Post-recovery queue drain rate.

### 15.1. Alerting by Age and Impact

A DLQ depth of 1 can be critical for a payment or data-loss event. A large DLQ depth may be minor if it contains expired notifications. Combine:
- Reason/severity.
- Oldest age.
- Business criticality.
- Affected tenants/partitions.
- Presence of unknown side effects.
- RTO/RPO or business deadlines.
- Abnormal ingress spikes.

Do not alert solely on fixed DLQ count thresholds.

### 15.2. Tracing and Correlation

Each message should carry correlation context across producer, broker, consumer, retry, and DLQ. For each attempt, log:
- Message/event ID.
- Logical operation ID.
- Delivery/attempt ID.
- Queue/topic/partition.
- Consumer group and build.
- Retry tier and due time.
- Error class/reason.
- Side-effect/transaction reference.
- Ack/nack outcome.
- Redrive ID if applicable.

Avoid logging raw sensitive payloads into logs or DLQ dashboards. Use redaction and secure payload storage.

## 16. DLQ Operational Procedure

A baseline runbook:
1. Receive alert keyed by reason and oldest age.
2. Identify queue, consumer group, and message scope.
3. Sample messages and classify errors.
4. Inspect builds, configs, and dependencies.
5. Check whether side effects already occurred.
6. Choose disposition: retry, repair, transform, replay, compensate, expire, or discard per policy.
7. Select batch size, rate limits, and stop conditions.
8. Execute audited redrive.
9. Monitor consumers, dependencies, duplicates, and invariants.
10. Reconcile remaining messages and close incident.

### 16.1. Dispositions Must Be Explicit

Every message eventually needs an explainable terminal state:
- Processed.
- Retried and processed.
- Redriven.
- Repaired and replayed.
- Compensated.
- Expired.
- Discarded with approved reason.
- Pending investigation.

Never use “DLQ cleared” as proof that business work finished.

## 17. Fault Injection and Test Scenarios

### 17.1. Dependency Unavailable

- Inject 503 or network timeouts into the dependency.
- Publish valid messages.
- Verify consumers classify errors as transient.
- Messages route to retry queue with delay.
- Consumer workers are freed.
- Once dependency recovers, messages process cleanly.
- Zero duplicate side effects.
- Backlog drains within limits.

### 17.2. Poison Message

- Publish malformed schema or unsupported version payloads.
- Verify handlers do not retry infinitely.
- Messages land in DLQ with reason codes and original metadata.
- Subsequent valid messages still process if ordering contract allows.
- Alerts trigger per severity.
- No lost payloads or evidence.

### 17.3. Crash After Side Effect Before Ack

- Consumer commits durable side effects.
- Kill process before ack/offset commit.
- Broker redelivers the message.
- Consumer uses inbox/idempotency to detect duplicate.
- Side effect exists once per business contract.
- Message eventually gets acked.

### 17.4. Crash During Retry Handoff

- Consumer publishes retry copy.
- Kill process before acking original message.
- Broker redelivers original message.
- Verify retry handoff is idempotent.
- No extra retry copies created outside policy.
- Message is not lost.

### 17.5. DLQ Redrive

- Route messages into DLQ.
- Fix root cause or deploy schema-compatible consumer.
- Preview batch and redrive a small subset.
- Verify original IDs, redrive IDs, and attempt history.
- Reconcile side effects and ordering.
- Halt if duplicates or error rates cross thresholds.

### 17.6. Retry Storm and Backlog

- Generate message bursts while dependency is unavailable.
- Restore dependency.
- Verify backoff/jitter, retry budgets, and consumer concurrency.
- Measure dependency RPS and queue drain rate.
- Confirm new messages remain served per fairness policy.
- Verify backlog neither exhausts storage nor exceeds message expiry.

## 18. Test Case Matrix

| Scenario | Fault/Condition | Expected Behavior | Evidence |
|---|---|---|---|
| Transient dependency error | Brief 503 | Delayed retry, then processed | Retry history, success event |
| Prolonged outage | Extended dependency down | Backoff/circuit/pause, bounded backlog | Queue age, retry rate |
| Invalid schema | Unparseable payload | DLQ/quarantine, no retry loop | Reason code, payload reference |
| Unsupported version | Old consumer receives new event | DLQ or compatibility handling | Schema version, consumer build |
| Crash after commit | Crash before ack | Redelivery, yet side effects idempotent | DB audit, inbox record |
| Retry handoff crash | Retry publish before original ack | No loss/duplication outside policy | Publish/ack history |
| Visibility expiry | Consumer slower than lease | Extend lease or dedup redelivery | Lease events, attempt IDs |
| Ordering conflict | Message N fails, N+1 arrives | Follows declared ordering policy | Sequence audit |
| DLQ replay | Batch redrive | Rate-limited replay with lineage | Redrive manifest |
| Expired command | Message past business deadline | Expire/compensate, do not execute late | Expiry decision |
| Dependency recovery | Service returns | Steady backlog drain | Throughput, oldest age |
| Storage pressure | Queue near quota | Backpressure/alerts, no silent drops | Storage metrics, producer outcomes |

## 19. Metrics, SLIs/SLOs, and Recovery Evidence

Retries/DLQs must be evaluated by logical business outcomes, not solely broker deliveries.

SLIs may include:
- Proportion of logical messages processed successfully before business deadline.
- Proportion of messages dead-lettered by reason.
- Message age p95/p99.
- Time from first failure to successful processing.
- Duplicate side-effect rate.
- Retry attempts per logical message.
- Message expiration rate.
- Consumer lag and queue drain rate.
- Proportion of DLQ items dispositioned within target time.

SLOs must define denominators:
- Total eligible logical messages.
- Which exclusion rules apply and why.
- How duplicate messages are counted.
- Whether policy-expired messages count as failures.
- Measurement window and partition/tenant scope.

### 19.1. RTO and RPO for Queue Processing

RTO in queue recovery can be measured from when dependency or consumer failure is detected until processing stabilizes and backlog clears within targets.

RPO concerns confirmed messages/events or side effects:
- Which messages received broker confirmation at the producer?
- Which messages were consumer-acked?
- Which side effects committed?
- Were any messages lost after broker failover?
- Were any events published or processed twice?
- How far were offsets/commit positions restored?

Never rely on `queue depth = 0` as sole proof. Queues can empty due to deletion or expiration. Reconcile producer IDs, broker offsets, consumer commits, inbox/outbox, and business records.

### 19.2. Stable Recovery Window

A service is considered recovered only when:
- Dependencies are healthy with no retry storms.
- Consumer throughput holds within thresholds.
- Oldest message age declines within budget.
- DLQ ingress returns to baseline or has clear dispositions.
- Zero duplicate/missing side effects.
- Ordering and invariants hold.
- SLIs hold across the defined stability window.

## 20. Sample Retry/DLQ Policy

~~~yaml
queue_policy:
  queue: inventory-reservation
  consumer_group: reservation-worker
  delivery_semantics: at-least-once

message:
  max_age_minutes: 60
  schema_versions_supported:
    - 2
    - 3
  stable_message_id: true
  stable_logical_operation_id: true
  idempotency_required: true

retry:
  max_handler_attempts: 5
  schedule:
    strategy: exponential
    initial_delay_seconds: 5
    max_delay_seconds: 900
    jitter: full
  retryable_errors:
    - dependency_unavailable
    - temporary_network_error
    - rate_limited
    - transaction_aborted
  non_retryable_errors:
    - invalid_schema
    - unsupported_event_version
    - invalid_business_payload
  unknown_outcome:
    action: reconcile_before_retry
  exhausted_action: dead_letter

dead_letter:
  queue: inventory-reservation-dlq
  preserve_original_payload: true
  preserve_headers: true
  preserve_attempt_history: true
  require_reason_code: true
  retention_days: 14
  alert_on_oldest_age_minutes: 15

redrive:
  require_root_cause_review: true
  max_batch_size: 100
  max_messages_per_second: 10
  preserve_original_message_id: true
  create_redrive_id: true
  stop_on_duplicate_or_invariant_violation: true

observability:
  record_logical_message_count: true
  record_handler_attempts: true
  record_retry_delay: true
  record_dlq_reason: true
  record_oldest_message_age: true
  record_redrive_lineage: true
~~~

Values are illustrative. Retry intervals, max attempts, TTLs, retention, batch sizes, and rate limits must align with business deadlines, broker capacity, dependency recovery, and SLOs.

## 21. Sample Run Manifest for Fault Injection

~~~yaml
experiment_id: REL-QUEUE-DLQ-006
scenario: transient-outage-poison-message-and-redrive
environment: isolated-reliability-test

workload:
  valid_messages: 500
  poison_messages: 5
  arrival_rate_per_second: 20
  ordering_key_count: 25

faults:
  - fault_id: F-QUEUE-01
    type: dependency_unavailable
    target: inventory-api
    duration_seconds: 90
  - fault_id: F-QUEUE-02
    type: consumer_crash_after_commit_before_ack
    target: reservation-worker
    occurrences: 3

expected:
  - Transient messages enter delayed retry
  - Poison messages reach DLQ within max attempts
  - Duplicate delivery does not duplicate reservation
  - Ordering contract is preserved per key
  - Redrive is rate limited and auditable
  - Backlog drains within recovery budget

observations:
  - logical_message_ids
  - delivery_attempts
  - handler_attempts
  - retry_due_time
  - dlq_reason_codes
  - oldest_message_age
  - consumer_lag
  - duplicate_suppressed_count
  - reservation_invariant_violations
  - redrive_batch_id
  - queue_drain_rate
  - recovery_stable_window

stop_conditions:
  - Duplicate business side effect detected
  - Message loss or unexplained disappearance
  - Ordering invariant violated
  - DLQ storage/retention safety limit exceeded
  - Dependency load exceeds guardrail
  - Fault cleanup cannot be verified

recovery:
  - Remove injected dependency fault
  - Reconcile in-flight and unknown-outcome messages
  - Verify retry and DLQ routing
  - Redrive approved messages in bounded batches
  - Verify backlog, ordering and business invariants
  - Confirm stable SLI window and RTO/RPO evidence

evidence:
  - Producer publish confirmations
  - Broker delivery/ack/offset records
  - Consumer logs and traces
  - Inbox/outbox and business transaction audit
  - Retry/DLQ/redrive history
  - UTC event timeline and run manifest
~~~

## 22. Pass Criteria and Stop Conditions

### Pass Criteria

- Transient errors retry per declared delay and attempt limits.
- Permanent/poison errors do not loop infinitely.
- Messages exhausting attempts route to DLQ with full reason and metadata.
- Retry handoffs neither drop nor duplicate messages outside contract.
- Consumer crashes after side effects create zero duplicate business outcomes.
- Per-key/partition ordering is maintained or handled per documented policy.
- Message expiry and redrive are controlled.
- DLQ has an owner, alerts, retention, and explicit dispositions.
- Retry traffic does not overload dependencies.
- Backlog drains within recovery budget once dependencies recover.
- Producer-confirmed messages and acknowledged side effects reconcile.
- SLIs/SLOs, RTO/RPO, and stability recovery windows meet targets.

### Stop Conditions

- Unexplained loss of messages or side effects.
- Duplicate payments/orders/reservations or invariant violations.
- Unbounded retry loops.
- Poison messages causing crash loops or blocking partitions past thresholds.
- Redrive generating bursts exceeding capacity.
- Messages replayed past business expiry without policy approval.
- Ordering/sequence invariants violated.
- DLQ or broker storage exceeding safety thresholds.
- Unable to verify fault cleanup or evidence completeness.

Abort testing whenever data loss or irreconcilable side effects are at risk. Never continue redriving merely to shrink DLQ depth.

## 23. Common Mistakes

- **Infinite immediate retries inside consumers:** ties up workers and amplifies load.
- **Routing all errors to retry queues:** poison messages merely delay before failing again.
- **Routing all errors straight to DLQ:** transient failures that could recover automatically are abandoned.
- **Acking before durable side effects:** crashes can drop work.
- **Non-idempotent consumers:** redeliveries duplicate side effects.
- **Publishing retry then acking original without handoff safety:** crashes create duplicate retries or message loss.
- **Dropping original identities:** breaks deduplication and lineage.
- **Counting delivery counts as handler attempts:** distorts retry metrics.
- **Ignoring ordering:** newer messages overtake older ones and corrupt state.
- **Redriving the entire DLQ at once:** newly recovered dependencies get overloaded again.
- **Purging DLQ to tidy dashboards:** business work can be lost.
- **Missing message expiry:** stale commands execute after losing validity.
- **Measuring only queue depth:** queues can empty due to dropped or expired messages.
- **Skipping post-failover reconciliation:** acknowledged messages or side effects may be missing.
- **No DLQ ownership:** failed messages accumulate with nobody resolving them.

## 24. Retry Queue, Dead-Letter, and Failed Message Testing Checklist

- [ ] Message ID, event ID, and logical operation ID defined.
- [ ] Transient, permanent, conflict, and unknown-outcome errors classified.
- [ ] Retry schedule specifies max attempts, max age, backoff, and jitter.
- [ ] Retry queue has explicit delayed delivery semantics.
- [ ] Handoff between main queue and retry queue is crash-safe.
- [ ] Ack happens only after durable side effects/handoff per contract.
- [ ] Consumer idempotency and deduplication survive restarts/failovers.
- [ ] Poison messages are detected and routed to DLQ with reason codes.
- [ ] DLQ preserves payload/reference, headers, schema, and attempt history.
- [ ] Ordering and head-of-line behavior verified.
- [ ] Redrive enforces preview, batch limits, rate limits, audits, and stop conditions.
- [ ] Message expiry, retention, and storage capacity have policies.
- [ ] Retry budgets prevent retry storms and cascading failures.
- [ ] Metrics separate logical messages, deliveries, handler attempts, and downstream calls.
- [ ] Fault injection covers dependency outage, crash-after-commit, handoff crash, and redrive.
- [ ] Zero message loss, duplicate side effects, or invariant violations.
- [ ] Backlog drain and DLQ dispositions verified.
- [ ] SLIs/SLOs, RTO/RPO, and stability recovery windows backed by evidence.

## 25. Key Takeaways

Retry queues hold messages for controlled reprocessing after a wait period; DLQs isolate messages that exhausted retry policies or require investigation. Both depend on error classification, attempt/age bounds, stable message identity, idempotency, ordering guards, and audited redrive workflows.

Do not retry every failure, and do not treat timeouts as proof that side effects did not occur. Ensure crash-safe handoff between main and retry queues, design consumers to tolerate redeliveries, prevent poison messages from triggering crash loops, and never turn DLQs into forgotten graveyards of work. When dependencies recover, replay in bounded batches, reconcile messages against business state, and conclude success only when backlogs, SLIs/SLOs, RTO/RPO, and stability windows are all backed by evidence.
