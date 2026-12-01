# Distinguishing At-Least-Once Delivery from Non-Duplicated Business Effects

In systems using message queues, a message can be redelivered when a consumer finishes processing but the acknowledgment is lost, the consumer crashes, or the broker does not receive confirmation in time. Therefore, many systems choose **at-least-once delivery**: the broker keeps delivering the message until it receives an acknowledgment or reaches configured retention and retry limits.

As a result, the same message can reach a consumer multiple times. If every receipt applies a fresh business mutation, the system can double-post ledger entries, deduct inventory repeatedly, create duplicate orders, or send multiple notifications.

To handle this safely, distinguish three layers:

- **Delivery semantics:** how the broker delivers messages and handles acknowledgments, retries, and redeliveries.
- **Processing semantics:** what work the consumer performs upon receiving a message.
- **Business effect:** the final business state or side effect produced by the system.

At-least-once delivery allows messages to be delivered repeatedly. **Idempotency** ensures a single business intent is applied safely even when a request or message is processed multiple times. The two concepts complement each other: repeated delivery may be normal system behavior, while the consumer ensures repetition causes no unintended business side effects.

## 1. What Does At-Least-Once Delivery Guarantee?

In a common queue model, the broker retains a message until the consumer acknowledges processing. If the consumer fails to send an acknowledgment, drops the connection, or the broker fails to record the ACK, the message can be returned to the queue and delivered again.

Basic flow:

~~~text
Producer
   |
   | Publish message M
   v
Message Broker
   |
   | Deliver M
   v
Consumer
   |
   | Process message
   |
   | ACK
   v
Message Broker deletes/marks M as acknowledged
~~~

At-least-once generally means the broker attempts to deliver a message at least once under its assumptions regarding message durability, producer acknowledgments, retry configuration, retention, and broker recovery. It does not mean the consumer is guaranteed to see the message only once.

For example, suppose the consumer updates a balance successfully and then crashes before sending ACK:

~~~text
1. Broker delivers message M to Consumer A.
2. Consumer A updates the database and COMMITs.
3. Consumer A crashes before sending ACK.
4. Broker sees no ACK.
5. Broker redelivers M to Consumer B or recovered Consumer A.
6. Consumer receives M again and may execute the same operation a second time.
~~~

From the broker's perspective, the message was never acknowledged. From the database's perspective, the business change already committed. The two systems lack a single shared transaction automatically spanning both COMMIT and ACK.

This is a common root cause of duplicate processing.

### At-Least-Once Does Not Mean Business Processing Succeeds at Least Once

Delivery is the act of delivering a message to the consumer. Processing is the consumer executing logic. Business effect is the meaningful business mutation committed.

A message may:

- Be delivered while the consumer crashes before processing.
- Be delivered and processed while its transaction rolls back.
- Be processed and committed while ACK is lost, triggering redelivery.
- Be retried multiple times and routed to a dead-letter queue per configuration.
- Expire retention or be dropped under operational policies.

Therefore, when speaking of at-least-once, understand the broker's specific guarantee scope and configuration. Consumers must still be built to tolerate redelivery and surface unprocessable messages.

## 2. Why Can Repeated Delivery Produce Duplicate Business Effects?

An operation is not automatically idempotent merely because it is invoked by the same message.

Suppose a message instructs deducting 100,000 VND from an account:

~~~sql
UPDATE accounts
SET balance = balance - 100000
WHERE account_id = 42;
~~~

If the consumer executes this statement twice, the balance drops by 200,000 VND. This operation is not idempotent.

Conversely, an operation setting an account status to `SUSPENDED`:

~~~sql
UPDATE accounts
SET status = 'SUSPENDED'
WHERE account_id = 42;
~~~

Re-running the statement leaves the account in `SUSPENDED` state. Viewed solely in terms of that status column, the operation is idempotent.

However, evaluate the entire business effect. If setting the status also inserts a new audit record, sends an email, or emits another event on every run, re-execution still creates duplicate side effects.

### Examples of Operations

| Operation | Naturally Safe on Replay? | Reason |
|---|---|---|
| Set order status to CONFIRMED | Usually yes, if only updating status | Assigning the same value repeatedly causes no further state change |
| Increment balance by 100,000 | No | Each replay adds another increment |
| Deduct inventory by 1 unit | No | Each replay deducts another unit |
| Record successful payment by unique payment_id | Possibly, with unique constraint and prior-result handling | The same payment transaction is not recorded as a new transaction |
| Send confirmation email | No | Each send can generate a new email |
| Create shipment | Not automatically | Service may create multiple shipments unless recognizing the same request |
| Save sync state for a specific version | Possibly | Already-processed or older versions can be ignored by rule |

What matters is evaluating the **complete business effect**, including database updates, ledger writes, emitted events, API calls, emails, and any other side effects.

## 3. What Is Idempotency?

An operation is idempotent if executing the same intent multiple times produces the same business outcome as executing it once.

At the state level, it can be expressed as:

\[
f(f(x)) = f(x)
\]

In distributed applications, idempotency is usually implemented with a stable identifier per business intent, such as:

- `message_id` of an event.
- `idempotency_key` of a payment request.
- `command_id` of an order-creation command.
- `operation_id` of a funds transfer.

The receiving consumer or service records processed identifiers. When seeing the same identifier again, it recognizes a redelivery of the same intent and avoids applying the business effect a second time.

Example:

~~~text
Message:
    message_id = evt-1001
    command = DebitAccount
    account_id = 42
    amount = 100000

First receipt:
    evt-1001 not yet processed
    -> record evt-1001
    -> deduct 100000
    -> COMMIT

Second receipt:
    evt-1001 already processed
    -> do not deduct again
    -> send ACK
~~~

The idempotency key must represent the same intent across all retries. Generating a new key on each retry makes the consumer treat them as distinct operations and prevents duplicate detection.

## 4. Using an Inbox or `processed_messages` Table to Prevent Duplicate Processing

A common pattern is storing processed message markers in the same database as business data. This is widely known as the **Inbox pattern** or a deduplication table.

PostgreSQL example:

~~~sql
CREATE TABLE processed_messages (
    consumer_name TEXT NOT NULL,
    message_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, message_id)
);
~~~

Combining `consumer_name` and `message_id` in the primary key allows the same event to be processed by multiple independent consumers while ensuring each consumer records it only once.

Example consumer processing a debit request:

~~~sql
BEGIN;

INSERT INTO processed_messages (consumer_name, message_id)
VALUES ('account-debit-consumer', '00000000-0000-0000-0000-000000001001')
ON CONFLICT DO NOTHING
RETURNING message_id;

-- If INSERT returns no rows:
-- this message was already recorded by this consumer.
-- Do not reapply the business mutation.

-- If INSERT returns one row:
UPDATE accounts
SET balance = balance - 100000
WHERE account_id = 42;

COMMIT;
~~~

The application must inspect the `INSERT` result before running `UPDATE`. If zero rows are returned, this is a duplicate message already recorded. The consumer finishes the transaction appropriately and ACKs the message without reapplying the business effect.

### Why Must Inbox and Business Data Be Written in the Same Transaction?

Suppose an application inserts into `processed_messages` and commits, then updates the balance afterward:

~~~text
Write processed_messages
COMMIT
    |
    X Consumer crashes before debiting balance
~~~

When the broker redelivers the message, the consumer sees the message marked as processed and skips it. Yet the balance was never debited. The business effect is lost.

Conversely, if it updates the balance and commits first, then writes `processed_messages`:

~~~text
Debit balance
COMMIT
    |
    X Consumer crashes before writing processed_messages
~~~

The message is redelivered and the consumer debits the balance a second time. The business effect is duplicated.

Therefore, the deduplication marker and business data mutation in the database must commit or roll back together:

~~~text
BEGIN DATABASE TRANSACTION
    |
    +-- Insert processed_messages
    |
    +-- If new message:
    |       +-- Update business data
    |
    +-- COMMIT both changes
             |
             v
        Send ACK to broker
~~~

If the transaction rolls back, both the marker and the business change roll back. When redelivered, the consumer can process from scratch.

If the transaction commits and the consumer crashes before ACK, the broker redelivers the message. Next time, the unique constraint on `processed_messages` reveals the event was already processed, so the consumer skips the business mutation.

### Handling Two Consumers Receiving the Same Message Concurrently

Two consumers can receive or process the same message concurrently due to redelivery, partition rebalancing, or multi-worker configuration.

The unique key on `(consumer_name, message_id)` acts as the synchronization point in the database. One transaction inserts successfully; the other waits on the unique-key conflict resolution. Once the first commits, the second fails to insert the same key and recognizes the message was already recorded.

In PostgreSQL, `INSERT ... ON CONFLICT DO NOTHING` handles this cleanly without throwing a unique-violation error that aborts the transaction. Exact syntax varies in MySQL, SQL Server, or Oracle.

## 5. Order of ACK and COMMIT Determines Risk of Loss or Duplication

A crucial consumer rule is: **only ACK after the business transaction has committed successfully**.

### ACKing Before COMMIT Can Lose Business Effects

~~~text
Consumer receives message
    |
    +-- Send ACK
    |
    +-- Broker marks message complete
    |
    +-- Consumer updates database
    |
    X Database transaction rolls back or consumer crashes
~~~

The broker already marked the message complete and may never redeliver it. The business effect never committed, yet the message disappeared from processing. This creates a risk of lost processing.

### COMMITting Before ACK Can Trigger Redelivery Safely

~~~text
Consumer receives message
    |
    +-- BEGIN
    |
    +-- Insert Inbox marker
    |
    +-- Update business data
    |
    +-- COMMIT
    |
    X Consumer crashes before ACK
    |
    +-- Broker redelivers message
    |
    +-- Inbox detects duplicate message
    |
    +-- Skip business change
    |
    +-- ACK
~~~

With the Inbox pattern, COMMIT-then-ACK turns a crash into a harmless redelivery.

A consumer might also lose connectivity while sending `COMMIT` and not know whether the database committed. The consumer should not guess. Let the message be redelivered; if the prior transaction committed, the Inbox marker catches the duplicate. If the prior transaction did not commit, the message processes normally.

## 6. Idempotency Keys for APIs and External Services

An Inbox solves duplicate processing within database boundaries controlled by the consumer. If a consumer calls an external service, the database transaction does not automatically cover that service's side effects.

For example, a consumer handling a charge request:

~~~text
Consumer
    |
    +-- Call Payment API
    |
    +-- Payment Provider charges card
    |
    X Response lost
    |
    +-- Consumer does not know outcome
    |
    +-- Message redelivered
    |
    +-- Calls Payment API again
~~~

If the payment API creates a new transaction on every request, the customer can be charged twice.

The solution is sending a **stable idempotency key** for the same payment intent:

~~~http
POST /payments
Idempotency-Key: payment-order-1001
Content-Type: application/json
~~~

Example payload:

~~~json
{
  "orderId": 1001,
  "amount": 100000,
  "currency": "VND"
}
~~~

On the first attempt, the provider creates the payment and stores the result under the key. If the response is lost, the consumer retries with the exact same key. The provider recognizes the same intent and returns the stored outcome or existing transaction status rather than creating a new charge.

### Principles for Idempotency Keys

- Keys must remain stable across all retries of the same intent.
- Keys need clear uniqueness scope, such as merchant, operation type, or tenant.
- The same key should accompany the same business payload. If the same key arrives with a different amount or currency, the service should reject it or raise a conflict.
- Receiving services must retain keys and outcomes long enough to cover expected retry, redelivery, and replay windows.
- Consumers must persist or deterministically reconstruct keys across crashes.
- Never mint a new key merely because of a timeout or lost response.

A key might be `order_id` if each order has exactly one payment intent. If an order permits multiple payments or independent attempts, a distinct `payment_attempt_id` is needed to distinguish valid intents.

### Idempotency Cannot Be Assumed If an API Does Not Support It

If an external service lacks idempotency keys or lookup APIs by client reference, the consumer cannot easily prove a retry will not cause duplicate side effects.

You may need to:

- Query status by a stable request reference.
- Send a client-generated reference enforced as unique by the service.
- Reconcile transactions after timeouts.
- Transition state to `UNKNOWN`/`PENDING_CONFIRMATION` instead of treating timeouts as definite failures.
- Use compensating actions if a side effect occurred yet the workflow cannot proceed.

If the target API offers no identification or lookup mechanism at all, consumer-side retries alone cannot fabricate an exactly-once effect guarantee.

## 7. Combining Transactional Outbox and Inbox

Systems often need protection on both ends:

- The producer writes business data and the intent to emit a message.
- The consumer receives the message, updates business data, and records the message as processed.

**Transactional Outbox** guarantees business changes and events are saved in the same producer transaction. **Inbox** guarantees events and business effects are saved in the same consumer transaction.

### Producer Side

~~~sql
BEGIN;

INSERT INTO orders (order_id, status, total_amount)
VALUES (1001, 'PENDING_PAYMENT', 100000);

INSERT INTO outbox_events (
    event_id,
    event_type,
    aggregate_id,
    payload,
    status
)
VALUES (
    '00000000-0000-0000-0000-000000001001',
    'PaymentRequested',
    '1001',
    '{"orderId":1001,"amount":100000}',
    'PENDING'
);

COMMIT;
~~~

A worker reads the outbox and publishes events. If publishing succeeds yet the worker crashes before marking the event sent, the worker may republish the same `event_id`. This is why consumers still need Inbox or idempotency.

### Consumer Side

~~~text
Broker delivers event_id = E
    |
    v
Consumer begins transaction
    |
    +-- Insert Inbox marker for E
    |
    +-- If E already exists:
    |       +-- Do not reapply business effect
    |
    +-- If E is new:
            +-- Update business data
    |
    +-- COMMIT
    |
    v
ACK message
~~~

This combination achieves **at-least-once delivery with deduplicated business effects within database boundaries**.

It does not make the broker deliver each message only once. The broker can still redeliver and the outbox relay can still republish duplicates, yet duplicate deliveries are handled safely via stable identifiers and transactions.

## 8. Exactly-Once Delivery vs. Exactly-Once Effect

The phrase "exactly-once" is used with different meanings. Always clarify what scope a guarantee covers.

| Concept | Meaning | Limitations |
|---|---|---|
| At-most-once delivery | Message is delivered at most once under acknowledgment semantics | Messages can be lost if failure happens after acknowledgment or drop |
| At-least-once delivery | Broker retries/redelivers until acknowledged or policy limit reached | Consumers can receive the same message multiple times |
| Exactly-once delivery | Message is delivered once within a defined system scope | Hard to guarantee across crashes, networks, and independent systems |
| Exactly-once processing within one system | System manages messages and processing outcomes in one transaction boundary | Does not automatically span external databases or APIs |
| Exactly-once business effect | A business intent applies once even if messages/requests repeat | Requires idempotency, deduplication, and clear transaction boundaries |

Some brokers offer transactional features or exactly-once semantics within their own platform boundaries. For instance, Kafka can coordinate offset reads and output writes inside a Kafka transaction to support exactly-once processing between Kafka topics. That guarantee does not automatically make an external database `UPDATE` or an HTTP payment call execute exactly once.

When integrating a broker with a database, consumers still need Inbox/deduplication or an equivalent mechanism. When calling external services, you need idempotency keys or reconciliation workflows.

Consequently, practical architectures usually target **at-least-once delivery + idempotent processing** rather than relying on a vague global exactly-once claim.

## 9. How Idempotency Key, `message_id`, and `business_id` Differ

These identifiers may share values in simple systems, yet they mean different things.

| Identifier | Purpose |
|---|---|
| message_id | Identifies a specific message in the messaging system |
| idempotency_key | Identifies one business intent across multiple requests or retries |
| business_id | Identifies a business entity, such as `order_id` or `account_id` |
| correlation_id | Correlates logs and operations belonging to the same workflow |
| causation_id | Points to the message/command that triggered the current event |
| aggregate_version | Represents version ordering of an aggregate or entity |

A single order may emit multiple events:

- OrderCreated.
- PaymentRequested.
- PaymentCompleted.
- ShipmentRequested.

All share the same `order_id`, yet they are distinct messages and intents. Using `order_id` alone as a deduplication key for all consumers could accidentally drop valid subsequent events after the first one.

Conversely, a republished `PaymentRequested` caused by a crash must retain its original `event_id` and idempotency key. Never generate a new ID on retry.

Unique keys should generally be scoped per consumer or operation type:

~~~sql
PRIMARY KEY (consumer_name, message_id)
~~~

Or for APIs:

~~~sql
UNIQUE (merchant_id, operation_type, idempotency_key)
~~~

Exact scoping depends on multi-tenancy, business types, and retention policies.

## 10. Storing Outcomes to Reply to Duplicate Requests

For APIs, merely recording that a key existed is sometimes insufficient. Retrying clients may need to receive the same response as the original attempt.

An idempotency table can store status and results:

~~~sql
CREATE TABLE idempotency_records (
    scope_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    status TEXT NOT NULL,
    response_body JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (scope_id, idempotency_key)
);
~~~

Flow:

1. Receive request and key.
2. Compute fingerprint/hash of canonicalized payload.
3. Attempt to insert a record for the key.
4. If the key is new, execute business logic and save the result in the same transaction when effects live in the same database.
5. If the key exists with matching payload, return the stored result or in-progress status.
6. If the key exists with a different payload, return conflict per the API contract.

For operations calling external services, you cannot hold a database transaction open and assume the external API commits together with it. Use a stateful workflow (`PENDING`, `SUCCEEDED`, `FAILED`, or `UNKNOWN`) alongside an outbox and status lookup/reconciliation.

Define behavior when two requests with the same key arrive concurrently. A unique constraint or atomic insert must elect one request as owner. The other request either waits for completion, reads the existing record, or receives an in-progress status.

## 11. Time-Bounded Deduplication and Replay

`processed_messages` cannot grow unbounded forever without a retention policy. Yet purging markers too early lets old messages be reprocessed as brand-new ones.

Marker retention must cover:

- Maximum broker retry duration.
- Message retention and maximum queue dwell time.
- Maximum consumer downtime windows.
- Replay windows from dead-letter queues.
- Manual replay or incident-recovery procedures.
- Downstream system delays.

If a system permits replaying events months later, retaining markers for only a few days is insufficient. Keep markers longer, archive by partition, or rely on long-lived business constraints to block duplicate effects.

Never pick an arbitrary short TTL merely to shrink table size. Align retention policies with the system's replay capabilities.

### Intentional Replay

Some workflows replay messages to fix logic bugs or rebuild projections. When replaying, decide whether it is:

- A replay to recover unfinished work, preserving the old idempotency key.
- Rebuilding a new projection, using a new consumer identity or namespace.
- Executing a brand-new business action, requiring a new `command_id` and proper authorization.

Never delete markers or mutate `message_id` arbitrarily to force a message through, as doing so can duplicate payments, ledger entries, or notifications.

## 12. Idempotency Alone Does Not Solve Message Ordering

A message safe from duplicate execution can still corrupt state if it arrives out of order.

Example:

~~~text
Order version 5: status = PAID
Order version 6: status = SHIPPED
~~~

If version 6 is processed first and version 5 arrives late, a consumer checking idempotency solely by `message_id` could overwrite `SHIPPED` back to `PAID`.

You can store `aggregate_version` and apply events only when ordering is valid:

~~~sql
UPDATE order_projection
SET status = 'SHIPPED',
    version = 6
WHERE order_id = 1001
  AND version = 5;
~~~

Or for a projection tracking only latest state, ignore events whose version does not exceed the current version according to defined rules. For delta events requiring sequential application, you cannot simply ignore older versions if an intermediate event is missing; detect gaps and wait or rebuild.

Therefore:

- Idempotency prevents the same intent from being applied multiple times.
- Ordering/versioning protects mutation sequence.
- Concurrency control protects concurrent updates.
- Business invariants protect domain rules.

These are distinct mechanisms and often must be combined.

## 13. Retries, Poison Messages, and Dead-Letter Queues

At-least-once delivery typically involves retries. If a consumer fails repeatedly on a message, the broker can redeliver it many times.

Distinguish error classes:

- **Transient error:** temporary database unavailability, network timeouts, or brief service outages. Retry with backoff.
- **Permanent business error:** invalid data or rule violations. Retrying unchanged usually will not help.
- **Poison message:** a message that consistently crashes or fails consumers due to unprocessable payload or conditions.
- **Unknown outcome:** an external call may have succeeded while the response was lost.

A dead-letter queue (DLQ) holds messages unprocessable within retry limits. DLQs need observability, triage, bug fixing, and controlled replay workflows.

When replaying messages from a DLQ:

- Keep the original `message_id` if representing the same intent.
- Check the Inbox marker before applying business effects.
- If a new business action is intended, issue a new command/event with a fresh identifier.
- Never bypass idempotency simply because a message was replayed manually.
- Record operator, reason, and replay timestamp.

## 14. Designing Redelivery-Safe Consumers

A consumer handling messages within a database transaction can follow this sequence:

1. Receive message and extract `message_id`, idempotency key, `aggregate_id`, and version if present.
2. Open a database transaction.
3. Attempt to insert the Inbox marker using the unique key.
4. If the marker already exists, skip the business effect; finish and ACK.
5. If the marker is new, validate business rules and update data.
6. Insert follow-up events into the Outbox if needed.
7. Commit Inbox marker, business data, and Outbox together.
8. ACK the broker only after commit.
9. If the transaction fails, do not ACK; let the broker retry per policy.
10. On unretryable business errors, route to error handling/DLQ per contract.

Pseudocode:

~~~text
handle(message):
    key = (consumer_name, message.message_id)

    BEGIN DATABASE TRANSACTION

    inserted = INSERT inbox(key)
               ON CONFLICT DO NOTHING

    if not inserted:
        COMMIT
        ACK message
        return DUPLICATE

    validate message and business state
    apply business changes
    INSERT follow-up event into outbox if needed

    COMMIT
    ACK message
    return PROCESSED

on transient failure:
    ROLLBACK
    do not ACK
    let broker retry
~~~

If a duplicate message arrives while another worker holds an uncommitted transaction with that marker, the unique insert may block. Once the first worker commits, the second detects the duplicate; if the first rolls back, the second can become the winning processor.

Avoid ACKing before the transaction completes. Some brokers default to auto-ack mode; auto-ack is unsuitable when the application must ensure the business transaction commits before acknowledging the message.

## 15. Testing Crash Points and Retries

Idempotency testing must deliberately inject faults at boundaries between broker, consumer, and database.

| Simulated Fault Point | Outcome to Verify |
|---|---|
| Consumer crashes before opening transaction | Message redelivered and processed normally |
| Crash after Inbox insert but before business update, uncommitted | Transaction rolls back; redelivered message processes cleanly |
| Crash after business update but before COMMIT | Both business update and Inbox marker roll back |
| Crash after COMMIT but before ACK | Message redelivered; Inbox catches duplicate and skips effect |
| ACK lost after COMMIT | Redelivery creates no new business effect |
| Two consumers receive the same message concurrently | Unique key allows only one transaction to record and apply effect |
| Payment API succeeds yet response is lost | Retry with same idempotency key creates no second charge |
| Consumer receives older event after newer event | Version/ordering rule prevents state regression |
| Message replayed from DLQ | Existing marker and key still protect already-applied effects |

Verify both data and side effects:

- Number of ledger rows created.
- Total amount debited.
- Number of reservations or shipments created.
- Number of emails or notifications actually sent.
- Inbox/Outbox table states.
- Redelivery, retry, and DLQ counts.
- Consistency between business records and message-processing records.

A test verifying only that a consumer returns success does not prove idempotency. Inspect final state across repeated deliveries of the same message and injected crash points.

## 16. Common Misconceptions

**"At-least-once means the message is processed only once."**

No. Brokers can redeliver messages. Consumers must tolerate duplicate delivery.

**"Just ACK as soon as the message arrives."**

ACKing before the business transaction commits risks losing work if the consumer crashes or the transaction rolls back.

**"Having a `message_id` automatically prevents duplicates."**

A `message_id` only helps if the consumer persists and checks it atomically with a unique constraint or equivalent mechanism. Merely logging `message_id` does not prevent duplicate business effects.

**"Writing `processed_messages` after updating business data is enough."**

If the two writes live in separate transactions, a crash between them can lose or duplicate effects. Marker and business changes in the same database must commit together.

**"Generating a new idempotency key on every retry is safe."**

No. A new key makes every retry look like a brand-new intent. Keep the key stable across retries of the same operation.

**"Broker exactly-once covers databases and HTTP APIs too."**

No. Broker exactly-once guarantees typically hold only within platform boundaries or transactions controlled by the broker. Independent databases and HTTP services need their own coordination mechanisms.

**"Once deduplication is done, ordering no longer matters."**

No. Distinct messages can arrive out of order. Use versions, sequence numbers, or ordering rules when business logic depends on order.

**"Deduplication markers can be deleted immediately after processing."**

Not if redelivery or replay remains possible. Marker retention must match message lifetime and replay policies.

## 17. Choosing Mechanisms by Business Effect Type

| Business Type | Mechanisms to Consider |
|---|---|
| Setting status to a target value | Conditional status assignment, version check if needed |
| Debiting funds or posting ledger entries | Inbox + unique business reference + transaction; never rely solely on account balance state |
| Sending emails or notifications | Outbox, stable notification ID, provider/worker deduplication if supported |
| Calling Payment API | Stable idempotency key, transaction lookup, and reconciliation |
| Creating shipments | Idempotency key or unique reference at carrier |
| Updating projections from events | Inbox + aggregate version/sequence |
| Multi-step message workflows | Workflow/Saga, intermediate states, retries, and compensation |
| Replaying events to rebuild data | Separate consumer namespace or controlled rebuild process |

Not every business effect can be strictly exactly-once in an absolute sense. For emails or external systems lacking idempotency support, you may need to tolerate rare duplicates, add reconciliation, or pick a provider whose API supports request deduplication.

## Conclusion

At-least-once delivery lets a broker redeliver the same message when acknowledgments are lost, consumers crash, or retries fire. It increases the likelihood that messages get processed, yet does not guarantee business effects happen only once.

To prevent duplicate business effects, consumers need idempotency: use stable `message_id` or idempotency keys, record processing under unique constraints, and commit markers alongside business mutations in one transaction. Send ACKs only after commit. For external side effects, rely on receiver-side idempotency keys, Transactional Outbox, Inbox, status queries, or reconciliation workflows.

The practical goal is allowing messages to be redelivered while ensuring the system still produces correct business outcomes. Delivery may repeat; business effects must be protected within the boundaries controlled by your application.
