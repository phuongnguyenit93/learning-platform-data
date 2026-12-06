# Designing Safe Repeat Handling for Tasks with Side Effects

> **Lesson Scope:** Queues & Background Jobs in module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. This lesson guides designing workers that can receive the same message or job multiple times without creating duplicate transactions, data updates, emails, webhooks, or unintended side effects. It focuses on idempotency, deduplication, transaction boundaries, retries, outbox/inbox, concurrency handling, and safe operations during worker rollouts or rollbacks on Kubernetes/cloud platforms.

## 1. Why can a task execute multiple times?

In queue systems, a message being delivered multiple times is normal. Brokers, workers, or networks can fail at various points:

- Worker receives a message, but the process is killed before acknowledging.
- Worker commits to the database, then loses connectivity before sending ACK.
- Broker never receives ACK and redelivers the message after the visibility timeout.
- Consumer times out calling an external service, even though the external service executed the transaction.
- Worker restarts mid-batch.
- Operator replays messages from a dead-letter queue (DLQ).
- Job scheduler restarts a run marked as failed.
- Two workers pick up the same job due to lease expiration or consumer rebalance.
- Producer retries publishing because it did not receive broker confirmation.

Example payment-processing worker:

~~~text
Queue
  |
  v
Worker receives message payment-100
  |
  v
Call Payment Provider -> Capture succeeds
  |
  v
Worker crashes before ACK
  |
  v
Broker redelivers payment-100
  |
  v
New worker calls Capture again
~~~

If redelivery triggers a second capture, the customer may be charged twice even though the producer sent only one valid request.

The problem is not that the broker delivers messages multiple times; the problem is that the handler cannot tolerate repeated execution. Systems must assume the same logical operation can re-run after timeouts, retries, restarts, or replays.

**Idempotency** is the property allowing the same operation to be executed multiple times while producing the same business state as a single execution, within a defined scope and timeframe.

Not all side effects are naturally idempotent. Sending emails, crediting balances, creating shipments, issuing vouchers, and firing webhooks typically produce new effects on every invocation. Workers must add safeguards before executing them.

## 2. Distinguishing delivery, execution, and business operations

A common design mistake is using a message delivery as the identifier for a business action. These concepts are distinct:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Delivery attempt** | One broker delivery of a message to a consumer | Message delivered for the 1st, 2nd, or 3rd time |
| **Execution attempt** | One process run of the handler | Worker restarts and reruns the handler |
| **Logical operation** | Business action intended to occur once per rules | Capture payment for order O-100 |
| **Message ID** | Message identifier in the broker/event envelope | evt-abc |
| **Idempotency key** | Stable key for the logical operation | capture:order-O-100 |
| **Business key** | Identifier of the business entity | orderId, invoiceId, shipmentId |

One logical operation may correspond to multiple messages or delivery attempts. For example, a producer resends a capture command after a publish timeout; the two messages have different Message IDs yet represent the same capture. Deduplicating solely by Message ID still allows double capture.

Conversely, one event may be processed by multiple independent handlers. Avoid using a single global key that blocks an email handler simply because an analytics handler already processed the same event.

Scope idempotency keys to the **business impact boundary**: tenant, operation type, target entity, and logical operation. For example:

~~~text
tenant-42:payment-capture:order-100
tenant-42:invoice-issue:invoice-100
tenant-42:shipment-create:order-100
~~~

Keys must remain stable across retries, restarts, queue redeliveries, and DLQ replays. Never generate a fresh UUID every time a worker starts processing; doing so treats each attempt as a distinct operation.

## 3. How idempotency differs from deduplication

The two mechanisms are often combined, though they are not identical.

**Deduplication** identifies and skips a message or request already seen before. It typically relies on stored message IDs, event IDs, or idempotency keys.

**Idempotency** guarantees that business state after multiple executions of the same logical operation equals the state after one execution. This may be achieved via deduplication, unique constraints, conditional state updates, transactions, or downstream provider idempotency.

Examples:

- Deduplicating message ID prevents delivering the exact same message twice.
- A unique constraint on `order_id + operation_type` prevents creating two capture records for the same order.
- A conditional update transitions a shipment from `CREATED` to `DISPATCHED` once.
- A payment provider accepts the same idempotency key and returns the prior capture result instead of creating a new capture.

In-memory worker deduplication alone is not durable. If a process restarts or runs on another Pod, seen state disappears. Persist markers in durable storage with concurrency constraints.

## 4. Defining properly scoped idempotency keys

### 4.1. Keys must represent business intent

For a capture operation:

- Do not use delivery count.
- Do not use current timestamp.
- Do not use a random UUID generated inside the handler.
- Do not use message ID if producers can create new messages for the same intent.
- Use order ID + capture type + business installment/attempt if an order permits multiple valid captures.

Example:

~~~text
capture:{tenantId}:{orderId}:{captureSequence}
~~~

If an order allows only a single full capture, `captureSequence` can be fixed. If partial/multi-part captures are supported, each installment needs its own sequence or business operation ID.

### 4.2. Tenant and operation scope

Keys must be scoped to avoid collisions across customers or operation types:

| Key | Risk |
| --- | --- |
| `order-100` | Can collide across tenants or operation types |
| `payment:order-100` | Better, but still needs tenant if IDs are not global |
| `tenant-42:payment-capture:order-100` | Clearly scoped to tenant capture |
| `tenant-42:payment-refund:order-100:refund-1` | Distinguishes valid refunds from captures |

If an API supports multiple actions on the same entity, each logical operation needs its own key. Refunds must not share keys with captures; they are semantically distinct operations.

### 4.3. Checking payloads when keys are reused

If the same idempotency key arrives with a different payload, never silently return the old result or execute the new payload. Store a request hash or critical business fields to detect improper key reuse.

Example:

- First call with key K requests capturing 100,000 VND.
- Second call with key K requests capturing 150,000 VND.
- The system must return a conflict or `idempotency-key-reused` error referencing the original operation.

This catches client bugs reusing keys across distinct transactions and aids investigation.

### 4.4. Key retention duration

Do not expire idempotency records too early. Retention must cover:

- Broker redelivery windows.
- Producer/client retry windows.
- DLQ retention and operator replay windows.
- Batch/job rerun intervals.
- External provider idempotency key TTLs.
- Audit and business dispute requirements.

For financial transactions, business records and unique constraints typically persist much longer than temporary dedup caches. A few-minute TTL may fit short HTTP requests, not queued messages replayed days later.

## 5. Designing durable processing state

Workers should not store only a boolean `processed=true` when operations span multiple stages. Use a state model distinguishing in-progress, succeeded, retryable failure, and ambiguous outcome.

Example idempotency operations table:

~~~sql
CREATE TABLE processed_operations (
  tenant_id        VARCHAR(80) NOT NULL,
  operation_type   VARCHAR(80) NOT NULL,
  idempotency_key  VARCHAR(200) NOT NULL,
  request_hash     VARCHAR(128) NOT NULL,
  status           VARCHAR(24) NOT NULL,
  result_reference VARCHAR(200),
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  completed_at     TIMESTAMPTZ,
  PRIMARY KEY (tenant_id, operation_type, idempotency_key)
);
~~~

Possible states include:

| State | Meaning | Handling upon redelivery |
| --- | --- | --- |
| **RECEIVED** | Logical operation recorded | Proceed to claim/orchestrate per state machine |
| **IN_PROGRESS** | A worker is processing | Wait, check lease, or report in-progress |
| **SUCCEEDED** | Side effects and results confirmed | Return stored result; do not re-execute |
| **FAILED_RETRYABLE** | Transient failure, eligible for retry | Retry per policy |
| **FAILED_FINAL** | Permanent/business failure | Do not auto-retry; route to handling |
| **UNKNOWN** | Uncertain whether side effects occurred | Reconcile with target system before retrying |
| **COMPENSATION_REQUIRED** | Requires compensating action | Hand off to controlled compensation workflow |

Never reset an operation from `SUCCEEDED` back to `RECEIVED` just because a message was redelivered. Once completed, workers must return or reuse the stored outcome.

### 5.1. Claiming operations via unique constraints

Avoid "SELECT to check existence, then INSERT if missing" without database constraints. Two workers can both SELECT empty and both INSERT or trigger side effects.

Let primary keys/unique constraints arbitrate:

~~~sql
INSERT INTO processed_operations (
  tenant_id, operation_type, idempotency_key, request_hash, status
)
VALUES (
  :tenant_id, :operation_type, :key, :request_hash, 'IN_PROGRESS'
)
ON CONFLICT DO NOTHING;
~~~

Then read the existing row and act according to its state. If the insert created zero rows, check `request_hash`, `status`, and lease/owner. Never assume conflict implies success.

### 5.2. Transaction boundaries

When side effects live in the same database, combine claiming the idempotency row, updating business state, and saving the result in one transaction:

~~~sql
BEGIN;

INSERT INTO processed_operations (
  tenant_id, operation_type, idempotency_key, request_hash, status
)
VALUES (:tenant, 'mark-order-paid', :key, :hash, 'IN_PROGRESS')
ON CONFLICT DO NOTHING;

-- Application verifies row claim succeeded and payload hash matches.

UPDATE orders
SET payment_status = 'PAID',
    updated_at = now()
WHERE tenant_id = :tenant
  AND order_id = :order_id
  AND payment_status = 'PENDING';

UPDATE processed_operations
SET status = 'SUCCEEDED',
    result_reference = :order_id,
    completed_at = now(),
    updated_at = now()
WHERE tenant_id = :tenant
  AND operation_type = 'mark-order-paid'
  AND idempotency_key = :key;

COMMIT;
~~~

This is illustrative pseudo-SQL; real implementations must verify row counts, handle conflicts, and ensure transactions mark `SUCCEEDED` only when business updates are valid. If the transaction rolls back, both business updates and idempotency state roll back together.

Never set `SUCCEEDED` before corresponding side effects are committed or confirmed.

## 6. Idempotency for database updates

### 6.1. Prefer desired-state transitions over repeated increments

Setting target state is typically easier to make idempotent than incrementing values:

- Safer: set `shipment_status = DISPATCHED` if currently `READY`.
- Risky on retry: increment `inventory_reserved` by 1 each run.
- Safer: set `invoice_status = ISSUED` with a unique `invoice_id`.
- Risky on retry: add 100,000 to a balance without a ledger reference.

State transitions should use conditional predicates and business keys:

~~~sql
UPDATE shipments
SET status = 'DISPATCHED',
    dispatched_at = COALESCE(dispatched_at, now())
WHERE shipment_id = :shipment_id
  AND status = 'READY';
~~~

If zero rows are affected, read the current state to distinguish already `DISPATCHED`, invalid state, or missing shipment. Do not treat every zero-row update as success.

### 6.2. Ledgers for additive/subtractive mutations

For balances or inventory, record each movement with a unique operation ID instead of blindly updating totals without history:

~~~sql
CREATE TABLE inventory_movements (
  operation_id VARCHAR(200) PRIMARY KEY,
  sku          VARCHAR(100) NOT NULL,
  quantity     INTEGER NOT NULL,
  movement_type VARCHAR(24) NOT NULL,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

Workers insert movements keyed by `operation_id`. Retrying the same operation hits the unique constraint and blocks duplicate movements. Balance updates and ledger inserts must share the same transaction, or balances should be derived from the ledger as source of truth.

### 6.3. Unique constraints are the final safeguard

Application checks yield clear error messages, but database unique constraints and transactions provide final arbitration against multi-worker races. Never rely on in-process mutexes across multiple running Pods.

## 7. External side effects and ambiguous timeouts

Standard database transactions cannot span external payment providers, email services, or webhook endpoints. This is the hardest aspect of idempotency.

### 7.1. Timeouts do not prove failure

Example capture flow:

1. Worker sends capture request.
2. Provider receives request and captures successfully.
3. Response is dropped on the network.
4. Worker times out.
5. Worker does not know whether the provider captured funds.

Resending with a new key risks double-charging. Skipping retries risks dropping valid payments if the provider never processed the request.

This is the **UNKNOWN** state. Reconcile using provider references, idempotency keys, or status queries before deciding to retry.

### 7.2. Using provider idempotency keys

When external services support idempotency keys, pass the exact same key on every retry of the logical operation:

~~~text
Local operation key:
  tenant-42:payment-capture:order-100

Provider request:
  Idempotency-Key: tenant-42:payment-capture:order-100
  amount: 125000
  currency: VND
~~~

Verify provider key semantics and TTLs. Some providers retain keys only briefly; retrying after TTL expiration can trigger a second transaction. Align worker retention with provider retention and provide query/reconciliation beyond that window.

### 7.3. When providers lack idempotency

Mitigate risks by:

- Sending unique merchant references and querying before retrying.
- Using an internal adapter/gateway storing operation state.
- Reconciling by transaction reference and amount.
- Marking timeouts as `UNKNOWN` and requiring reconciliation.
- Blocking automated retries when verification is impossible.
- Running compensation/refunds if duplicates are detected.

However, without provider idempotency or reliable lookup APIs, local transactions alone cannot strictly guarantee zero duplicate side effects. State this limitation openly in system designs and operational procedures.

### 7.4. Email, SMS, and webhooks

These side effects also require scoped keys or deduplication:

- Receipt emails: key by order + email type + recipient/version.
- SMS OTPs: key by challenge ID; never reuse the same key for a legitimate fresh OTP issuance.
- Webhooks: stable event IDs with receiver-side deduplication.
- Shipment creation: key by order + shipment sequence.
- Provisioning: stable resource request ID.

Never share one key across all notifications for a user; users legitimately receive multiple distinct notifications.

## 8. Transactional Outbox and Inbox patterns

### 8.1. Dual-write problem between database and broker

Suppose a worker marks an order `PAID` and then publishes `OrderPaid`:

~~~text
DB commit succeeds
       |
       v
Process crashes before publish
       |
       v
Order is PAID with no event emitted
~~~

If publishing runs first and the DB rolls back, consumers receive an event for an uncommitted change. Two separate systems are not inherently atomic together.

### 8.2. Transactional Outbox

Write business state and outbox rows in the same database transaction:

~~~sql
BEGIN;

UPDATE orders
SET payment_status = 'PAID'
WHERE order_id = :order_id
  AND payment_status = 'PENDING';

INSERT INTO outbox_events (
  event_id, aggregate_id, event_type, payload, created_at
)
VALUES (
  :event_id, :order_id, 'OrderPaid', :payload, now()
)
ON CONFLICT (event_id) DO NOTHING;

COMMIT;
~~~

A background publisher reads the outbox and dispatches events to the broker. After broker confirmation, it marks rows published. If the publisher crashes after publishing but before marking, it may republish; hence `event_id` must stay stable and consumers must be idempotent.

Outbox guarantees atomicity between business transactions and publishing intent. It does not guarantee the broker receives only a single copy.

### 8.3. Consumer Inbox

Consumers record processed event IDs inside the same transaction as business updates:

~~~sql
BEGIN;

INSERT INTO inbox_events (consumer_name, event_id, received_at)
VALUES ('billing-worker', :event_id, now())
ON CONFLICT DO NOTHING;

-- Proceed with business updates only if a new inbox row was inserted.
-- If the event already exists, skip side effects and return processed result.

COMMIT;
~~~

Inbox keys must include consumer identity because independent consumers may process the same event for different purposes. Using only a global `event_id` in a shared table lets the first consumer accidentally block others.

### 8.4. Combining Outbox + Inbox

~~~text
Producer transaction:
  Business state + Outbox row
              |
              v
        Outbox publisher
              |
              v
            Broker
              |
              v
           Consumer
              |
              v
  Inbox claim + Business update
       in same transaction
              |
              v
             ACK
~~~

This pattern provides a foundation for safe at-least-once processing. Layer ordering, retries, retention, and monitoring as required by the business.

## 9. Order of ACK, commit, and retry

### 9.1. Commit before ACK

Common sequence:

1. Receive message.
2. Validate schema and business preconditions.
3. Claim idempotency key.
4. Execute side effects or write outbox.
5. Durably commit results.
6. ACK message.

If ACKing before commit, crashes between ACK and persistence lose work permanently since the broker won't redeliver.

If committing before crashing pre-ACK, the broker redelivers; idempotency detects prior completion and skips duplicate side effects.

### 9.2. Ack after confirming external side effects

For payment providers, never ACK merely because a request was sent. Persist operation state and provider references. On response timeout, record `UNKNOWN` and queue for reconciliation rather than declaring hard failure.

### 9.3. Error-based retry policies

| Error class | Examples | Policy |
| --- | --- | --- |
| Transient | Network reset, 429, 503, DB deadlock | Retry with backoff/jitter and cap |
| Permanent | Schema mismatch, missing required field | No auto-retry; DLQ/quarantine |
| Business rejection | Insufficient funds, cancelled order | Record business result; do not retry like infra errors |
| Unknown outcome | Provider timeout post-request | Query/reconcile by operation key before retrying |
| Dependency unavailable | DB/identity/provider outage | Pause or bounded retry; protect dependency |
| Duplicate | Operation already `SUCCEEDED` | Return stored result and ACK |

Never retry permanent validation or business errors on the same schedule as transient network errors. Unbounded retries amplify load and prolong poison messages.

### 9.4. Exponential backoff and jitter

Retry schedules grow delays exponentially with added jitter:

~~~text
delay = min(maxDelay, baseDelay * 2^attempt) + randomJitter
~~~

Example: `baseDelay` 1s, `maxDelay` 5m, max 8 attempts. Tune real values against timeouts, SLAs, rate limits, and dependency recovery rates.

Jitter prevents thousands of workers retrying simultaneously after an outage. Bound total retry duration and use circuit breakers/rate limits to protect downstreams.

## 10. Concurrency and lease expiration

Idempotency must remain safe when two workers handle the same logical operation simultaneously.

### 10.1. Unique constraints and row locks

- Use database unique keys so only one worker claims an operation.
- Use row locks or conditional updates during state transitions.
- Transactions must inspect affected row counts.
- Workers losing the race read persisted state and skip side effects.
- Never rely on in-memory locks across Pods.

### 10.2. Leases and fencing tokens

Long-running jobs can use leases granting temporary ownership. If a worker dies, the lease expires so another worker takes over.

However, lease expiration does not prove the old worker stopped. A paused old worker can wake up and resume side effects. Use monotonically increasing fencing tokens or versions so storage/providers reject stale owners.

Example:

~~~text
Worker A claims operation, fencing token = 41
Worker A pauses, lease expires
Worker B reclaims operation, fencing token = 42
Worker B completes
Worker A wakes up and sends write with token 41
Storage rejects stale token
~~~

If downstreams lack fencing support, protect databases using conditional/versioned updates and logical operation idempotency keys.

### 10.3. Concurrency limits and partitioning

Partitioning messages by aggregate/order business key reduces concurrent collisions. Yet partitioning does not replace unique constraints, because rebalances, retries, and multiple producers still introduce races.

Cap concurrency per dependency so backlog spikes do not exhaust connection pools or quotas.

## 11. DLQs, replay, and retention

DLQs hold unprocessable messages post-retry or items needing investigation. DLQs are not a place to hide errors from sight.

During replay:

- Preserve original logical operation keys and event IDs if replaying the same intent.
- Record replay batch ID and operator identity.
- Inspect current business state before re-running.
- Verify whether the message already triggered side effects.
- Never blindly reset idempotency records.
- Reset/reprocess only under approved repair procedures.
- Monitor duplicate suppression and replay outcomes.

If an operator generates a fresh message for the same operation with a new idempotency key, the system may execute side effects again. Create a new operation ID intentionally only when a genuinely new business action is desired.

Inbox/idempotency retention must span the maximum replay window. If events remain 30 days and can be replayed within 30 days, dedup records should not expire after 24 hours unless another durable ledger prevents duplication.

## 12. Combining idempotency with worker rollouts and rollbacks

During Rolling Updates, old and new worker Pods consume concurrently. During Canaries, new workers handle a subset of partitions/messages. During Blue-Green, two worker pools may coexist or Blue stays warm for rollback.

Verify:

- v1/v2 message schemas remain compatible during overlap.
- Idempotency key formats stay consistent between v1 and v2.
- Both versions share the same operation ledger or dedup store.
- State machines are not interpreted differently across versions.
- New workers do not create side effects old workers cannot reconcile.
- Consumer group/queue ownership avoids unintended dual processing.
- Retry/DLQ policies are versioned and compatible.

For example, if v2 changes keys from `orderId` to `orderId + paymentAttempt` while v1 and v2 run concurrently, the same capture looks like two distinct operations. Changing key formats is a contract change requiring migration or alias mapping prior to rollout.

### 12.1. Worker rollback

If worker v2 fails:

1. Halt scaling v2 or stop new message intake.
2. Let v1 continue processing if payloads/state remain compatible.
3. Keep operation ledgers and inbox records; never delete them to "clean up."
4. Audit messages emitted or processed by v2.
5. Reconcile side effects and `UNKNOWN` states.
6. Roll back images or forward-fix per compatibility matrix.
7. Replay only after confirming logical operations remain incomplete.

Binary rollbacks do not undo sent emails, captured payments, fired webhooks, or committed database rows.

### 12.2. Queue migration

When changing queues/topics or consumer groups:

- Inventory messages remaining in the old queue.
- Choose drain, dual-consume with dedup, or bridge/re-publish.
- Preserve event IDs and idempotency keys.
- Prevent two consumer groups from both executing side effects.
- Monitor offsets, lag, and DLQ.
- Delete the old queue only after drain and retention gates pass.

## 13. Kubernetes example for an idempotent worker

### 13.1. Worker Deployment

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payment-worker
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: payment-worker
  template:
    metadata:
      labels:
        app: payment-worker
        version: v2
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: worker
          image: registry.example.com/payment-worker:v2
          env:
            - name: MAX_CONCURRENCY
              value: "8"
            - name: ACK_AFTER_COMMIT
              value: "true"
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              memory: 1Gi
~~~

Environment variables illustrate application settings. Workers must actually implement ACK-after-commit, handle SIGTERM, stop fetching new messages, and finish/release leases on active work. Kubernetes does not automatically make handlers idempotent.

### 13.2. Graceful shutdown

When a Pod receives SIGTERM:

1. Stop polling new messages.
2. Complete in-flight messages within the grace period.
3. Commit results and ACK upon success.
4. If unable to finish, do not ACK; let the broker redeliver after visibility/lease expiry.
5. Close connections and release locks/leases.
6. Never mark `SUCCEEDED` if external side effects remain unconfirmed.

If maximum processing duration exceeds `terminationGracePeriodSeconds`, implement checkpoints or visibility/lease renewal. Otherwise new Pods may reclaim messages while old Pods are still running.

### 13.3. One-off Jobs

With Kubernetes Jobs, `completions=1` does not guarantee code runs once across all failure modes. Pods can recreate after errors, nodes lose connectivity, or completion fails to record as expected. Jobs with side effects still need idempotency keys, checkpoints, and unique constraints.

## 14. Observing and operating idempotency

You cannot verify idempotency merely by seeing workers Running. Monitor telemetry by logical operation and side effect.

| Metric/log | Meaning | Signal to investigate |
| --- | --- | --- |
| `delivery_attempt_count` | Message delivery attempts | Abnormal spikes |
| `duplicate_suppressed_total` | Suppressed repeat deliveries | Sudden spikes or suspicious zero values |
| `idempotency_conflict_total` | Key exists or payload hash mismatch | Bad key reuse or producer bugs |
| `operation_unknown_total` | Unconfirmed side effects | Requires reconciliation |
| `operation_in_progress_age` | Time stuck in `IN_PROGRESS` | Dead workers, lease or lock bugs |
| `provider_duplicate_reference` | Provider returned existing reference | Retries deduplicated downstream |
| `retry_count` / `retry_delay` | Retry behavior | Retry storms or dependency outages |
| `dlq_depth` | Messages needing manual review | Poison messages or schema mismatches |
| `outbox_pending_age` | Unpublished events | Publisher lag or broker outages |
| `inbox_dedup_rate` | Previously processed events | Redeliveries/replays |
| `business_reconciliation_mismatch` | Business data discrepancies | Duplicated or dropped side effects/transactions |

Logs should include masked operation keys if sensitive, event IDs, message IDs, attempt counts, worker versions, state transitions, and provider references. Never log raw payment tokens or secrets.

### 14.1. Alerts on business invariants

Do not alert on queue lag alone. Examples:

- One order has more than one successful capture.
- One shipment has multiple creation commands.
- One invoice has multiple invoice numbers for one logical operation.
- One event ID triggers multiple business updates in the same consumer.
- Operations remain `IN_PROGRESS` too long.
- `UNKNOWN` rates spike after provider timeouts.
- Idempotency keys are reused with differing request hashes.

These alerts catch duplicate side effects before users report them.

### 14.2. Periodic reconciliation

For critical side effects, run reconciliation jobs comparing:

- Local operation ledger vs. provider transactions.
- Order state vs. payment captures/refunds.
- Outbox events vs. broker/consumer state.
- Shipment records vs. carrier references.
- Email/webhook delivery references vs. intent records.

Reconciliation must be idempotent and audited; never auto-correct mismatches before distinguishing duplicates, pending items, and unknowns.

## 15. Runbook when duplicate tasks are suspected

### Step 1 — Containment

- Pause offending producers or consumers if duplicates persist.
- Lower concurrency or pause queues per runbook.
- Never delete idempotency/inbox records.
- Preserve messages, logs, and provider references for analysis.
- If needed, block new side effects while permitting reconciliation.

### Step 2 — Identify the logical operation

- Retrieve event ID, message ID, and idempotency key.
- Identify tenant, operation type, and business entity.
- Inspect delivery/execution attempts.
- Identify worker version, region, and consumer group.

### Step 3 — Reconcile state

- Read operation ledger and business records.
- Query providers by idempotency key/reference.
- Inspect outbox/inbox tables and queues/DLQs.
- Distinguish `SUCCEEDED`, `FAILED_FINAL`, `RETRYABLE`, and `UNKNOWN`.
- Verify whether payload hashes were misused across keys.

### Step 4 — Choose action

| State | Action |
| --- | --- |
| Already `SUCCEEDED` | Return stored result, ACK duplicate |
| Not started | Retry per policy once dependencies recover |
| `IN_PROGRESS` with valid lease | Do not run concurrently; wait or monitor owner |
| `IN_PROGRESS` with expired lease | Reclaim with fencing/conditional update |
| `UNKNOWN` at provider | Query/reconcile before retrying |
| `FAILED_FINAL` | DLQ/quarantine and handle via business flow |
| Duplicate side effect already occurred | Halt further emission; compensate/refund via owner |

### Step 5 — Recover and verify

- Fix key generation or transaction boundaries.
- Test redelivery, crash-after-commit, and concurrent delivery.
- Replay in controlled batches with original keys.
- Reconcile business invariants.
- Re-enable consumers/producers incrementally.
- Monitor duplicate suppression, `UNKNOWN`, retries, and DLQs.
- Record incident timeline and decisions.

## 16. Practice exercise: redelivery-safe payment worker

### Objectives

- Build a worker tolerant of receiving the same message multiple times.
- Prevent duplicate captures using idempotency keys and unique constraints.
- Simulate crashes after commit but before ACK.
- Simulate ambiguous provider timeouts.
- Test two workers racing concurrently.
- Process DLQ replays without creating new side effects.

### Lab prerequisites

- Kubernetes cluster or local queue sandbox.
- Message broker supporting redelivery/visibility timeouts.
- PostgreSQL sandbox with `orders`, `processed_operations`, and outbox/inbox tables.
- Simulated payment provider supporting idempotency keys or reference lookup APIs.
- Worker v1/v2 and dashboards/logs by operation key.
- Never send real payments or use real card data.

### Lab A — Duplicate delivery

1. Publish a capture message with a fixed operation key.
2. Worker claims the key, calls the sandbox provider, and saves the provider reference.
3. Intentionally skip ACKing so the broker redelivers.
4. Worker receives the same message again and inspects operation state.
5. Verify the provider creates no second capture and the worker returns the stored result.
6. Record delivery attempts and `duplicate_suppressed_total`.

### Lab B — Crash after commit, before ACK

1. Let the worker update business state and `processed_operations` inside a transaction.
2. Kill the process right after COMMIT before ACK.
3. Wait for broker redelivery.
4. Confirm the new worker reads `SUCCEEDED` and skips repeating side effects.
5. Verify the order/payment ledger contains only one successful operation.

### Lab C — Competing workers

1. Send two copies of the same logical operation nearly simultaneously.
2. Let two workers race to claim the idempotency key.
3. Verify unique constraints grant ownership to only one worker.
4. Confirm the other worker does not call the provider again.
5. Reuse the same key with a different amount and verify payload hash mismatch is rejected.

### Lab D — Provider timeout and UNKNOWN

1. Configure the sandbox provider to capture funds while dropping the response.
2. Worker records `UNKNOWN` or pending reconciliation.
3. Verify the worker does not retry with a new key.
4. Query the provider using key/reference.
5. Update operation to `SUCCEEDED` if the provider confirms capture.
6. If the provider confirms it was never processed, retry with the exact same key per policy.

### Lab E — DLQ replay

1. Send a message with an invalid schema so it lands in the DLQ.
2. Fix the root cause and create an audited replay batch.
3. Preserve the original logical operation key/event ID when representing the same operation.
4. Replay an already-`SUCCEEDED` message and verify deduplication.
5. Replay an unprocessed message and verify side effects happen once.

### Lab log

| Scenario | Deliveries | Operation state | Provider calls | Business effects | Outcome |
| --- | ---: | --- | ---: | ---: | --- |
| First delivery | 1 | `SUCCEEDED` | 1 | 1 | PASS |
| Redelivery | 2 | `SUCCEEDED` | 0 additional | 0 additional | Duplicate suppressed |
| Crash after commit | 2+ | `SUCCEEDED` | 0 additional | 0 additional | PASS |
| Concurrent workers | 2 | Single owner | 1 | 1 | PASS |
| Timeout ambiguous | 1 | `UNKNOWN` | No blind retry | Inconclusive | Reconcile |
| Provider confirms success | Retry/reconcile | `SUCCEEDED` | No new capture | 1 | PASS |
| DLQ replay | By batch | Per ledger | No repeat | No repeat | PASS |

Call counts and outcomes reflect target lab expectations. During the lab, record operation keys, event IDs, provider references, timestamps, worker versions, and before/after states.

## 17. Common mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Generating a fresh idempotency key on each retry | Each attempt looks like a new operation | Generate keys at producers or from stable business operations |
| Deduplicating only by message ID | Producers emitting new messages for the same intent still duplicate side effects | Use logical operation keys and business constraints |
| Storing processed flags only in memory | Restarts/scale-out erase tracking | Persist durably in databases/ledgers |
| ACKing before commit | Crashes can lose tasks | Durably commit before ACK |
| Committing without handling redelivery | Side effects repeat | Read operation state and return stored results |
| Retrying provider timeouts with new keys | Double captures/commands | Keep the same key and query `UNKNOWN` status |
| SELECT then INSERT without unique constraints | Two workers claim simultaneously | Enforce unique constraints and transactions |
| Dedup TTL too short | Late replays repeat side effects | Align retention with queue/DLQ/provider windows |
| Lease expires while old worker keeps running | Concurrent dual owners | Use fencing tokens or conditional writes |
| Sharing one key across distinct operation types | Valid refunds/captures or notifications blocked erroneously | Scope by tenant, operation, and business key |
| Marking `SUCCEEDED` before side effects | Retried messages get skipped while incomplete | Fix state machines and transaction boundaries |
| Treating DLQs as error trash cans | Unfixed messages cause duplicates on replay | Quarantine, audit, repair, and replay safely |
| Unversioned message contracts | Old/new workers parse payloads inconsistently | Enforce schema compatibility and mixed-version tests |
| Assuming Job `completions=1` means exactly-once | Pod retries can repeat side effects | Enforce idempotency at the business layer |

## 18. Self-check questions

1. Why is broker redelivery normal under at-least-once semantics?
2. Distinguish message ID, delivery attempt, and idempotency key.
3. Why must reusing an idempotency key with a different payload be rejected?
4. If a worker commits to the database and crashes before ACK, what happens upon redelivery?
5. Why is SELECT followed by INSERT insufficient to guard two concurrent workers?
6. Why must a timeout calling a payment provider sometimes be treated as `UNKNOWN`?
7. What problem does Transactional Outbox solve, and what does it not solve?
8. Why do consumers need Inbox records inside the same transaction as business updates?
9. When are fencing tokens needed in addition to leases?
10. Which windows should dictate idempotency record retention?
11. Why does rolling back worker v2 not undo already-sent emails or payments?
12. What must be verified before replaying a message from a DLQ?

**Reference answers:** (1) ACKs can be lost post-processing or workers can crash, prompting broker redelivery; (2) message ID identifies the envelope, delivery attempt tracks each delivery, idempotency key identifies the logical operation; (3) prevents reusing keys for different actions or amounts; (4) broker redelivers, worker reads `SUCCEEDED` and skips repeating side effects; (5) two transactions can both read absence—unique constraints arbitrate races; (6) the provider may have executed the side effect while the response dropped; (7) Outbox atomically saves business state and publish intent, though publishers can still double-publish; (8) so dedup markers and business updates commit atomically; (9) when paused old workers can wake up after lease expiry and continue writing; (10) broker redelivery, producer retry, DLQ replay, batch/job retry, provider key TTL, and audit policies; (11) external side effects have independent lifecycles and require compensation where appropriate; (12) logical operation state, provider reference, key, payload, prior side effects, schema, and owner approval.

---

**Operational principle:** design workers assuming the same logical operation can be delivered and executed multiple times. Use stable idempotency keys, persist durable state, enforce unique constraints/transactions, reuse identical keys on retries, and reconcile `UNKNOWN` states before re-calling external services. ACK only after results are durably saved; retain dedup records long enough for redeliveries and replays; and test crashes, concurrency, and rollbacks before deploying workers to production.
