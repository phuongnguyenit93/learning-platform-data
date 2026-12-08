# Simulating Disconnects, Retries, Duplicate Messages, and Recovery

A distributed system can fail even when every individual component operates strictly as designed. A client sends a request and receives no response; an API writes data and the connection drops; a message broker redelivers a message after missing an acknowledgment; a worker updates the database and stops right before acknowledging the message. Once the system recovers, the exact same business intent can appear multiple times across different layers.

This lab builds a small order-processing pipeline to simulate those situations. Learners deliberately inject disconnects in a test environment, observe timeouts and retries, produce duplicate messages, stop workers at different points, and then recover and verify data consistency. The goal is to understand how mechanisms across the client, API, database, message queue, and worker coordinate to keep business outcomes consistent.

Within the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, this lesson connects networking, application protocols, durable storage, synchronization, and distributed systems. Instead of treating an API call as a single isolated action, we trace a request's full lifecycle across multiple components and failure points.

## Learning Objectives

After completing this lab, learners will be able to:

- Describe a request's flow through client, API, database, outbox, message broker, and worker.
- Distinguish a failure before the server receives a request from a failure after business state commits.
- Reuse the same idempotency key when retrying a business intent.
- Explain why a message queue can deliver the same message multiple times.
- Design an inbox/deduplication table to handle duplicate messages safely.
- Simulate workers stopping before commit and after commit yet before acknowledgment.
- Apply exponential backoff, jitter, timeouts, and deadlines.
- Verify business invariants after failures and recovery.
- Read logs, metrics, and data state to determine whether an operation completed.
- Evaluate outcomes by correctness, recoverability, and recovery duration.

## 1. Practice Scenario

We build a simplified order placement service. A client sends a request to create an order; the API saves the order to the database and emits an event for a worker to process. The worker updates inventory and order status. A mock payment provider can be called to illustrate external side effects outside the local database transaction.

### 1.1. Component flow

~~~text
+--------+       HTTP        +-------------+
| Client | ----------------> | Order API   |
+--------+                   +-------------+
                                  |
                                  | DB transaction
                                  v
                         +---------------------+
                         | Database            |
                         | - orders            |
                         | - idempotency_keys  |
                         | - outbox            |
                         +---------------------+
                                  |
                                  | Outbox publisher
                                  v
                         +---------------------+
                         | Message broker     |
                         | order-created      |
                         +---------------------+
                                  |
                                  | At-least-once delivery
                                  v
                         +---------------------+
                         | Order worker       |
                         +---------------------+
                                  |
                                  | DB transaction
                                  v
                         +---------------------+
                         | Database            |
                         | - inbox             |
                         | - inventory         |
                         | - order status      |
                         +---------------------+
                                  |
                                  | Idempotent operation
                                  v
                         +---------------------+
                         | Mock payment API   |
                         +---------------------+
~~~

The diagram depicts a reference architecture. Production implementations may use multiple databases, multiple queues, or separate services. In this lab, start with one test database and one test broker so transactions and failure points are easy to observe.

### 1.2. Business requirements

A client creates an order with customer ID, item, quantity, and amount. The system must guarantee:

- One order-creation intent creates only one business order.
- An `order-created` event can be delivered multiple times without decrementing inventory multiple times.
- A simulated payment operation must not charge multiple times for the same payment operation.
- If a component becomes temporarily unavailable, incomplete work must be able to resume after recovery.
- Order status must reflect the actual outcome of processing steps.

### 1.3. Invariants to protect

Before injecting faults, write down what must always remain true:

1. Each `(customer scope, idempotency key)` pair binds to at most one valid request payload.
2. The same order-creation intent never creates two distinct order IDs.
3. One event ID modifies inventory at most once.
4. One payment operation ID creates at most one charge in the mock provider.
5. A message is acknowledged only after its processing outcome is durable or recorded as a duplicate.
6. Unpublished outbox records remain eligible for the publisher to retry.
7. Failing messages must never silently vanish; they must be retried, moved to a dead-letter queue, or recorded per policy.
8. After recovery, data state must satisfy all defined business relationships.

These invariants serve as the evaluation criteria. An API returning HTTP 200 or a worker logging "success" is insufficient to prove the entire pipeline is correct.

## 2. Setting Up the Test Environment

Use an isolated local or staging environment with synthetic data. Never drop connections, kill processes, or delete data on production systems for this lab.

Equivalent components may be used:

- A client script or tool sending HTTP requests.
- An API server creating orders.
- A relational database or database supporting transactions.
- A message broker supporting acknowledgments and redelivery.
- A worker processing events.
- A mock payment provider storing operation IDs.
- A proxy or fault-injection tool to inject latency, drop connections, and abort responses.

Nothing depends on one specific product. What matters is controlling failure timing and inspecting state after each attempt.

### 2.1. Reference data schema

The tables below illustrate what data must be stored. Exact syntax depends on the database engine.

~~~sql
CREATE TABLE orders (
    order_id       VARCHAR(64) PRIMARY KEY,
    customer_id    VARCHAR(64) NOT NULL,
    status         VARCHAR(32) NOT NULL,
    amount         BIGINT NOT NULL,
    created_at     TIMESTAMP NOT NULL
);

CREATE TABLE idempotency_keys (
    scope          VARCHAR(128) NOT NULL,
    request_key    VARCHAR(128) NOT NULL,
    request_hash   VARCHAR(128) NOT NULL,
    status         VARCHAR(32) NOT NULL,
    response_data  TEXT,
    created_at     TIMESTAMP NOT NULL,
    expires_at     TIMESTAMP,
    PRIMARY KEY (scope, request_key)
);

CREATE TABLE outbox (
    event_id       VARCHAR(64) PRIMARY KEY,
    aggregate_id   VARCHAR(64) NOT NULL,
    event_type     VARCHAR(64) NOT NULL,
    payload        TEXT NOT NULL,
    status         VARCHAR(32) NOT NULL,
    created_at     TIMESTAMP NOT NULL,
    published_at   TIMESTAMP
);

CREATE TABLE inbox (
    consumer_name  VARCHAR(128) NOT NULL,
    event_id       VARCHAR(64) NOT NULL,
    processed_at   TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Inventory and mock payment tables can be added to track stock levels and payment operation counts. Use appropriate monetary data types—such as integers in minor currency units—instead of floating-point numbers.

### 2.2. Sample order creation request

The client sends a request with a stable key for its order intent:

~~~http
POST /orders HTTP/1.1
Host: orders.local
Content-Type: application/json
Idempotency-Key: order-intent-7f83c1

{
  "customer_id": "customer-42",
  "item_id": "item-900",
  "quantity": 2,
  "amount": 250000
}
~~~

If the client times out, it must resend the exact same key and payload for that same order intent. If the user genuinely places a new order, the client generates a new key.

### 2.3. API idempotency contract

In this lab, enforce the following contract:

| Case | Expected API behavior |
|---|---|
| Key does not exist, valid payload | Create one order, save result and outbox event |
| Same key, same payload, already completed | Return saved order/result |
| Same key, different payload | Return conflict error, e.g., 409 |
| Same key, initial request still in flight | Return in-progress status or let client poll operation |
| Database did not commit | Never report success; client may retry with same key |
| Committed yet response lost | Retrying same key retrieves committed result |

Keys must be clearly scoped, such as tenant or customer combined with endpoint. Key retention must exceed the window during which clients, gateways, or queues may resend requests.

## 3. Designing a Safe Processing Flow

### 3.1. API writes order and outbox in the same transaction

Upon receiving a valid request, the API executes one transaction:

1. Insert or claim the idempotency key record.
2. If the key already exists, check the request hash and act per saved status.
3. If the key is new, create the order.
4. Insert an `order-created` event into `outbox`.
5. Save the response or order ID into the idempotency record.
6. Commit the transaction.

Writing the order and outbox in the same transaction avoids the situation where an order exists yet no durable event record exists to emit.

~~~text
BEGIN
  Insert idempotency record
  Insert order
  Insert outbox event
  Save response/order ID
COMMIT
~~~

If the transaction rolls back, neither order nor outbox event is considered created. The client can retry with the same key.

If the database commits yet the API stops before returning the response, a retry looks up the idempotency record and returns the original order ID.

### 3.2. Outbox publisher

A publisher process reads unsent outbox events and publishes them to the broker.

Typical sequence:

1. Claim a batch of pending events using a lease or suitable locking mechanism.
2. Publish events to the broker.
3. Wait for broker acknowledgment matching the configured durability level.
4. Mark events as published in the database.

There is a critical failure window: the broker receives the event, yet the publisher stops before marking the outbox record published. Upon restart, the publisher may send the event again.

This is standard at-least-once delivery behavior. Never assume a publisher can always know for certain whether a publish reached the broker if an acknowledgment is lost. Consumers need deduplication mechanisms.

### 3.3. Worker and inbox

The worker receives events and performs business updates. The inbox record is written in the same transaction as internal state changes.

~~~text
BEGIN
  Insert (consumer_name, event_id) into inbox
  If key already exists:
      COMMIT
      Return DUPLICATE

  Update inventory
  Update order status
COMMIT

Acknowledge message
~~~

A unique constraint on `(consumer_name, event_id)` ensures only one processing attempt can apply internal side effects. If the transaction fails, both the inbox insert and inventory update roll back together. When redelivered, the worker can process cleanly from the start.

If the transaction commits yet the worker stops before acknowledging, the broker may redeliver the message. On the next attempt, the inbox detects the already-processed event ID and the worker acknowledges the message without decrementing inventory again.

### 3.4. External side effects

Never assume a database transaction can roll back a call already sent to a payment provider or email service. If a worker calls an external system and then the database transaction fails, the two systems can diverge.

In this lab, the mock payment API supports idempotency by payment operation ID. The worker reuses the exact same operation ID across all retries. The provider saves the first result and returns it on duplicate calls.

If an external system lacks idempotency support, a reconciliation workflow is required: query transaction status, attach unique reference IDs, and handle uncertain states. Never generate a new operation ID merely because a client or worker timed out.

## 4. Establishing a Baseline Before Injecting Faults

Before simulating faults, run a normal transaction and record the state.

### Step 1: Initialize data

Create an item with initial stock 10. Create a test customer and mock payment account. Clear previous test data or use fresh IDs per trial to avoid confusion.

### Step 2: Send order creation request

Send `POST /orders` with key `order-intent-A` and payload `quantity` equal to 2. Save:

- HTTP status and response body.
- Idempotency key.
- Order ID.
- Event ID.
- Request start and end timestamps.

### Step 3: Observe asynchronous processing

Wait for the worker to receive the event and finish. Verify:

- Exactly one order exists.
- Order transitioned to the expected status.
- Inventory decreased from 10 to 8.
- Inbox holds one corresponding event ID.
- Outbox event is marked published.
- Mock provider has at most one successful payment operation.

### Step 4: Record baseline

Record row counts and statuses. These values serve as the baseline to compare against after fault injection.

| Component | Expected state after normal flow |
|---|---|
| `orders` | 1 order for `order-intent-A` |
| `idempotency_keys` | 1 completed key bound to order ID |
| `outbox` | 1 published event |
| `inbox` | 1 processed event |
| `inventory` | 10 - 2 = 8 |
| mock payment | At most 1 charge for operation ID |

## 5. Simulating Network Failures at Different Points

A timeout does not tell you whether the server executed the business logic. Therefore, inject faults at distinct points along the pipeline and observe outcomes.

### 5.1. Scenario A: request lost before reaching API

**How to simulate:** use a proxy or firewall in the test environment to drop the connection before the request is forwarded to the API.

**Observations:**

- Client receives a connection error or timeout.
- API has no log of processing the request.
- Database has no order or idempotency record for that key.

**Action:** client retries with the same idempotency key and payload.

**Expected result:** API processes the fresh request and creates exactly one order.

This scenario shows why retries can be necessary to complete a request when the initial attempt never reached the server.

### 5.2. Scenario B: API commits yet response is lost

**How to simulate:** configure the proxy to drop the API response after the database transaction commits. Alternatively, add a fault-injection hook after commit and before sending the response.

**Observations:**

- Client times out.
- Database already contains the order and idempotency record.
- Outbox event has been created.
- Client does not know the outcome.

**Action:** retry with the same key and same payload.

**Expected result:** API replays the saved response, keeps the original order ID, and creates no new order.

This scenario proves the value of idempotency keys. If a retry used a new key, the API would interpret it as a new intent and create a duplicate order.

### 5.3. Scenario C: connection dropped mid-API processing

**How to simulate:** delay the database or sever the API-to-database connection while the transaction is in flight.

**Observations:** the API may roll back, commit, or leave the outcome ambiguous to the client depending on exact failure timing.

**Action:** never infer from a timeout that the transaction definitely rolled back. Once the database recovers, inspect the idempotency record and order. Retry with the same key.

**Expected result:** if the transaction committed, the API returns the old result; if it rolled back, the API can execute it cleanly. Never two orders for the same intent.

### 5.4. Scenario D: broker temporarily unavailable

**How to simulate:** stop the broker or block publisher-to-broker connectivity temporarily.

**Observations:**

- Order is committed in the database.
- Outbox event stays in pending or retryable state.
- Worker has not yet received the event.
- Order status may be `ACCEPTED` or `PENDING_PROCESSING`.

**Action:** restore the broker and let the publisher resume dispatching outbox events.

**Expected result:** the event is eventually published and processed by the worker. No client order resubmission is needed.

### 5.5. Scenario E: broker receives event yet publisher stops before marking outbox

**How to simulate:** publisher dispatches the event successfully, then stops right before updating the outbox status.

**Observations:** broker already holds the message while the database still shows outbox pending.

**Action:** restart the publisher. It may dispatch the same event ID again.

**Expected result:** the broker may deliver two message copies, yet the worker applies business mutations only once thanks to inbox deduplication.

### 5.6. Scenario F: worker stops before commit

**How to simulate:** stop the worker after starting the transaction yet before commit.

**Observations:** transaction rolls back on connection close or transaction timeout. Inbox insert and inventory update do not commit.

**Action:** restart the worker and let the broker redeliver the message.

**Expected result:** worker processes the message and decrements inventory exactly once.

### 5.7. Scenario G: worker commits yet stops before acknowledgment

**How to simulate:** stop the worker after the database commit succeeds yet before sending ACK to the broker.

**Observations:**

- Inbox contains the event ID.
- Inventory has decremented.
- Order status is updated.
- Broker never received acknowledgment, so the message can be redelivered.

**Action:** restart the worker and let the broker redeliver the message.

**Expected result:** worker sees the event ID already exists in `inbox`, skips repeating the inventory update, and ACKs the message.

This is a crucial test to verify that deduplication and business updates live in the same transaction.

## 6. Fault Injection Summary Table

| Scenario | Fault point | Possible intermediate state | Recovery action | What to verify |
|---|---|---|---|---|
| A. Request lost | Before API | No order yet | Retry same key | Only one order created |
| B. Response lost | After DB commit | Order exists | Retry same key | Original order ID returned |
| C. DB interrupted | Mid-transaction | Commit or rollback depending on timing | Check key then retry | No duplicate order |
| D. Broker down | Before publish | Outbox pending | Restart broker/publisher | Event published after recovery |
| E. Publisher stops | After publish, before mark | Message in broker, outbox still pending | Publisher resends | Consumer applies effect once |
| F. Worker stops | Before DB commit | Transaction rolls back | Broker redelivery | Safe to reprocess |
| G. Worker stops | After DB commit, before ACK | DB updated, message un-ACKed | Broker redelivery | Inbox blocks duplicate side effects |

Not every failure produces the same state. The core takeaway of this lab is inspecting data and logs to determine what committed, what remains pending, and what needs retrying.

## 7. Retrying with Backoff, Jitter, and Deadlines

Clients and internal components must never retry continuously in tight loops. Aggressive retries can prevent an overloaded service from recovering.

An illustrative policy:

- Per-attempt timeout: 3 seconds.
- Maximum retries: 4.
- Base backoff: 0.5 seconds.
- Exponential backoff growth.
- Randomized jitter.
- Overall deadline: 20 seconds.
- Retry only transient errors and operations known safe to retry.

Capped backoff formula:

\[
d_n = \min(d_{\max}, d_0 \times 2^n)
\]

Full jitter selects a randomized wait duration:

\[
d_n = \operatorname{random}(0, \min(d_{\max}, d_0 \times 2^n))
\]

Pseudocode:

~~~text
attempt = 0
deadline = now + total_timeout

while attempt <= max_retries:
    remaining = deadline - now
    if remaining <= 0:
        return TIMEOUT_UNKNOWN

    result = send_request(
        same_idempotency_key,
        same_payload,
        timeout = min(per_attempt_timeout, remaining)
    )

    if result is success:
        return result

    if result is permanent_error:
        return result

    if operation_is_not_retry_safe:
        return UNKNOWN_RESULT_NEEDS_RECONCILIATION

    if attempt == max_retries:
        break

    wait = full_jitter(backoff(attempt))
    if now + wait >= deadline:
        break

    sleep(wait)
    attempt = attempt + 1

return RETRIES_EXHAUSTED
~~~

Key points:

- The same business intent must reuse the same idempotency key.
- Never repeatedly retry validation or authorization errors.
- A timeout after sending a request yields an uncertain outcome.
- Once retry budget is exhausted, return a reconcilable state rather than minting a new key.
- If the server returns `Retry-After`, the client should honor it within deadline bounds.
- Clients, gateways, and services must coordinate to avoid multiplying retry attempts.

## 8. Checking State After Recovery

After each failure scenario, do not merely verify whether services came back up. Check business invariants and cross-table relationships.

### 8.1. Query order state

~~~sql
SELECT order_id, customer_id, status, amount
FROM orders
WHERE customer_id = 'customer-42';
~~~

For the same order-creation intent, there should be only one order ID.

### 8.2. Check idempotency record

~~~sql
SELECT scope, request_key, request_hash, status, response_data
FROM idempotency_keys
WHERE request_key = 'order-intent-A';
~~~

The record must bind to the created order ID. Same key with a differing payload must be detected as a conflict.

### 8.3. Check outbox

~~~sql
SELECT event_id, event_type, status, created_at, published_at
FROM outbox
WHERE aggregate_id = '<order-id>';
~~~

If the broker was temporarily down, the event may remain pending. After recovery, the publisher must finish sending it. If the publisher sent without marking, the same event ID may be resent.

### 8.4. Check inbox

~~~sql
SELECT consumer_name, event_id, processed_at
FROM inbox
WHERE event_id = '<event-id>';
~~~

A successfully processed event has a single inbox row under the consumer-and-event unique key. The broker may deliver the message more than once, yet internal effects must apply only once.

### 8.5. Check inventory and payment

For an item with initial stock 10 and an order of quantity 2:

\[
\text{Expected inventory} = 10 - 2 = 8
\]

Inventory must be 8 after all retries and redeliveries of that event. The mock payment provider must also have at most one charge for the same payment operation ID.

If the system supports cancellation or refunds, account for subsequent state transitions. A refund is a brand-new operation with its own operation ID, not a retry of the original charge.

## 9. Observing the System During Testing

To understand what happened, components must emit correlated logs. A reference log schema:

| Field | Meaning |
|---|---|
| `request_id` | Identifies a single HTTP call |
| `idempotency_key` | Identifies the business intent |
| `order_id` | Created resource |
| `event_id` | Identifies event in outbox/broker |
| `delivery_attempt` | Broker delivery count for message |
| `consumer_name` | Worker processing message |
| `payment_operation_id` | Identifies payment operation |
| `trace_id` | Links spans across services |
| `status` | Outcome of each step |
| `duration_ms` | Execution duration |
| `error_class` | Error category, e.g., timeout or connection reset |

Never log tokens, passwords, card details, or unnecessary personal data. Idempotency keys may appear in logs for tracing, subject to access control and retention policies.

### 9.1. Useful metrics

Track these indicators:

- Timed-out requests and error rates per endpoint.
- Retry counts at client and service layers.
- Duplicate requests matched by idempotency key.
- Pending outbox events and age of oldest pending event.
- Latency from outbox creation to publish.
- Message redelivery counts.
- Events flagged as duplicates by inbox.
- Queue depth and age of oldest message.
- Messages moved to dead-letter queues.
- Worker processing duration.
- Rolled-back transaction counts.
- Payment operations queried or reconciled.

A metric such as rising duplicates is not automatically an error if the system is recovering from a publisher restart. What matters is that duplicates do not re-apply business state changes.

### 9.2. Tracing one intent across multiple attempts

One order intent can have multiple request IDs due to client retries, yet must retain the same idempotency key and bind to a single order ID.

~~~text
trace: T-100
  request R-1  -> timeout
  request R-2  -> response replayed
  order O-900  -> created once
  event E-700  -> published twice
  worker W-1   -> committed
  worker W-2   -> duplicate detected
  inventory    -> decremented once
~~~

Traces separate how many times messages were transmitted from how many times business effects executed.

## 10. Dead-Letter Queues and Unprocessable Messages

Not every message will succeed after a few retries. A message with an invalid payload, missing referenced resource, or business constraint violation can fail forever.

A **Dead-Letter Queue (DLQ)** holds messages that exceeded retry policies or were flagged as unprocessable automatically. DLQs require an operational procedure:

1. Record failure reason and attempt count.
2. Preserve event ID and tracing metadata.
3. Classify transient errors vs. data errors.
4. Fix the root cause or data through a controlled workflow.
5. Decide whether to replay, skip, or handle manually.
6. Monitor outcomes after replay.

Never blindly replay an entire DLQ without inspection. If a business bug remains unfixed, messages will keep failing; if external side effects occurred before acknowledgment was lost, replay must rely on inbox and idempotency to avoid duplication.

## 11. Recovering When Databases or Workers Restart

### 11.1. Database recovery

After a database restarts:

- Check recovery status and transaction consistency.
- Verify committed vs. rolled-back transactions.
- Verify connections from API, publisher, and workers.
- Confirm idempotency, outbox, and inbox records survived.
- Re-open write traffic only once the database is ready for writes.

Databases can recover committed transactions from durable logs. However, outcomes depend on durability configuration, storage type, and backup policies. Never treat every database restart as proof that data is durably persisted.

### 11.2. Worker restart

Workers must be able to resume from unacknowledged messages or queued messages. When receiving an already-processed message, inbox deduplication prevents repeating side effects.

Workers also need to handle in-flight states. If an operation record shows `IN_PROGRESS`, the system must determine whether it is still running, already finished externally, or requires reconciliation before retrying.

### 11.3. Publisher restart

The publisher scans outbox entries still pending or with expired leases. An already-published yet unmarked event may be resent. This is why event IDs must remain stable and consumers must deduplicate.

Do not delete outbox records immediately after the first publish if investigation or reconciliation capabilities are needed. Retention policies must balance storage, auditing, and replayability.

## 12. Sequential Lab Execution Plan

Run the following steps in local/staging. Each trial should use fresh IDs or reset data to a known clean state.

### Phase 1: Baseline

- Start API, database, broker, publisher, worker, and mock provider.
- Create an item with stock 10.
- Send an order creation request with a unique key.
- Wait for the worker to finish.
- Record order ID, event ID, payment operation ID, and inventory.
- Verify initial invariants.

### Phase 2: Client-side retries

- Drop the request before the API receives it.
- Observe the timeout.
- Retry with the same key and payload.
- Verify only one order exists.

Next, drop the response after commit. Retry with the same key and verify the API returns the original order ID.

### Phase 3: Duplicate messages

- Publish the same event ID twice or trigger broker redelivery.
- Verify the worker decrements inventory only once.
- Verify inbox has only one row for that consumer/event.

### Phase 4: Worker crash windows

- Stop the worker before commit and observe rollback.
- Restart the worker; verify the message completes.
- Stop the worker after commit yet before ACK.
- Let the broker redeliver; verify inbox blocks duplicate side effects.

### Phase 5: Broker and publisher recovery

- Stop the broker while outbox rows are pending.
- Restore the broker.
- Observe the publisher resend.
- Simulate publisher stopping after publish yet before marking outbox.
- Verify duplicates are safely handled by the consumer.

### Phase 6: Operational checks

- Inspect queue depth, pending outbox age, and redelivery counts.
- Trace across retry attempts.
- Route an intentionally failing message to the DLQ.
- Follow the procedure to fix the cause and replay safely.
- Record recovery time and manual steps.

### Phase 7: Evidence summary

- Re-run verification queries across `orders`, `idempotency_keys`, `outbox`, `inbox`, `inventory`, and payment.
- Compare against invariants.
- Document any failing cases.
- Propose fixes and re-run the exact failed scenarios.

## 13. Acceptance Criteria

A lab run passes when:

| Criterion | Required outcome |
|---|---|
| Retry after lost request | One order created after retry |
| Retry after lost response | Same order ID returned, no new order created |
| Same key, different payload | Rejected per contract |
| Duplicate message | Inventory changes only once |
| Worker crash before commit | Transaction rolls back and message can be reprocessed |
| Worker crash after commit before ACK | Redelivery does not repeat side effects |
| Temporary broker outage | Outbox stays pending and publishes after recovery |
| Publisher crash after publish | Duplicate event recognized by consumer |
| Payment provider timeout | Same operation ID creates no second charge |
| Unprocessable message | Recorded and routed to DLQ per policy |
| Service recovery | Business invariants still hold |

Results can be graded at three levels:

- **Pass:** all invariants hold and recovery scenarios are verified.
- **Conditional pass:** final business state is correct yet manual steps were needed or recovery time exceeded target.
- **Fail:** duplicate orders, charges, or inventory updates occurred; committed events were lost; or post-failure state cannot be determined.

## 14. Analyzing Common Failure Findings

### 14.1. Two orders created after retry

Likely causes: client generated a new key per attempt, server lacked a unique constraint, or checking the key and creating the order did not occur inside a safe transaction.

Fix: keep the client key stable, enforce a unique constraint on `(scope, request_key)`, and store the result in the same transaction that creates the order.

### 14.2. Inventory decremented twice after redelivery

Likely causes: worker acknowledged after mutating data without an inbox, or inbox was written in a separate transaction not atomic with the inventory update.

Fix: write inbox and business updates in the exact same transaction; ACK only after commit.

### 14.3. Events lost when publisher stops

Likely causes: order committed yet the event was emitted directly post-transaction without a durable outbox. Stopping between steps lost the event.

Fix: write outbox in the same transaction as the order and use a retrying publisher.

### 14.4. Duplicate payment charges despite worker inbox

An inbox only protects mutations inside the transaction it encloses. If a worker calls the external provider first, the charge succeeds, and the worker dies before writing inbox/commit, message redelivery can charge again.

Fix: use a stable payment operation ID and provider idempotency key; add operation state tracking and reconciliation.

### 14.5. Queues grow endlessly after recovery

Workers may be failing repeatedly, throughput may lag publish rate, poison messages may block processing, or retries may fire too aggressively. Classify errors, add backoff, use DLQs, scale workers carefully, and watch oldest message age.

### 14.6. Logs show success yet data is wrong

Success logs may have been emitted before commit or before external side effects finished. Clearly define which events log "accepted", "committed", "published", "processed", and "acknowledged". Business state must always be verified from durable storage.

## 15. Connecting to RPO, RTO, and Resilience

Disconnects and retries also tie into data and service recovery objectives.

- **RPO** bounds how much data can be lost when databases or storage fail.
- **RTO** bounds how long it takes to restore APIs, brokers, workers, and dependencies to service.
- **Backup/restore** recovers from data corruption or loss of a storage domain.
- **Replication** maintains near-source copies, though it can also replicate accidental deletions or corruptions.
- **Outbox/inbox** bridges asynchronous steps and handles redelivery.
- **Idempotency** ensures retries do not duplicate business side effects.

A system with proper retries yet no backups can still lose data on storage failure. A system with backups yet no idempotency can still create duplicate orders or charges on flaky networks. Each mechanism addresses a different risk layer and must be tested together.

### 15.1. Measuring recovery time in the lab

Record:

- Time fault was detected.
- Time faulty component was identified.
- Time broker/database/worker resumed operation.
- Time backlog finished draining.
- Time orders and inventory reached consistent state.
- Time business verification confirmed end-to-end completion.

Do not treat process restart time as the end of recovery if queues still hold backlogs or orders remain in ambiguous states.

## 16. Extension Questions

1. If the API creates the order and outbox in two separate transactions, which failure window can lose an event?
2. If the broker supports exactly-once processing within its own boundaries, why might the worker still need an inbox?
3. If the worker sends an email before committing the database transaction, what happens when the transaction rolls back?
4. Can inbox records be deleted immediately after processing? What timeframe determines retention?
5. If a client times out and retries after the idempotency key expires, what must the system do?
6. How do you distinguish a request lost before reaching the server from a request that committed yet lost its response?
7. If a queue preserves ordering per partition, does that guarantee global ordering across all partitions?
8. If a failing message is retried endlessly, how can it affect other messages?
9. How do you verify whether a payment operation succeeded if the provider timed out without returning a result?
10. Why must database state be inspected after a process restarts instead of relying solely on pre-crash logs?

**Discussion hints:**

- Outbox commits business state and emission intent atomically.
- Broker-internal exactly-once does not automatically span database transactions or external side effects.
- External side effects sent pre-commit persist even on database rollback; use outbox or idempotent operations.
- Inbox retention must outlive the window in which messages can be redelivered/replayed, accounting for operational and recovery policies.
- After key expiration, query business state or reconcile before creating a new intent.
- Trace ID, request ID, idempotency key, and durable data determine actual outcomes; a timeout alone cannot.
- Ordering is usually guaranteed only within a partition or key per broker contract.
- Poison messages can trigger retry storms or head-of-line blocking; use backoff, DLQs, and error classification.
- Use a stable operation ID to query the provider or reconcile transactions.
- Logs may be unflushed or written before commit; durable state is the authoritative verification source.

## 17. Conclusion

Disconnects, timeouts, and duplicate messages are normal situations that distributed systems must anticipate. A request may commit even though the client gets no response; a message may be processed even though the broker misses an acknowledgment; a publisher or worker may re-emit or reprocess the same event after restarting.

Reliable design combines API idempotency keys, transactions and outbox on the write side, inbox/deduplication at consumers, stable operation IDs for external side effects, and retries with backoff and deadlines. Fault injection and restore tests validate these contracts under failure.

Success must be judged by durable business state: no duplicate orders or charges, no lost committed events, inventory modified exactly once, and clean resumption after recovery.
