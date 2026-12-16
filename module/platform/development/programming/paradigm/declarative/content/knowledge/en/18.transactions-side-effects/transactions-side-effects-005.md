# Retries, Duplicate Execution, and Idempotency Requirements

In distributed systems, a request may already be processed even though the client receives no response. The connection drops, a proxy times out, or the process terminates just as the server sends the response. The client cannot tell whether the operation never ran or succeeded. If the client resends the request, the operation may execute a second time.

This is a common scenario for retries and duplicate execution. It is especially dangerous for operations that create orders, charge money, send emails, grant permissions, issue tickets, or record events. A reliable system must determine which operations can safely repeat, how to recognize the same logical request across multiple transmissions, and how to store outcomes so retries do not create additional side effects.

**Idempotency** is a key property for achieving this goal. An idempotent operation can be executed multiple times with the same intent while keeping the final state equivalent to executing it once. Retry is the retransmission/re-execution mechanism; idempotency is the property of the operation and handling contract that makes retries safe.

## 1. How do retries and duplicate execution arise?

Suppose a client calls a payment creation API:

~~~text
Client                 Payment API                 Payment Provider
  |                         |                              |
  | POST /payments          |                              |
  |------------------------>|                              |
  |                         | charge card                  |
  |                         |----------------------------->|
  |                         |                 charge OK    |
  |                         |<-----------------------------|
  |                  server creates payment record         |
  |                         |                              |
  |       response lost on network                         |
  |<------------------------X                              |
  |                                                        |
  | timeout                                                |
  | POST /payments again                                   |
  |------------------------>|                              |
  |                         | charge card again            |
  |                         |----------------------------->|
~~~

A client timeout does not prove the server never processed the request. In the example, the first call charged the card, but the response was lost. If the second call creates a new payment, the customer can be charged twice.

Common causes:

- Responses lost or arriving past the client timeout.
- Load balancers, reverse proxies, or service meshes retrying requests.
- Message brokers redelivering messages when consumers have not acknowledged (ACKed).
- Consumers processing messages and crashing before sending ACK.
- Schedulers or operators re-running a job after an unknown outcome.
- Clients retrying on network errors while the server is still processing the first request.
- Multiple workers claiming the same job due to expired leases or lost distributed locks.

Therefore, systems must assume a request or message can arrive multiple times, even when the sender intended only one logical operation.

## 2. What is idempotency?

Mathematically, a function $f$ is idempotent if:

\[
f(f(x)) = f(x)
\]

In software, this means executing the same operation multiple times causes no further change to the target state after the first execution.

For example, setting an account's status to `SUSPENDED`:

~~~text
setStatus(account, SUSPENDED)
setStatus(account, SUSPENDED)
setStatus(account, SUSPENDED)
~~~

After the first call, subsequent calls leave the account in `SUSPENDED`. If this operation emits no unintended extra side effects, it can be considered idempotent.

Conversely, an addition operation:

~~~text
balance = balance + 100
~~~

Each execution increases the balance by 100. Resending the same request produces a new effect, so this addition is not idempotent.

### Idempotency does not mean having no side effects

An idempotent operation can still write to a database, generate logs, or return a response. The property to preserve is the observable business effect under the contract. For example, a `PUT` request setting a shipping address to a specific value can update the same record multiple times while keeping the address state identical.

However, if every `PUT` also sends an "address changed" email, the overall operation has repeated side effects. To make the entire operation idempotent, guard state-change-dependent side effects as well—for instance, emitting events only when values actually change or using event IDs to prevent duplicate sends.

## 3. Distinguishing retry, duplicate execution, and idempotency

| Concept | Meaning | Key question |
|---|---|---|
| Retry | Attempting execution again after an error or timeout. | Should we retry, and how many times? |
| Duplicate execution | The same logical operation is processed multiple times. | Do two receipts represent the same intent? |
| Idempotency | Repeating an operation creates no additional business effect. | How can multiple executions equal one? |
| Deduplication | Detecting and discarding repeated processing by identifier. | Has this operation/message ID already been processed? |
| Compensation | Performing a compensating business action when cross-system rollback is impossible. | Once a step has occurred, how do we reach an acceptable state? |

Retries can cause duplicates, yet duplicates do not come solely from retries. Message redelivery, double-clicking users, or competing workers also cause duplicate execution.

Deduplication is a technique for achieving idempotency. It usually requires a stable identifier and storage for processed markers. Compensation addresses a different problem: it does not erase prior side-effect history, but creates a new action to offset it.

## 4. At-most-once, at-least-once, and exactly-once

Messaging systems typically describe delivery semantics:

- **At-most-once:** messages are delivered zero or one time. Messages may be lost if failures happen at inopportune moments.
- **At-least-once:** messages are delivered one or more times until acknowledged per system policy. Duplicates can occur.
- **Exactly-once:** each message's effect is applied exactly once within a defined guarantee scope.

Do not interpret exactly-once as a promise that an entire chain from client through multiple services, databases, and external providers executes literally once. A broker may support exactly-once delivery or processing within a specific transactional scope, yet side effects in external systems outside that scope still require coordination mechanisms.

In practice, many architectures choose at-least-once delivery paired with idempotent consumers. Messages may be redelivered, while consumers ensure the same message ID produces no extra business effect.

### Why is "deliver exactly once" so hard?

Suppose the server commits to the database but loses the connection before returning a response. The client does not know the commit succeeded. Without retries, the operation may appear abandoned from the client's perspective; with retries, the operation may repeat.

This is the ambiguity between committed state and delivered response. No single atomic transaction spans every client, network, database, and external system. Hence, designs usually focus on:

1. Uniquely identifying a business intent.
2. Persisting intent and outcomes consistently.
3. Allowing the same intent to be re-sent to retrieve the known outcome.
4. Applying deduplication at every boundary where redelivery can occur.

## 5. When can you retry?

Not every error should be retried. Retrying helps only when the error is likely transient and the operation can be safely re-executed.

| Scenario | Should retry? | Reason |
|---|---|---|
| Temporary DNS resolution failure | Possibly | May be a transient infrastructure issue. |
| Connection reset before knowing outcome | Possibly, if operation is safe | Prior outcome may be unknown. |
| HTTP 429 Too Many Requests | Per server guidance | Honor `Retry-After` and retry limits. |
| HTTP 503 Service Unavailable | Possibly | Service may recover shortly. |
| HTTP 400 from invalid payload | No | Resending the same payload will not fix the error. |
| HTTP 401/403 | Usually do not retry blindly | Authentication or authorization must be fixed. |
| HTTP 404 for non-existent resource | Usually no | Typically a business or routing result. |
| HTTP 409 from version conflict | Do not retry verbatim | Re-read fresh state and resolve conflict. |
| HTTP 500 | Depends on contract | Server may have performed side effects before failing. |

HTTP status codes alone are insufficient to decide on retries. Inspect the operation, response body, `Retry-After`, specific error, and the likelihood that side effects already happened.

### Retry only with an explicit policy

A retry policy should define:

- Which errors are retryable.
- Total attempt count, including the initial attempt or only retries.
- Wait duration between attempts.
- Overall operation deadline.
- Per-attempt timeout.
- How `Retry-After` is handled.
- Total retry caps to prevent cascading load.
- Whether the same idempotency key is preserved across all attempts.

Without these bounds, retries can overload an already struggling service even further.

## 6. Exponential backoff and jitter

Immediate repeated retries after errors can trigger a burst of requests. Exponential backoff increases wait time with failure count.

A basic formula:

\[
d_n = \min(d_{\max}, d_0 \times 2^{n-1})
\]

Where:

- \(d_0\) is the initial delay.
- \(n\) is the retry attempt number, starting at 1.
- \(d_{\max}\) is the maximum delay.

Example with a 200 ms initial delay and a 5-second cap:

| Retry attempt | Delay before jitter |
|---:|---:|
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1,600 ms |
| 5 | 3,200 ms |
| 6 | 5,000 ms (capped) |

If many clients retry on identical schedules, they can keep hammering the server in synchronized waves. **Jitter** adds randomness to spread out the load.

A common approach is full jitter:

\[
wait_n \sim Uniform(0, d_n)
\]

That is, the actual wait duration is chosen randomly between 0 and the computed backoff value. Another option is equal jitter, combining half a fixed delay with half a random delay. Pick one algorithm and apply it consistently across the system.

### Honoring `Retry-After`

If the server returns `Retry-After`, the client should treat it as guidance on when to try again. The header may specify seconds or an HTTP-date. Clients must handle valid values, operation deadlines, and their own limit policies.

Do not retry earlier than the server requested simply because local backoff is shorter. If `Retry-After` exceeds the total deadline, the operation may finish with a pending state or retryable-later error rather than holding the request open.

## 7. Timeouts, deadlines, and retry budgets

Timeout is the maximum time to wait for a single call. Deadline is the final timestamp by which the entire operation is still allowed to complete. An operation with three attempts, each with a 2-second timeout and 1-second backoff, can take longer than 7 seconds due to DNS, connection setup, and overhead.

Propagate deadlines or time budgets across services so downstream services do not keep working after the caller has timed out.

Example:

~~~text
Operation deadline: 5 seconds
  attempt 1: 1.5s timeout
  backoff:   200 ms
  attempt 2: max 1.5s timeout
  backoff:   400 ms
  attempt 3: remaining time
~~~

This is an illustrative schedule; each attempt's timeout must be derived from remaining time rather than summing past the deadline.

A **retry budget** limits the ratio or volume of retries a client/service may generate within a time window. Once the budget is exhausted, new requests fail fast or move to a queue. This prevents retry amplification during widespread outages.

### Circuit breakers are not retries

- Retries re-attempt an operation after transient errors.
- Circuit breakers temporarily pause calls to a repeatedly failing dependency.
- Rate limiters cap request rates.
- Bulkheads isolate resources so one dependency cannot exhaust all workers/threads/connections.

These mechanisms can work together. Avoid stacking retries inside retries across multiple layers without a shared budget. For example, 3 client retries times 3 API gateway retries times 3 service retries can generate dozens of calls to a downstream dependency.

## 8. Natural idempotency and key-based idempotency

Some operations have naturally idempotent semantics:

~~~http
PUT /users/42/preferences
Content-Type: application/json

{"language":"vi","theme":"dark"}
~~~

`PUT` expresses setting a resource's state to specific content. Resending the same request keeps the same preferences state, provided the server implements the semantics properly and emits no unintended duplicate side effects outside the contract.

`DELETE` typically also has idempotent semantics: deleting an already deleted resource causes no further resource state change. Responses across calls may differ—for example, 204 first and 404 later—yet the state effect remains equivalent.

`POST` typically creates resources or runs commands and is not naturally idempotent:

~~~http
POST /orders
Content-Type: application/json

{"productId":"P-100","quantity":1}
~~~

Resending the request can create another order. For `POST` operations needing safe retries, APIs commonly use an **Idempotency-Key**:

~~~http
POST /payments
Idempotency-Key: 6f1c2c90-7e8b-4b5e-9c31-2f6b2a2e5c10
Content-Type: application/json

{"orderId":"O-100","amount":250000}
~~~

The client generates a key for one payment intent and keeps that same key across retries. Each new logical operation must have a new key.

## 9. Designing `Idempotency-Key`

An idempotency key identifies a logical operation, not an individual HTTP transmission.

A solid contract must specify:

- **Generation source:** client or server creates the key; keys must be collision-resistant within their scope.
- **Scope:** is the key unique per tenant, account, endpoint, or operation type?
- **Payload binding:** must the same key carry the same payload?
- **Retention period:** how long is the key kept before expiring?
- **Duplicate outcome:** do duplicate requests receive the cached response, an in-progress status, or a conflict error?
- **Concurrency:** if two requests with the same key arrive simultaneously, only one may execute side effects.
- **Failure recovery:** if the process stops mid-execution, what state is the key record in and how is it recovered?

### Same key with different payload

If a client sends the same key but changes `amount` or `orderId`, the server should not silently return the old result or process it as a new operation. Contracts usually return a conflict error because a key is already bound to a different payload.

Servers can store a hash of the canonicalized request:

~~~text
request_hash = SHA-256(canonicalized operation payload)
~~~

Canonicalization must be deterministic: field ordering, encoding, decimal formatting, defaults, and non-business fields must be normalized consistently. Do not hash raw JSON strings arbitrarily if key ordering or whitespace can vary without altering meaning.

### Key retention period

If an idempotency record is purged too early, a late retry may be treated as a brand-new operation and duplicate side effects. Retention must exceed the maximum retry and redelivery window while matching business policies. For critical payments or transactions, longer deduplication retention or unique business references may be required.

## 10. Storing idempotency records and protecting with unique constraints

An idempotency table can store scope, key, request hash, status, and result. The example below uses PostgreSQL's `JSONB` type; other DBMSs can use `JSON` or equivalent text types:

~~~sql
CREATE TABLE idempotency_record (
    tenant_id       VARCHAR(100) NOT NULL,
    operation_name  VARCHAR(100) NOT NULL,
    idempotency_key VARCHAR(200) NOT NULL,
    request_hash    VARCHAR(128) NOT NULL,
    status          VARCHAR(20) NOT NULL,
    response_code   INTEGER,
    response_body   JSONB,
    resource_id     VARCHAR(100),
    created_at      TIMESTAMP NOT NULL,
    expires_at      TIMESTAMP,
    PRIMARY KEY (tenant_id, operation_name, idempotency_key)
);
~~~

A database unique key is essential defense against concurrent requests. Checking "does it exist" with `SELECT` followed by `INSERT` is insufficient: two transactions can both read no existing record and both execute the operation.

A simple flow within a single database transaction:

1. Attempt to insert the idempotency record with key and request hash.
2. If insertion succeeds, this transaction owns the operation.
3. Perform business updates in the same transaction.
4. Save the resource ID and replayable response.
5. Commit the record together with business changes.
6. If the key already exists, compare request hashes and return the stored result or in-progress status.

When the transaction rolls back, both the new record and business updates within that transaction roll back. Upon commit, retries find the stored outcome.

### Handling database contention

Use `INSERT` with a unique constraint and handle unique violations, or use DBMS-appropriate upsert syntax. Do not rely on application-level check-then-act without atomic locks/constraints.

Depending on the DBMS and isolation level, a duplicate request may wait for the first transaction to commit before seeing a conflict. Then the server re-reads the completed record. If the first transaction rolled back, the second request may become the owner processing the operation.

## 11. Idempotency states and crash handling

An operation may require states such as:

~~~text
NEW
 |
 v
IN_PROGRESS
 |          \
 v           v
COMPLETED   FAILED_RETRYABLE
                |
                v
             IN_PROGRESS

IN_PROGRESS -> FAILED_FINAL
~~~

Meaning:

- `NEW`: no operation record yet.
- `IN_PROGRESS`: a worker has claimed execution ownership.
- `COMPLETED`: business outcome committed and replayable.
- `FAILED_RETRYABLE`: transient failure; may continue per policy.
- `FAILED_FINAL`: terminal failure; same key receives the determined error outcome or terminal state per contract.

Not every API needs to persist all these states. When the record and business updates sit inside one short transaction, intermediate states might never be committed. When processing spans longer durations or external calls, durable state modeling, leases/locks, and recovery mechanisms are required.

### Two concurrent requests with the same key

The server must define what happens to the second request:

- Wait for the first request to finish and return the saved result.
- Return `202 Accepted` or an equivalent in-progress response.
- Return a conflict/retryable response asking the client to retry later.

Never let two requests both execute side effects before recording the idempotency entry. Unique constraints or atomic claims must run before any side effects.

### Worker crashes while `IN_PROGRESS`

If an `IN_PROGRESS` record is committed before execution, a worker can crash and leave the record stuck. A `lease_until`, owner token, or heartbeat is needed so another worker can take over after a safe interval. Takeover must still ensure the operation does not execute twice in external systems; a local idempotency record alone cannot solve every crash window.

## 12. Database transactions do not cover external side effects

An SQL transaction guarantees atomicity for changes within the same database. It does not automatically roll back:

- A charge accepted by a payment provider.
- An email sent by an SMTP server.
- A message accepted by a broker.
- A file uploaded to object storage.
- A command sent to a partner system.

Example:

~~~text
BEGIN DATABASE TRANSACTION
  insert order
  call payment provider
  update order as PAID
COMMIT
~~~

If the payment provider charged successfully but the database transaction rolls back, the system can end up with money collected while the order is not marked `PAID`. Holding database transactions open during network calls also extends locks and does not create distributed atomicity.

Good designs separate transaction boundaries, assign operation identities in each system, and establish recovery mechanisms when one step succeeds and another fails.

## 13. Idempotency when calling payment providers or external APIs

If the provider supports idempotency keys, use a stable key for the same payment intent and pass the same key on retries.

~~~text
Order service
   |
   | create payment with key K
   v
Payment provider
   |
   | response lost
   v
Order service retries with same key K
   |
   v
Provider returns existing payment result
~~~

Do not generate a new key on every retry. Generating a new key tells the provider it is a different payment.

Practical guidelines:

- Derive the key from a stable operation ID or payment attempt ID.
- Never reuse the same key for two distinct charges.
- Persist the provider reference and known status.
- On timeout, query operation status by provider reference/key if the API supports it.
- If the provider lacks idempotency support, design reconciliation; never assume retrying `POST` is safe.
- Read the provider's key retention and uniqueness scope policies; keys may only be retained for a limited period.

## 14. Idempotent consumers for message brokers

Under at-least-once delivery, a broker can deliver the same message multiple times. Consumers should store processed message markers and apply business updates in the same transaction.

Example inbox table:

~~~sql
CREATE TABLE processed_message (
    consumer_name VARCHAR(100) NOT NULL,
    message_id    VARCHAR(200) NOT NULL,
    processed_at  TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, message_id)
);
~~~

Processing flow:

1. Receive a message with a stable `message_id`.
2. Within one database transaction, insert the message ID into `processed_message`.
3. If inserting a new row succeeds, apply business updates.
4. Commit both the processed marker and business updates.
5. After commit, ACK the message to the broker.
6. If the message ID already exists, skip business effects and ACK the duplicate.

If the consumer updates business state first and records the processed marker in a separate transaction, the process can crash between steps. Message redelivery would apply the business update again.

### Why ACK after commit?

If you ACK before commit and the process crashes, the broker may never redeliver the message even though business changes were not saved. If you commit before ACK and the process crashes, the broker may redeliver; the inbox marker lets the consumer recognize the duplicate and skip reapplying changes.

This exemplifies at-least-once delivery paired with an idempotent consumer.

## 15. Transactional Outbox solves dual-write

A common mistake is updating the database and then publishing an event:

~~~text
1. Commit order in database.
2. Publish OrderCreated to broker.
~~~

If the process dies after step 1 before step 2, the database has the order while the broker never receives the event. If you publish first and the database rolls back, consumers receive an event for a non-existent order.

Transactional Outbox writes business changes and the event into the same database transaction:

~~~sql
BEGIN;

INSERT INTO orders(id, status)
VALUES ('O-100', 'CREATED');

INSERT INTO outbox_event(event_id, aggregate_id, event_type, payload, created_at)
VALUES (
    'E-100',
    'O-100',
    'OrderCreated',
    '{"orderId":"O-100"}',
    CURRENT_TIMESTAMP
);

COMMIT;
~~~

A relay/worker reads the outbox and publishes events to the broker:

~~~text
Application transaction
   |                         |
   v                         v
Order table             Outbox table
   \                         /
    \---- same transaction -/
                 |
                 v
           Outbox relay
                 |
                 v
               Broker
                 |
                 v
         Idempotent consumer
~~~

Outbox guarantees business changes and event-emission intent are stored together. It does not by itself guarantee the broker receives events strictly once. The relay can publish successfully and crash before marking the event sent; on restart, it may publish duplicates. Consumers still need deduplication by event ID.

### Outbox states and relay operations

An outbox record typically carries an event ID, aggregate ID, event type, payload, `created_at`, and delivery metadata. The relay can use polling or CDC (Change Data Capture). Define:

- How records are claimed so multiple relays do not process the same batch.
- How retries work when the broker is unavailable.
- How records are marked sent after broker acknowledgement.
- How poison events or invalid payloads are handled.
- How per-aggregate event ordering is preserved if required by the domain.
- Retention/archival policies for sent outbox rows.

Do not delete events before receiving publish confirmation per the broker contract. Equally, do not retain outbox rows indefinitely without archival/retention policies.

## 16. Message ordering, versions, and idempotency

Idempotency prevents applying the same message multiple times, yet does not by itself solve out-of-order delivery.

Example:

~~~text
Order version 4: status = PAID
Order version 5: status = SHIPPED
~~~

If a consumer receives version 5 first and then receives version 4 again, deduplicating purely by message ID can still regress status back to `PAID`.

Use sequence/version guards:

~~~sql
UPDATE order_projection
SET status = :new_status,
    version = :incoming_version
WHERE order_id = :order_id
  AND version < :incoming_version;
~~~

Or require the next version to equal `current_version + 1` if skipping events is disallowed. Upon detecting a gap, the consumer may wait, retry, reload the aggregate, or request a replay depending on architecture.

Idempotency and ordering are two distinct contracts:

- Idempotency handles repetition of the same operation/message.
- Ordering/versioning protects sequence and freshness of state transitions.

## 17. Sagas and compensation are not rollback

A business process can span multiple services and multiple databases. No single ACID transaction covers all of them. A Saga splits the flow into local transactions; when a step fails, the system executes compensating actions for previously completed steps.

Trip booking example:

~~~text
Reserve seat
     |
     v
Charge payment
     |
     v
Issue ticket
~~~

If charging payment succeeds but issuing the ticket fails, the system can invoke `refund payment` and `release seat`. Refunding is a new transaction, not a rollback of the charge transaction.

Compensation also requires idempotency. If a worker retries a refund, the provider or payment service must recognize the same refund operation so it does not refund twice. A saga step usually needs its own operation ID and durable state to resume after crashes.

Compensation does not always reverse effects completely. An already-sent email cannot be recalled; a notification may require sending a correction. Saga design must define feasible compensating actions and acceptable final states.

## 18. Example idempotent order-creation API

An order creation endpoint can accept an `Idempotency-Key`:

~~~http
POST /orders
Idempotency-Key: order-request-7f3a
Content-Type: application/json

{
  "customerId": "C-42",
  "productId": "P-100",
  "quantity": 2
}
~~~

Proposed contract:

- Key is scoped by tenant and operation `POST /orders`.
- Same key and same payload return the same order ID.
- Same key with different payload returns conflict.
- Two concurrent requests with the same key create only one order.
- Success results are stored so retries receive the replay.
- Validation failures before accepting the operation need not consume the key, depending on contract; if a terminal error result was recorded, repeats must receive the same result.

Pseudo-code:

~~~java
public CreateOrderResult createOrder(
        TenantId tenant,
        String idempotencyKey,
        CreateOrderCommand command) {

    String requestHash = hashCanonicalCommand(command);

    return transactionTemplate.execute(status -> {
        IdempotencyClaim claim = idempotencyStore.claim(
            tenant,
            "POST:/orders",
            idempotencyKey,
            requestHash
        );

        switch (claim.state()) {
            case PAYLOAD_MISMATCH -> {
                throw new IdempotencyConflictException();
            }
            case COMPLETED -> {
                return claim.savedResult();
            }
            case IN_PROGRESS -> {
                throw new OperationInProgressException();
            }
            case ACQUIRED -> {
                // Current request successfully claimed ownership and may proceed.
            }
        }

        Order order = orderRepository.save(
            Order.create(command)
        );

        CreateOrderResult result =
            CreateOrderResult.from(order);

        idempotencyStore.complete(claim, result);
        return result;
    });
}
~~~

This is illustrative pseudo-code. Claiming must be implemented via an atomic database operation, such as an insert backed by a unique constraint, properly handling contention. Never replace it with an unlocked `SELECT` then `INSERT`.

If order creation must also call a payment provider or emit events, extend the design with provider idempotency keys and an outbox. Never call an external system inside a database transaction expecting database rollback to undo the external side effect.

## 19. Distinguishing retryable errors from final business outcomes

Not every error response should be stored as a terminal result. Examples:

- Missing required field: validation error returned immediately; client must fix payload.
- Insufficient stock: may be a final business failure at that moment, or retryable later if the contract permits.
- Provider timeout: outcome unknown; keep operation state and query/resume with the same key.
- Provider card decline: typically final for the current attempt; user needs another payment method.
- Database deadlock: transaction can be retried if everything resides in the transaction with no external side effects.

For operations with unknown outcomes, do not mark `FAILED_FINAL` merely because the client timed out. The server must distinguish "failed" from "unknown outcome." States like `UNKNOWN` or `RECONCILING` may be needed when external systems accepted a request whose response is indeterminate.

## 20. Multi-layer retries and load amplification risk

A request may traverse multiple layers:

~~~text
Mobile client
    |
API gateway
    |
Order service
    |
Payment service
    |
Payment provider
~~~

If every layer retries independently without sharing deadlines and budgets, a minor outage can generate massive traffic spikes. Retries without jitter can also synchronize clients into new traffic waves.

Principles:

- Designate one primary layer responsible for retrying each operation.
- Lower layers may retry internally only when safe and sufficient deadline budget remains.
- Propagate operation IDs/idempotency keys throughout the call chain.
- Bound retry counts and total duration.
- Use circuit breakers, bulkheads, and rate limits where appropriate.
- Never retry validation, authorization, or conflict errors without addressing the root cause.
- Track total attempt counts, not only logical request counts.

## 21. Security and privacy of idempotency records

Idempotency records can contain response bodies, resource IDs, or sensitive metadata. Requirements:

- Avoid storing card numbers, secret tokens, or credentials in records unless strictly necessary.
- Encrypt or restrict read access to responses containing sensitive data.
- Scope keys by tenant/user/operation so one user cannot guess another's key and read their outcome.
- Never treat an idempotency key as an authentication mechanism; enforce authorization on every call.
- Set appropriate retention and purge/redact data per policy.
- Avoid logging full sensitive payloads merely to debug duplicates.

On repeated requests, the server must verify the current caller is authorized to view the operation's outcome. Knowing an idempotency key does not imply authorization to access the resource.

## 22. Observing and operating retries

To tell whether retries are protecting the system or amplifying outages, measure:

- Logical operation count.
- Attempts per operation.
- First-attempt vs. retry success rate.
- Retry exhaustion rate.
- Deduplicated duplicate count.
- Key conflict count due to payload mismatches.
- Operations stuck in `IN_PROGRESS` too long.
- End-to-end latency from first attempt to completion.
- Circuit breaker open rate and retry budget exhaustion.
- Age of oldest unsent outbox record and inbox backlog.

Logs should include correlation IDs, operation IDs, masked or hashed idempotency keys, attempt numbers, and dependency names. Do not log raw keys or sensitive payloads if they could grant access to data.

Metrics must distinguish request attempts from logical operations. Counting only HTTP requests can make traffic look surging even when business operations remain flat; conversely, silently handled duplicates may go unnoticed without dedicated metrics.

## 23. Testing retries, duplicates, and idempotency

Testing a single happy-path call is insufficient. Simulate failure windows:

### Testing repeated calls with the same key

- Send the initial request and verify success.
- Resend the same key and same payload.
- Verify the same resource ID or stored result is replayed.
- Verify only one business side effect occurred.

### Testing key and payload conflicts

- Send the same key with a different payload.
- Verify the server returns a conflict error per contract.
- Verify no second resource or side effect was created.

### Testing concurrency

- Send multiple concurrent requests with the same key.
- Verify only one request claims ownership.
- Remaining requests receive either the saved outcome or in-progress status.
- Verify database unique constraints genuinely protect under race conditions.

### Testing crash windows

- Process terminates after claiming the key but before completing.
- Database transaction rolls back.
- Process terminates after commit but before sending response.
- Relay publishes an event and crashes before marking sent.
- Consumer commits business updates and crashes before ACK.
- Message is redelivered by the broker.

Each scenario needs a clear expected outcome: resume, replay old response, retry safely, reconcile, or escalate.

### Testing retry policy

- Retry only errors classified as transient.
- Backoff increases properly with jitter.
- `Retry-After` is honored.
- Does not exceed deadlines or retry budgets.
- Does not produce unbounded nested retries.
- Cancellation/interrupt stops retries per contract.

Fault injection and integration tests using simulated/real databases, brokers, and providers test failure windows that simple unit tests cannot reproduce.

## 24. Process for designing safely retryable operations

1. **Define business intent:** what does the operation represent and what is its observable effect?
2. **Assess natural idempotency:** does it set a target state or create/increment/decrement a value?
3. **Identify the operation:** choose an operation ID or idempotency key stable across attempts.
4. **Bind payload:** require the same key to match the same business content; specify mismatch handling.
5. **Choose deduplication point:** database unique constraint, inbox table, provider key, or unique business reference.
6. **Define transaction boundaries:** which data commits atomically in the same database?
7. **Guard external side effects:** use provider idempotency, outbox, inbox, or sagas.
8. **Classify errors:** transient, permanent, conflict, or unknown outcome.
9. **Design retry policy:** max attempts, backoff, jitter, timeouts, deadline, `Retry-After`, and budget.
10. **Design recovery:** handle stale `IN_PROGRESS`, crash windows, reconciliation, and compensation.
11. **Observe:** measure operations, attempts, duplicates, retry exhaustion, and backlogs.
12. **Test:** run repeats, concurrency, dropped responses, crashes, and redeliveries.

## Key takeaways

Retry is the retransmission mechanism; duplicate execution occurs when one intent is processed multiple times; idempotency is the property ensuring repetitions create no extra business effects. You cannot infer the server did not process a request from a client timeout alone. Keep operation IDs/idempotency keys stable, guard claiming with unique constraints or transactions, persist and replay results, and deduplicate messages at consumers. For out-of-database side effects, use provider idempotency, transactional outbox/inbox, or sagas; retries require error classification, backoff, jitter, deadlines, and budgets. Exactly-once only has meaning within a specific guarantee scope, so practical designs typically rely on at-least-once delivery alongside idempotent processing steps.
