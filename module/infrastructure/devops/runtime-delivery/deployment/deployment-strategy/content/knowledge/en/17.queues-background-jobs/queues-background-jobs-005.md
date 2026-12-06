# Controlling Acknowledgements, Retries, and Duplicate Task Risks

## 1. Why can a queue deliver the same task multiple times?

Queues and background workers decouple user requests from long-running jobs such as sending emails, processing orders, generating invoices, syncing data, calling external services, or running batches. Brokers store messages and deliver them to consumers for processing. Upon completion, consumers send an acknowledgement (ack) so the broker knows the message was processed per system semantics.

In distributed environments, brokers and workers cannot always know with certainty whether a side effect occurred. For example:

1. Worker receives message `order-paid`.
2. Worker updates order state and calls a payment or notification service.
3. Worker completes business work, but the process crashes before the ack reaches the broker.
4. Broker sees no ack and redelivers the message.
5. Another worker executes the same task again.

A message can be delivered multiple times even when the broker behaves correctly. Redelivery occurs during worker restarts, network partitions, timeouts, visibility timeout expirations, consumer rebalances, or acks lost in transit.

**Operational principle:** design consumers to tolerate repeated execution safely; ack only after durable results are persisted; bound retries with error classification; and isolate unprocessable messages for investigation.

## 2. Distinguishing delivery semantics

### 2.1. At-most-once

Messages are delivered at most once. If a consumer acknowledges or drops a message before durable processing, subsequent failures can permanently lose the task.

The upside is avoiding redelivery via that mechanism, at the cost of accepting potential task loss. Only suitable for ignorable or regenerable tasks where business rules tolerate losing some messages.

### 2.2. At-least-once

Brokers continue redelivering a message until an ack is received or expiration/DLQ policies trigger. A message may be processed one or more times.

This is the common semantics for durable queues. It lowers message loss risks when workers crash, but consumers must tolerate redeliveries and duplicates.

### 2.3. Exactly-once and effectively-once

Exactly-once typically holds only within a specific transaction or broker boundary. A broker may support transactions or producer idempotence inside its own log; that does not automatically ensure one database write, one email sent, and one payment charged across independent systems.

In practice, effectively-once business effects are built using:

- Stable event IDs or idempotency keys.
- Deduplication/inbox tables with unique constraints.
- Recording processed markers and business updates in the same transaction.
- Transactional outboxes for downstream side effects sent to other systems.
- External APIs supporting idempotency keys or reconciliation.

Never promise stakeholders a message runs strictly once. Describe real semantics accurately: brokers may redeliver, while business effects are protected against duplication within designed boundaries.

| Semantics | Message loss risk | Duplicate processing risk | Consumer responsibility |
| --- | --- | --- | --- |
| At-most-once | Possible if failures happen after confirmation | Lower because mechanism avoids redelivery | Tolerate loss or maintain regeneration sources |
| At-least-once | Lower if broker/messages are durable and retries configured | Yes | Must be idempotent/deduplicating |
| Effectively-once | Depends on transactions and recovery mechanisms | Messages may still be redelivered | Protect business effects with transactions and idempotency |

## 3. Timing acknowledgements properly

### 3.1. Basic processing flow

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant W as Worker
    participant DB as Database
    B->>W: Deliver message
    W->>W: Validate and process
    W->>DB: Commit business change + processed event ID
    DB-->>W: Commit succeeded
    W->>B: ACK
    B-->>W: Delete/mark message complete
~~~

Acks should be sent after consumers finish all work requiring preservation and durably commit results. If a worker acks before committing, the broker may delete the message while the database lacks the result.

### 3.2. Acking before completion: task loss risk

Scenario:

1. Worker receives message.
2. Worker acks immediately.
3. Worker begins updating database.
4. Process crashes or database times out.
5. Broker considers the message complete and does not redeliver.

Result: the task may be lost. Never ack merely because a message arrived or entered process memory.

### 3.3. Acking after commit: duplicates remain possible

Scenario:

1. Worker writes database successfully.
2. Process crashes before ack reaches broker.
3. Broker redelivers message.
4. Worker reprocesses.

This failure window cannot be eliminated simply by reordering acks. Idempotency is needed so redelivery recognizes the business effect was already applied.

### 3.4. Acking after side effects outside the database

Suppose a worker successfully calls a payment provider and crashes before saving the result and acking. Redelivery may charge the customer again. A database transaction cannot span an external API unless the provider supports distributed transaction protocols, which is rare.

Solutions:

- Send stable idempotency keys per business operation.
- Persist operation state and provider references.
- Query or reconcile status before resending when prior responses are ambiguous.
- Use outboxes/sagas to manage multi-step flows and intermediate states.
- Never generate a new idempotency key on retry.

### 3.5. Ack, nack, and reject

Brokers typically provide operations:

- **ACK:** message processed successfully per consumer convention.
- **NACK/reject with requeue:** refuse message and return it to the queue for further delivery.
- **NACK/reject without requeue:** do not redeliver on current queue; may route to DLQ if configured.
- **Timeout/lease expiry:** broker considers the consumer no longer holding the message and may redeliver.

Names and semantics vary across RabbitMQ, Kafka, SQS, and others. Read documentation for your exact broker; never treat ACK/NACK across products as equivalent.

## 4. Idempotency: preventing repeated runs from duplicating effects

### 4.1. Defining idempotency

An idempotent operation can be executed multiple times with the same key/input while leaving final business state identical to a single execution.

Examples:

- Setting order status to `PAID` can be idempotent if checking state transitions and payment references.
- Adding 100,000 VND to a balance is not idempotent if reruns add it again.
- Sending email is typically not idempotent unless the provider deduplicates.
- Creating an invoice with a fixed `invoice_id` can be idempotent if the database enforces a unique key.

Idempotency is not simply checking seen messages in memory. Processes restart and multiple workers can process the same event concurrently. Persist markers durably with concurrency constraints where business effects take place.

### 4.2. Choosing stable idempotency keys

Prefer producer-generated event IDs or operation IDs preserved across all retries. Keys can include:

- Consumer/handler name.
- Event ID or operation ID.
- Tenant/account scope if IDs are not globally unique.
- Operation type if multiple independent handlers process one event.

Never use current timestamps or fresh random UUIDs generated per consumer retry. Never use payload hashes as sole keys if two valid transactions share identical payloads.

### 4.3. Inbox/deduplication table

PostgreSQL example:

~~~sql
CREATE TABLE processed_messages (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Within one transaction:

~~~sql
BEGIN;

INSERT INTO processed_messages (consumer_name, event_id)
VALUES ('order-projection', '9c1e9c18-3d7f-4e2d-8e21-51c8a7a2a001')
ON CONFLICT DO NOTHING;

-- Application checks affected row count before executing business updates.

COMMIT;
~~~

This SQL illustrates recording the marker. Applications must check inserted row counts; if the key already exists, skip business updates and ack the message. If first-time insert succeeds, run business updates in the same transaction. If the transaction rolls back, both the dedup marker and business updates roll back together.

### 4.4. Persisting dedup markers and business effects in one transaction

Processing pattern:

~~~text
BEGIN DATABASE TRANSACTION

insert processed_messages(consumer, event_id)

if insert affected 0 rows:
    COMMIT
    ACK message
    return

apply business state transition
validate invariant
COMMIT

ACK message
~~~

Unique constraints protect when two workers receive the same event nearly simultaneously. Checking with a `SELECT` before `INSERT` lets two workers both observe absence and both apply side effects.

If business effects live outside the database, an inbox table alone cannot guard those external calls across every crash window. Use destination API idempotency keys, outboxes, or saga/reconciliation processes.

### 4.5. Retention of dedup markers

Retain processed event IDs for at least the entire window during which messages might be redelivered or replayed:

- Queue/topic retention.
- Maximum retry delay.
- Time messages spend in DLQs.
- Replay/backfill windows.
- Backup restore or consumer group offset recovery windows.
- Regulatory/business reconciliation requirements.

Deleting dedup markers too early lets replayed old messages repeat business effects. Tables can use time-based partitioning/TTLs, provided they account for the event replay horizon.

## 5. Transactional outbox for transaction-triggered tasks

### 5.1. The dual-write problem

Applications often need to update a database and publish a message:

1. Write order to database.
2. Publish `order-created` to broker.

If the database commits but publishing fails, downstreams never learn the order was created. If publishing succeeds but the database rolls back, consumers receive an event without a corresponding record.

### 5.2. Outbox pattern

Write business state and outbox rows in the same transaction:

~~~sql
BEGIN;

INSERT INTO orders(id, status)
VALUES ('ORD-1001', 'CREATED');

INSERT INTO outbox_events(event_id, event_type, aggregate_id, payload)
VALUES (
    '9c1e9c18-3d7f-4e2d-8e21-51c8a7a2a001',
    'order-created',
    'ORD-1001',
    '{"order_id":"ORD-1001","status":"CREATED"}'
);

COMMIT;
~~~

A relay reads the outbox and publishes to the broker. Once the broker confirms, the relay marks the row sent or advances a checkpoint. The relay may crash after publishing before marking; thus events can publish twice. Consumers still require idempotency.

Outboxes solve atomicity between business updates and recording publish intent in the same database. They do not automatically create end-to-end exactly-once delivery.

### 5.3. Inbox + outbox

In multi-service architectures:

- Producers use outboxes to emit events durably.
- Consumers use inboxes/dedup to safely absorb duplicate events.
- Consumers write business state and next outbox events in the same transaction.
- Relays publish subsequent events.

This creates a recoverable and observable processing chain. Monitor outbox backlogs, oldest event age, publish attempts, and dead-letters.

## 6. Retries: classifying errors before redelivery

### 6.1. Transient vs. permanent errors

| Error class | Examples | Handling approach |
| --- | --- | --- |
| Network/transient | Connection reset, DNS timeout, temporary unavailable | Retry with backoff and limits |
| Rate limit | HTTP 429, quota exceeded | Honor `Retry-After`, reduce concurrency |
| Service transient | HTTP 5xx, database failover, broker unavailable | Bounded retry, monitor dependencies |
| Lock/contention | Deadlock, optimistic concurrency conflict | Safe transaction retry with jitter |
| Validation/permanent | Missing required field, invalid format | Never retry infinitely; route to DLQ/quarantine |
| Authorization/config | Bad credentials, missing permissions | Pause/alert or retry after config fix; avoid tight loops |
| Business rejection | Cancelled order, disallowed state | Record business outcome; do not retry like network errors |
| Poison message | Payload consistently crashes consumer or fails deserialization | Isolate, log error, and investigate |

Do not mechanically classify every HTTP 4xx as permanent or every 5xx as transient. For instance, 401 may stem from expired refreshable credentials; 409 may be a conflict requiring state refresh; 429 typically requires throttling down.

### 6.2. Exponential backoff and jitter

Immediate continuous retries can create retry storms against overloaded dependencies. Exponential backoff grows wait times after each failure:

\[
delay_n = \min(maxDelay, baseDelay \times 2^n)
\]

Add jitter so workers do not retry simultaneously:

\[
actualDelay = random(0, delay_n)
\]

Example: base delay 1 second, max delay 5 minutes, max 8 retries. These numbers are illustrative; calibrate based on timeout budgets, SLAs, dependency recovery speeds, and acceptable backlogs.

### 6.3. Retry limits and retry budgets

Each message should track:

- Attempt or retry count.
- Next retry timestamp.
- Last error and error class.
- Cumulative processing time spent.
- Business expiration deadline if the message loses value past a time.

Enforce retry limits per message and system-wide. If every worker retries a failing dependency, total requests can far exceed normal traffic. Pause consumers or open circuit breakers when dependencies degrade.

### 6.4. Avoid immediate requeue loops for recurring failures

With RabbitMQ, nacking with `requeue=true` immediately can trap the same message in a hot loop between broker and consumer. On other brokers, zero-delay retries similarly generate high load and starve newer messages.

Use delayed retry queues/topics, scheduled retries, or controlled visibility timeouts. Beyond max attempts, move messages to a DLQ/quarantine.

## 7. Visibility timeout, leases, and processing duration

### 7.1. Visibility timeout too short

Some brokers hide messages from other consumers during processing. If a worker takes longer than the visibility timeout, the message may be delivered to another worker. Two workers can then run the same task simultaneously.

Set visibility timeouts above high-percentile expected processing durations, plus margins for network/commits. For long jobs, extend leases/visibility periodically via heartbeats.

### 7.2. Visibility timeout too long

If a worker crashes right after receiving a message while timeouts are very long, the message stays hidden long before retrying, stretching recovery times.

Choose timeouts balancing duplicate risk from short timeouts against slow recovery from long timeouts. Monitor ages of in-flight messages and actual processing durations.

### 7.3. Heartbeats and lease renewal

Long-running workers must renew leases before expiration. If renewal fails or connectivity drops, workers should assume another consumer may claim the message. Idempotency remains mandatory; heartbeats do not eliminate every race condition.

Do not renew leases indefinitely for hung messages. Set maximum duration caps, business timeouts, and mechanisms to move stuck jobs into intervention states.

## 8. Dead-letter queues and replay

### 8.1. When to send messages to the DLQ

Route messages to DLQ/quarantine when:

- Retry limits are exhausted.
- Payloads are invalid or schemas incompatible.
- Business rules permanently reject and require investigation.
- Workers repeatedly crash on the same message.
- Messages exceed business expiration deadlines.

DLQs must preserve original payloads or safe references, event IDs, source queues/topics, consumer versions, retry counts, last errors, timestamps, and trace/correlation IDs. Do not log unnecessary secrets or PII.

### 8.2. DLQs are not a place to forget messages

Design an operational workflow:

1. Alert when DLQs receive new messages or grow rapidly.
2. Triage errors by schema, dependency, data, or bug.
3. Decide whether to patch data, fix consumers, or discard per policy.
4. Verify idempotency and side effects prior to replay.
5. Replay with rate limits, in batches, with audit trails.
6. Confirm messages process cleanly and DLQ counts drop as expected.

Do not bulk-replay immediately after fixing a consumer if dependencies remain overloaded or messages trigger non-idempotent side effects.

### 8.3. Poison messages

Poison messages crash consumers every time they are received. If the broker always requeues to the main queue, those messages can block subsequent messages or exhaust capacity.

Mitigations:

- Cap delivery counts.
- Quarantine failing messages past thresholds.
- Capture stack/error fingerprints and payload references.
- Avoid logging full sensitive data.
- Build replay tooling post-fix.

## 9. Differences across brokers

### 9.1. RabbitMQ

With manual acknowledgement:

- Consumer receives a delivery tag.
- Processes and commits business effects.
- Sends `basic.ack` upon success.
- Uses `basic.nack`/`reject` on errors per requeue or dead-letter policy.

Pseudocode example:

~~~python
def handle_delivery(channel, method, properties, body):
    try:
        event = decode_and_validate(body)
        process_idempotently(event)
        channel.basic_ack(delivery_tag=method.delivery_tag)
    except PermanentMessageError:
        channel.basic_nack(
            delivery_tag=method.delivery_tag,
            requeue=False
        )
    except TransientError:
        schedule_delayed_retry(body, properties)
        channel.basic_ack(delivery_tag=method.delivery_tag)
~~~

This pseudocode assumes `schedule_delayed_retry` durably persists the retry message and protects against loss between publishing the retry and acking the original. Real implementations need publisher confirms, retry topologies, or outboxes to eliminate loss windows. Never ack the original without guaranteeing the retry copy is safely stored.

RabbitMQ can redeliver if channels/connections close before acks are confirmed. Prefetch caps unacked messages; setting it too high lets slow consumers hoard messages.

### 9.2. Apache Kafka

Kafka generally tracks consumer progress via per-partition offset commits rather than per-message acks like RabbitMQ.

Principles:

- Process records and durably persist business effects before committing offsets.
- Committing offsets before processing finishes risks skipping records on crashes.
- Finishing processing but crashing before committing risks rereading records.
- When processing concurrently within one partition, commit only the highest offset where all preceding offsets finished contiguously; never commit past incomplete records.
- Rebalances can reassign partitions to other consumers; in-flight work and commits must follow proper lifecycle hooks.

Pseudocode example:

~~~text
for record in consumer:
    begin database transaction
    if event_id is not already processed:
        apply business update
        record event_id in inbox
    commit database transaction
    commit Kafka offset after completed record
~~~

Kafka transactions can coordinate consume-process-produce within Kafka when configured properly, yet do not automatically make external databases or payment providers transactional. Consumers still need idempotency for external side effects.

### 9.3. Amazon SQS

With SQS:

- Consumer receives a message and it turns invisible for the visibility timeout.
- After durable processing, call `DeleteMessage`.
- If the worker crashes or timeouts expire before deletion, the message may reappear.
- For long jobs, extend visibility timeouts via appropriate API calls.
- Configure redrive policies/`maxReceiveCount` to move failing messages to DLQs.

SQS Standard provides at-least-once delivery and can deliver duplicates. FIFO offers deduplication/ordering within queue limits, yet does not replace idempotency in business databases or external systems.

### 9.4. Do not mix broker semantics

| Broker | Confirmation/progress mechanism | Common duplicate windows |
| --- | --- | --- |
| RabbitMQ | Manual ack/nack per delivery | Business commit finished but ack missed broker; channel closed |
| Kafka | Offset commit per partition | Record processed but offset uncommitted; rebalance |
| SQS | Delete message before visibility expires | Worker finished but skipped `DeleteMessage`; visibility expired |

Application adapter abstractions should not hide critical differences like offset ordering, prefetch, visibility timeouts, or dead-letter policies.

## 10. Ordering, concurrency, and backpressure

### 10.1. Ordering is not automatic in every queue

If business rules require ordering, define ordering keys:

- By order ID, account ID, or aggregate ID.
- Route events for the same aggregate to one partition/group.
- Process sequentially within key boundaries.
- Validate versions/sequences to reject stale late-arriving events.

Do not enforce global ordering if per-aggregate ordering suffices; global order reduces concurrency. In Kafka, partition keys steer same-key records to the same partition. In SQS FIFO, message group IDs define ordering groups.

### 10.2. Concurrency and parallel duplicates

Two workers can receive the same message due to lease/visibility expiration or redelivery. One worker may still be running when the broker reassigns work to another. Idempotency and unique constraints must resolve races in the database, not just in-process locks.

Cap concurrency based on database and dependency capacities. Increasing consumer counts will not raise throughput if bottlenecks lie in connection pools, locks, or API rate limits.

### 10.3. Backpressure

When producer rates exceed consumer rates:

- Queue backlogs grow.
- Message age climbs and may breach business deadlines.
- Retries/DLQs climb as dependencies saturate.
- Databases and external APIs can get overwhelmed as consumers scale out.

Apply prefetch/batch/concurrency limits, backlog-age/depth autoscaling with hysteresis, rate limits, and circuit breakers. Scaling workers must simultaneously account for dependency connection budgets.

### 10.4. Batch processing

When a batch contains multiple records:

- Define whether acks/commits occur per record or per batch.
- Never ack an entire batch if part of it failed to persist durably.
- Persist checkpoints or reprocess safely if batches crash.
- Isolate individual bad records instead of forcing endless retries of entire batches when feasible.

## 11. Deploying and updating workers safely

### 11.1. Mixed-version consumers

During Rolling Updates, old and new workers can consume the same queue concurrently. Producers may emit new events while old workers still run. Ensure:

- Old consumers ignore new fields or upgrade before producers emit new contracts.
- New consumers read legacy events in backlogs.
- Old retry/DLQ messages remain processable by new versions.
- Database schemas stay compatible with both versions.
- Business effects are not duplicated if messages redeliver between old and new workers.

Expand schemas/events compatibly first; contract only after backlogs, retry queues, and DLQs no longer require old consumers.

### 11.2. Recreate

When stopping all old workers before starting new ones:

1. Stop intake of new messages.
2. Wait for in-flight messages to finish within deadlines.
3. Ack successfully committed messages.
4. Leave incomplete messages for broker redelivery or retry per policy.
5. Exit processes after draining.
6. Start new workers and verify backlog drainage.

Recreate can grow backlogs during downtime. Plan post-startup catch-up capacity and never ack unfinished messages merely to drain faster.

### 11.3. Rolling Update

When old and new workers coexist:

- Use graceful shutdown so terminating Pods stop polling new messages.
- Complete or release leases for in-flight messages.
- Set termination grace periods long enough for planned drains.
- Verify old and new workers understand shared schemas/contracts.
- Track consumer lag, retries, and errors by version.

Kubernetes readiness false removes Pods from HTTP Services but does not stop consumer polling. Applications must explicitly pause consumption upon SIGTERM or termination state changes.

### 11.4. Blue-Green

Blue and Green worker pools may both connect to queues. With competing-consumer queues, brokers distribute messages across both pools; this is valid if versions are compatible and share semantics. However, if only Green should process post-cutover, pause/stop Blue or explicitly shift producer/queue routing.

Do not run Blue and Green as two independent consumer groups on the same Kafka topic unless both groups are meant to process every record. Two separate groups receive duplicate copies of the stream; control side effects or use explicit topic/partition routing.

### 11.5. Canaries for background workers

Canary workers cannot default to 5% of Pods to ensure processing 5% of messages. Distribution depends on broker mechanics:

- With competing-consumer queues, consumer count and prefetch affect distribution without yielding steady per-message ratios.
- With Kafka, adding consumers to the same group rebalances partitions; it does not directly split traffic by request percentage.
- A separate Kafka consumer group reading the same topic receives all records independently, not a slice.
- Route specific tenants/keys/partitions to separate queues/topics or use controlled assignments/routing keys.
- Shadow consumers can read copies for comparison, but must suppress side effects.

Canary workers need metrics tagged by version, queue, partition, tenant cohort, and business outcome. Keep the ability to halt candidates without losing messages or stranding backlogs.

## 12. Graceful shutdown on Kubernetes

### 12.1. Worker termination sequence

When a Pod receives SIGTERM:

1. Mark the worker unable to take additional messages.
2. Stop polling/fetching or pause partitions/consumers.
3. Wait for in-flight tasks to complete within the grace period.
4. Commit business transactions and ack/commit offsets for completed tasks.
5. Leave incomplete tasks unacked; close channels/leases for broker redelivery or release via API.
6. Close connections and exit the process.

Never rely solely on a `preStop` sleep. A fixed wait proves nothing about drain completion and can get Pods killed mid-task. Shutdown logic belongs inside the application and must be tested.

### 12.2. Illustrative Deployment

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-worker
  namespace: prod
spec:
  replicas: 4
  selector:
    matchLabels:
      app: invoice-worker
  template:
    metadata:
      labels:
        app: invoice-worker
    spec:
      terminationGracePeriodSeconds: 120
      containers:
        - name: worker
          image: registry.example.com/invoice-worker:v3.2.0
          env:
            - name: SHUTDOWN_DRAIN_TIMEOUT_SECONDS
              value: "90"
          lifecycle:
            preStop:
              exec:
                command: ["/app/worker-control", "stop-consuming"]
~~~

This is illustrative; `/app/worker-control` must be an actual command provided by the app. Drain limits must reflect p99 processing times and shutdown budgets; `terminationGracePeriodSeconds` must exceed stop + drain + connection cleanup times. For longer jobs, use checkpoints/lease renewals or split jobs into smaller units.

### 12.3. Scale down and autoscaling

During HPA scale-in, Pods may terminate while holding messages. Workers must support graceful draining and idempotency. Set `minReplicas` to fit SLAs and queue ages; scale on oldest-message age or queue depth where appropriate, while avoiding scale-outs that saturate databases/external APIs.

`PodDisruptionBudget` limits voluntary disruptions in some situations, yet does not replace SIGTERM handling, ack semantics, or duplicate protection.

## 13. Observability for acks, retries, and duplicates

### 13.1. Operational metrics

Monitor by queue/topic, consumer, version, and region:

- Messages received, acked, nacked, deleted, or committed.
- Redelivery counts and duplicates detected.
- Retry counts by error class and retry delays.
- DLQ depth, DLQ oldest age, and DLQ inflow rate.
- Queue depth, oldest message age, and consumer lag.
- In-flight/unacked messages, prefetch, and processing concurrency.
- Processing duration p50/p95/p99.
- Ack/commit latency and ack/commit errors.
- Idempotency hit rates and business operation conflicts.
- Outbox backlog, publish retries, and inbox/dedup insert conflicts.

Never watch queue depth alone. A queue with few messages can have a stuck old message; a queue with many messages might drain rapidly if throughput is high. Oldest-message age often reflects SLAs better.

### 13.2. Logs and traces

Each execution should record:

- Event/message ID and correlation/trace ID.
- Queue/topic, partition, and offset/delivery tag where applicable.
- Consumer name, app version, and release ID.
- Attempt/delivery count and error class.
- Idempotency decision: first-process vs. duplicate-skip.
- Processing duration, transaction outcome, and ack/commit outcome.

Never log tokens, secrets, or unnecessary PII payloads. Use sampling/redaction and access controls.

### 13.3. Suggested alerts

| Condition | Meaning | Action |
| --- | --- | --- |
| Oldest message age breaches SLA | Backlog lagging | Inspect throughput, dependencies, and consumer capacity |
| Redelivery spike | Worker crashes, timeouts, or visibility too short | Check ack timing, leases, and restarts |
| Rapid DLQ growth | Poison messages or contract errors | Stop retry loops, triage, and investigate |
| Ack/commit errors rising | Broker/network or lifecycle errors | Inspect connections, rebalances, and permissions |
| Duplicate business effects | Missing idempotency or race conditions | Pause affected consumers/side effects and reconcile |
| Outbox backlog growing | Relay falling behind | Inspect broker, relay, and database |
| Consumer lag rising post-rollout | New version slow or failing | Pause rollout/canary and compare by version |

## 14. Testing failures and duplicates

### 14.1. Failure windows to simulate

1. Worker crashes before database writes.
2. Worker crashes after commit but before ack.
3. Ack/offset commit fails or network disconnects.
4. External API succeeds but worker misses response.
5. Visibility timeout/lease expires while task still runs.
6. Two workers process the same event concurrently.
7. Worker receives SIGTERM mid-transaction or mid-dependency call.
8. Consumer rebalances while processing records.
9. Retry queue/DLQ publish succeeds but original message ack fails.
10. Replaying legacy messages after rollout windows end.

### 14.2. Test criteria

- Business state transitions once per idempotency key.
- Zero lost tasks when workers crash prior to commit.
- Redelivery triggers zero out-of-policy duplicate charges, emails, or events.
- Acks/offsets advance only after durable results.
- Retries use delays, jitter, max attempts, and avoid storms.
- Poison messages are isolated and inspectable/replayable.
- Draining workers never ack unfinished tasks.
- Old and new worker versions process backlogs per compatibility contracts.

### 14.3. Race condition testing

Run two consumers receiving the same event ID simultaneously in a test environment. Confirm unique constraints let only one transaction apply the business update; the second sees a duplicate and skips. Repeat with timeouts/rollbacks to ensure no state ends up marked processed without committed business updates.

## 15. Runbook when retries or duplicates spike

### Step 1 – Contain and scope

1. Identify affected queue/topic, consumer version, and onset timestamp.
2. Check redeliveries, retries, DLQ, oldest-message age, and consumer lag.
3. Correlate with recent deploys, configs, or feature flag changes.
4. Inspect dependency latency, timeouts, quotas, and broker connections.

### Step 2 – Prevent amplification

1. Pause promotions or rollouts of new workers.
2. Lower concurrency/prefetch if dependencies are saturated.
3. Disable immediate retries or move to delayed retries.
4. Pause failing consumers if they drive poison-message loops.
5. Keep messages durable; never purge queues just to clear dashboards.

### Step 3 – Protect business state

1. Audit idempotency keys and unique constraints.
2. Reconcile emitted payments, orders, emails, and events.
3. Disable non-idempotent side effects if duplication risk persists.
4. Inspect outbox/inbox tables and transaction states.
5. Quarantine poison messages into the DLQ.

### Step 4 – Recover

1. Patch bugs or roll back workers to compatible versions.
2. Verify schema/event contracts and credentials.
3. Resume consumers at low concurrency.
4. Watch throughput, oldest age, retries, and duplicates.
5. Replay DLQs in batches after verifying idempotency.

### Step 5 – Close out

1. Confirm backlogs return to baseline.
2. Reconcile business effects against processed message counts.
3. Document root cause, failure window, and recovery time.
4. Add missing failure tests, alerts, or guardrails.

## 16. Practice exercise: handling duplicate messages and retries

**Context:** the orders service publishes `order-paid` to a queue. The invoice worker receives the message, creates an invoice, and calls the notification service. The broker can redeliver if the worker crashes before acking.

### Part A – Observing ack timing

1. Send an event with a fixed event ID.
2. Process and commit the invoice.
3. Intentionally crash the worker before acking.
4. Restart the worker and observe redelivery.
5. Document why ack timing opens a duplicate window.

### Part B – Adding idempotency

1. Create a `processed_messages` table with a unique key on consumer + event ID.
2. Insert the dedup record and invoice inside the same transaction.
3. Resend the same event ID multiple times.
4. Send the same event ID to two consumers concurrently.
5. Confirm the invoice is created only once and duplicate messages are acked after detection.

### Part C – Retries and DLQs

1. Simulate transient timeouts from the notification service.
2. Configure exponential backoff, jitter, and max attempts.
3. Simulate an invalid-schema payload.
4. Confirm permanent errors go to the DLQ instead of retrying infinitely.
5. Fix the issue and replay the DLQ with rate limits.

### Part D – Deploying new workers

1. Run worker v1 and v2 concurrently in the lab.
2. Feed a backlog mixing old and new event schemas.
3. Perform a Rolling Update and send SIGTERM while workers are active.
4. Verify workers drain, ack finished tasks, and let unfinished tasks redeliver.
5. Simulate rolling back v2 to v1 and confirm remaining messages/backlogs remain compatible.

**Completion criteria:** learners explain delivery semantics and duplicate windows; place acks after durable commits; implement idempotency/inbox/outbox; classify retries and DLQs; handle visibility timeouts/rebalances; and update workers without losing or duplicating business effects.

## 17. Operational checklist for acks, retries, and duplicates

### Consumers and acknowledgements

- [ ] Ack occurs only after business effects durably commit.
- [ ] Messages are never acked merely upon receipt or buffering in memory.
- [ ] Redelivery and concurrent duplicates are handled.
- [ ] Kafka offsets never commit ahead of unfinished records.
- [ ] Visibility timeouts/leases match processing times with heartbeats where needed.

### Idempotency and transactions

- [ ] Producers generate stable event IDs/idempotency keys.
- [ ] Dedup records enforce unique constraints and persist durably.
- [ ] Inbox/dedup and business updates share the same transaction whenever possible.
- [ ] External side effects use idempotency keys or reconciliation.
- [ ] Outbox/inbox backlogs and retention are monitored.

### Retries and DLQs

- [ ] Transient and permanent errors are classified.
- [ ] Retries use exponential backoff, jitter, max attempts, and budgets.
- [ ] Zero immediate requeue loops exist.
- [ ] Poison messages are quarantined into DLQs.
- [ ] DLQs have owners, alerts, audits, and replay procedures.

### Worker deployments

- [ ] Workers stop taking new messages on SIGTERM.
- [ ] In-flight tasks drain or safely return for broker redelivery.
- [ ] Grace periods are sufficient and do not rely on fixed sleeps.
- [ ] Old and new consumers share schema and backlog compatibility.
- [ ] Canary/Blue-Green deployments have clear routing/partition plans avoiding unintended duplicate consumer groups.
- [ ] Rollbacks preserve events, offsets, and side effects.

### Observability

- [ ] Queue depth, oldest age, consumer lag, and in-flight counts are tracked.
- [ ] Ack/commit, redelivery, retry, DLQ, and duplicate metrics exist.
- [ ] Processing latency, error class, release ID, and consumer version are tracked.
- [ ] Alerts and runbooks exist for retry storms, poison messages, and duplicate business effects.

**Key takeaway:** ack confirms message processing per broker semantics, yet does not make transactions across brokers, databases, and external services atomic. Under at-least-once delivery, redelivery is normal. Ack after durable commits, guard business effects with idempotency/inbox/outbox patterns, cap retries, and deploy worker updates with graceful draining and compatibility for legacy backlogs.
