# Idempotent Operations, Idempotency Keys, and Handling Unknown Outcomes

In a distributed system, a client sends a request to create an order or make a payment. The server finishes processing and writes the data successfully, yet the response is lost in transit. The client only sees a timeout and therefore does not know whether the transaction completed. If it resends the request as a brand-new operation, the system may create two orders or charge twice. If it does not resend, the client may miss a transaction that actually succeeded.

This is an **unknown outcome**: the caller lacks sufficient evidence to conclude whether the operation succeeded or failed. A timeout does not prove the server failed to execute the operation. A fault-tolerant system must be designed so that requests can be safely resent, concurrent duplicates do not cause repeated side effects, and the final state can be looked up or reconciled.

Three tightly linked techniques address this:

- **Idempotent operation:** executing the same intent again causes no additional change to business outcome after the first execution.
- **Deduplication / idempotency key:** identifying repeat submissions belonging to the same intent so the system applies the side effect only once and can replay the stored result.
- **Handling unknown outcomes:** looking up status, retrying with the same identifier, or reconciling to determine whether the operation was applied.

This lesson belongs to fault tolerance in computer systems: networks can drop packets, processes can stop mid-flight, messages can be delivered multiple times, and components may disagree on whether an operation completed. Good design treats retries and duplicate messages as normal occurrences.

## 1. Why can a request be executed multiple times?

### A timeout only tells the caller it has not received a response

Suppose a client sends a `POST /payments` request:

~~~text
Client                 Payment service
  |                           |
  |---- create payment ------>|
  |                           | validate request
  |                           | write transaction to DB
  |                           | commit succeeded
  |<--- response 201 ----------X  response lost
  |
  | timeout
~~~

The client cannot distinguish at least three scenarios:

1. The request never reached the server.
2. The server received it but had not executed it yet or failed before commit.
3. The server committed successfully, but the response was lost or the client disconnected.

If the client retries, the server may receive a duplicate of the request. This situation is not necessarily a client bug; retries can come from HTTP libraries, proxies, load balancers, message brokers, workers, or a user clicking a button multiple times.

### Sources of duplicate requests

- Client retries after a timeout or disconnect.
- User clicks a submit button multiple times.
- Mobile app resends when switching between Wi-Fi and cellular networks.
- Proxy or library auto-retries on transient errors.
- Message broker redelivers a message when the consumer did not acknowledge in time.
- Worker restarts after processing finishes but before recording ACK.
- Two workers pick up the same job due to lease expiration or distribution mechanisms.
- A task is recovered from a queue after a process dies.

Thus, assuming "every request arrives exactly once" is rarely suitable for fault-tolerant systems. Safe handling must be built for situations where the same intent appears multiple times.

## 2. What is an idempotent operation?

In mathematics, a function \(f\) is idempotent if:

\[
f(f(x)) = f(x)
\]

In software, an operation is considered idempotent when executing the same intent multiple times yields a business effect equivalent to executing it once. Subsequent calls produce no additional state changes beyond what the first call established.

### Idempotency examples

| Operation | Idempotent? | Explanation |
|---|---|---|
| Set order status to `CANCELLED` | Yes, if it is a valid state assignment | Resending keeps the order in cancelled state. |
| Set shipping address to a specific value | Yes | Resending the same value does not create extra addresses. |
| Read account details | Yes regarding write effects | Reading repeatedly does not alter business data. |
| Increment balance by 100 units | No | Each execution increases the balance further. |
| Create a new order | Usually no | Each call can create a distinct order. |
| Send notification email | Usually no | Each send produces another email. |
| Set flag `enabled = true` | Yes | Setting true multiple times results in the same state. |

An important point is that **idempotency does not mean every call must return byte-for-byte identical responses**. A state-setting API might return `200 OK` on the first call and `already enabled` on the next, while the final business effect remains identical. The API contract should specify the semantics of both the operation and its responses.

### Distinguishing idempotency from having no side effects

An idempotent operation can still have auxiliary side effects such as writing logs, incrementing metrics, or updating last-access timestamps. The key question is which business side effects must not be duplicated. For instance, setting an order to `CANCELLED` multiple times may leave the order state unchanged, yet if each call triggers a refund, the system is still broken.

Therefore, clearly define the scope of idempotency:

- Does the resource state remain unchanged?
- Are monetary amounts, quantities, or allocations modified again?
- Are notifications, emails, webhooks, or downstream tasks re-emitted?
- Do external systems receive the same action multiple times?

### Idempotency in HTTP

Under HTTP semantics, `GET`, `HEAD`, `PUT`, and `DELETE` are defined as idempotent with respect to their intended effect on the target resource; `POST` is generally not guaranteed idempotent. However, this does not mean all implementations lack auxiliary side effects, nor that clients can blindly retry any request.

- `PUT /users/42` setting name and address to specific values can be idempotent.
- `DELETE /users/42` can be idempotent if the final state is that the resource no longer exists.
- `POST /orders` usually creates a new resource, so retrying may create a second record.
- `POST /payments` can be designed to be idempotent at the business level using an idempotency key.

Do not rely solely on the HTTP method name. Check the endpoint's contract and the side effects it produces.

## 3. Idempotency key: identifying a business intent

An **idempotency key** is an identifier generated by the client or issued by the system and sent along with every attempt to carry out the same intent. The server uses this key to distinguish a new request from one that has already been processed.

Example:

~~~http
POST /payments HTTP/1.1
Content-Type: application/json
Idempotency-Key: 8f0d1c4e-6a1b-4d18-ae92-72c4a9d7b2e1

{
  "order_id": "ORD-2048",
  "amount": 125000,
  "currency": "VND"
}
~~~

If the client times out and resends the same request for the same transaction, it must reuse that exact key. The server looks up the key and returns the recorded outcome rather than creating a new payment.

### One key represents one intent, not one transmission

Suppose a user clicks the "Pay" button once, the network fails, and the app retries three times. All three requests must carry the same key. If the user deliberately creates a new payment transaction, that is a new intent and requires a different key.

The key can be a hard-to-guess random UUID, or an identifier derived from the business system. Do not use a single constant value across all requests for a user.

### Uniqueness scope of a key

A key string might collide across different users or endpoints. Therefore, servers typically scope uniqueness by a tuple:

`(tenant/account, operation/endpoint, idempotency_key)`

For example, key `abc-123` from account A when creating a payment must not be confused with the same key from account B or from a refund operation. Key scoping must be consistent across all service instances.

### Binding the key to a request fingerprint

The server should also store a **request fingerprint**, computed from business-significant fields such as account, operation type, resource, amount, and currency.

When the same key reappears:

- If the fingerprint matches, it is likely a retry of the same intent.
- If the fingerprint differs, the client reused the key for a different request; the server should reject it rather than returning the old transaction's outcome or executing a new one.

Example: key `K1` is first used to pay 125,000 VND for order A. If key `K1` is later sent with 250,000 VND or order B, the server should return a conflict error such as `409 Conflict` per the API contract.

Hashing the raw JSON verbatim is not strictly necessary: property ordering, whitespace, or non-significant fields may differ. Canonicalize business fields before computing the fingerprint, and use an appropriate hash function if storing sensitive payloads verbatim is undesirable.

## 4. What should a deduplication record store?

An idempotency store usually maintains one record per key within the chosen scope.

| Field | Purpose |
|---|---|
| `scope` | Partitions by tenant, account, or operation type. |
| `idempotency_key` | Identifies the business intent. |
| `request_hash` | Detects key reuse with different content. |
| `state` | Status such as `IN_PROGRESS`, `COMPLETED`, or `FAILED`. |
| `owner_token` | Identifies the active worker when using a lease. |
| `fence` | Monotonically increasing generation number to prevent stale workers from overwriting newer results. |
| `response_status` | Status code that can be replayed to the client. |
| `response_body` or `result_ref` | Response payload or reference to the created resource. |
| `created_at`, `updated_at` | Tracks processing timestamps. |
| `expires_at` | Time when the record can be purged per retention policy. |

Not every system needs every field. For an update operation within the same database, a unique key, fingerprint, and result reference may suffice. For long-running work or multiple workers, processing state, leases, and fencing tokens are needed.

Avoid storing secrets or unnecessary payment card data in deduplication records. If caching responses for replay, restrict stored fields, enforce read access control, and limit retention time.

## 5. Deduplication must be atomic

A common mistake is checking the key and then performing the operation in two non-atomic steps:

~~~text
if key does not exist yet:
    execute payment
    write key to store
~~~

Two workers can both pass the check before either writes the key:

~~~mermaid
sequenceDiagram
    participant A as Worker A
    participant DB as Idempotency store
    participant B as Worker B
    A->>DB: Check key K: not found
    B->>DB: Check key K: not found
    A->>DB: Create payment
    B->>DB: Create payment
    A->>DB: Write key K
    B->>DB: Write key K
~~~

As a result, two side effects can occur before the deduplication record is written. Simply adding a `SELECT` before an `INSERT` does not solve the race condition.

### Using a unique constraint to arbitrate

The data store must enforce a unique constraint on the key scope. Conceptual SQL example:

~~~sql
CREATE TABLE idempotency_records (
    scope            TEXT NOT NULL,
    idempotency_key  TEXT NOT NULL,
    request_hash     TEXT NOT NULL,
    state            TEXT NOT NULL,
    response_status  INTEGER,
    response_body    TEXT,
    created_at       TIMESTAMP NOT NULL,
    updated_at       TIMESTAMP NOT NULL,
    expires_at       TIMESTAMP,
    PRIMARY KEY (scope, idempotency_key)
);
~~~

Two workers attempting to insert the same key are arbitrated by the database via its primary key / unique constraint. Only one insert can win. The other worker reads the existing record and proceeds based on its state.

The unique constraint must live in a store shared across all instances. An in-memory map inside each server cannot deduplicate cluster-wide because two servers do not share the same map and state is lost on process restart.

### When the side effect and record live in the same database

If the business mutation and the idempotency record can reside in the same transaction, the design is simple and strong:

1. Begin transaction.
2. Insert the idempotency record with the unique key.
3. If the key already exists, read the stored state and result.
4. If the key is new, validate business preconditions.
5. Create or update the resource.
6. Save the return result and mark `COMPLETED`.
7. Commit transaction.

Conceptual pseudocode:

~~~text
BEGIN TRANSACTION

INSERT idempotency_record(scope, key, request_hash, state)
VALUES(account, key, hash, 'IN_PROGRESS')
ON CONFLICT DO NOTHING

if insert created no row:
    record = SELECT record by scope and key
    if record.request_hash != hash:
        ROLLBACK
        return 409 Conflict
    if record.state == 'COMPLETED':
        COMMIT
        return stored result
    handle in-progress state per policy

result = create or update business data
UPDATE idempotency_record
SET state = 'COMPLETED', response = result
COMMIT
return result
~~~

This illustrates logical flow, not runnable SQL verbatim. `ON CONFLICT` syntax, row-count retrieval, isolation levels, and conflict behavior depend on the database engine.

If the transaction rolls back, both the business mutation and the new record roll back; retries can try again. If the commit succeeds but the response is lost, a retry finds the `COMPLETED` record and returns the old result. Because both parts commit together, the state "resource created without saving the key" does not occur within the same transaction.

In this short-transaction model, the uncommitted `IN_PROGRESS` row is typically invisible to other requests. If a second request inserts the same key, the unique constraint forces the insert to wait for the first transaction to resolve: if the first commits, the second reads `COMPLETED`; if the first rolls back, the second can claim creation of the record. This serializes two requests without holding a separate distributed lock.

Avoid committing a separate `IN_PROGRESS` record before updating business data when the whole operation fits in a short transaction. Splitting transactions creates a crash window that can leave an in-progress record with no outcome; when long-running work is necessary, use an explicit lease and recovery model.

For long tasks or external service calls, it is often necessary to commit an `IN_PROGRESS` claim in a short transaction so other requests can see the running state. The worker then executes the work, uses a lease to recover if the worker dies, and conditionally updates the result using an owner/token. Do not hold a database transaction open while waiting on the network.

## 6. Handling two concurrent requests with the same key

When two requests with the same key arrive almost simultaneously, the server needs a clear contract for the later request.

Common options:

- **Wait for the first outcome:** the second request waits for the first record to finish and receives its result.
- **Return in-progress status:** return `202 Accepted` or `409 Conflict` with status details and retry/lookup guidance per API contract.
- **Return completed outcome:** if the record is already `COMPLETED`, replay the stored status/body.

Never let the second request execute the side effect in parallel. The `IN_PROGRESS` state must be created or claimed atomically, such as via an insert with a unique constraint or a conditional update.

### Simple state machine

~~~mermaid
stateDiagram-v2
    [*] --> IN_PROGRESS: key claim succeeded
    IN_PROGRESS --> COMPLETED: result committed
    IN_PROGRESS --> FAILED: terminal failure confirmed
    IN_PROGRESS --> IN_PROGRESS: lease renewed
    FAILED --> IN_PROGRESS: retry permitted / reclaimed
    COMPLETED --> [*]: replay result
~~~

State meanings must be specified:

- `IN_PROGRESS`: a worker currently owns or is executing the intent.
- `COMPLETED`: the business effect has committed and the outcome can be replayed.
- `FAILED`: the operation is confirmed failed; distinguish terminal errors from retryable ones.
- `UNKNOWN` or equivalent: could not yet verify whether the side effect occurred; must not be treated as failed to immediately spawn a new transaction.

Some systems do not need a separate `FAILED` state if errors roll back completely. However, with external integrations, an indeterminate state often needs to be persisted to drive reconciliation.

## 7. Idempotency keys, leases, and fencing tokens

Idempotency keys and distributed locks are related but not identical concepts.

- **Idempotency key** identifies the same intent and enables result replay.
- **Distributed lock** temporarily grants a worker permission to process a resource or task.
- **Unique constraint** is a durable rule in the data store preventing two records with the same identifier.

A Redis lock with a TTL can reduce concurrent execution, but by itself is insufficient proof that a side effect occurred only once.

### The expired lease problem

Suppose worker A acquires a 30-second lock but pauses longer due to GC or network stalls. The lock expires and worker B acquires a new lock. Later A resumes. If A is still permitted to write results, both A and B could mutate the resource.

### Fencing tokens

A fencing mechanism issues a monotonically increasing generation number each time ownership is granted:

1. Worker A receives token 41.
2. A's lease expires; worker B receives token 42.
3. The storage system accepts writes only with a token newer than the current generation per the chosen rule.
4. When A returns with token 41, its write is rejected because the token is stale.

Fencing only works if the target resource checks the token. If a worker calls an external API that does not understand fencing tokens, an idempotency key or protection at the target service itself is required.

### Avoid holding locks across network waits when possible

A worker might hold a lock while calling an external service for several seconds. This extends lock hold time and blocks other requests. For long tasks, it is usually better to:

- Claim a job record in a short transaction.
- Write owner, lease deadline, and fencing generation.
- Perform the external call with a stable idempotency key.
- Renew the lease while ownership remains valid.
- Persist the outcome via conditional update on owner/token.
- Let a recovery worker take over once the lease expires.

Leases help detect workers that may have died; fencing and target-side idempotency prevent stale workers from causing side effects after ownership has moved.

## 8. Unknown outcomes: a timeout is not a failure

When a client sends a request and receives no response, the client does not know whether the server committed. This state differs from an error confirmed prior to execution.

### Classifying outcomes

| Observed outcome | What can be concluded | Appropriate action |
|---|---|---|
| Client receives success response with transaction ID | Server confirmed completion per API contract. | Store result and do not create a new intent. |
| Server returns a deterministic error prior to side effects | Operation was not applied per contract. | Fix data or retry per policy. |
| Client times out after sending request | Unknown whether the server executed it. | Look up status or retry with the same key. |
| Connection drops before request was sent | Server likely did not act, though the exact break point must be known. | Retrying with the same key remains safe. |
| Server reports `IN_PROGRESS` | Intent is currently executing or awaiting recovery. | Wait, poll status, or retry with the same key. |
| Server reports `COMPLETED` | Outcome was already recorded. | Reuse the stored outcome. |
| External system times out after receiving request | External side may have committed. | Look up via external reference or resend with the same idempotency key if supported. |

### Timeout handling workflow

~~~mermaid
flowchart TD
    A["Send request with key K"] --> B{"Deterministic result received?"}
    B -->|Yes| C["Save result per contract"]
    B -->|No / timeout| D["Keep key K unchanged"]
    D --> E["Look up status by K"]
    E --> F{"Status"}
    F -->|COMPLETED| G["Use stored result"]
    F -->|IN_PROGRESS| H["Wait or poll again"]
    F -->|Confirmed FAILED| I["Handle error / retry per policy"]
    F -->|Not found / UNKNOWN| J["Retry with K or reconcile"]
    H --> E
~~~

A client must not generate a new key merely because an earlier request timed out. A new key can cause the server to treat the retry as a completely different intent and repeat the side effect.

### Status lookup

An API can provide an endpoint such as:

~~~http
GET /operations/by-idempotency-key/8f0d1c4e-6a1b-4d18-ae92-72c4a9d7b2e1
~~~

The response might contain:

~~~json
{
  "key": "8f0d1c4e-6a1b-4d18-ae92-72c4a9d7b2e1",
  "state": "COMPLETED",
  "resource_id": "PAY-9831",
  "result": {
    "amount": 125000,
    "currency": "VND"
  }
}
~~~

The lookup endpoint must authenticate the same principal or tenant that owns the key. Someone who merely knows a key must not be able to read another user's payment result.

Status should be read from the authoritative store or a source with sufficiently strong consistency. If querying a lagging replica, `NOT_FOUND` may only reflect replication lag; clients should not misinterpret it as proof that the operation never started.

## 9. Safe retries and backoff

Retries are necessary to overcome transient failures, but unbounded retries can amplify incidents. An overloaded service becomes even more overloaded when all clients retry immediately.

### Retry principles

- Use the same idempotency key for the same intent.
- Retry only errors likely to be transient or unknown outcomes per contract.
- Never retry indefinitely.
- Use overall timeouts and deadlines to bound duration.
- Use exponential backoff: progressively increase wait times between attempts.
- Add random jitter so clients do not retry in lockstep.
- Respect `Retry-After` if returned by the API.
- Limit retry counts and monitor retry rates.

For example, wait times can grow exponentially:

\[
t_n = \min(t_{\max}, t_0 \times 2^n) + jitter
\]

Where \(t_0\) is the initial wait, \(t_{\max}\) is the cap, and `jitter` is a random offset. Exact values must be based on service latency and SLAs.

### Do not treat all error codes alike

| Error category | Common handling |
|---|---|
| Auth/authorization error | Do not auto-retry if credentials have not changed. |
| Invalid input data | Fix data; the same bad payload will keep failing. |
| Rate limit / overload | Wait per `Retry-After` or backoff. |
| Network error / timeout | Outcome may be unknown; keep key and look up/retry safely. |
| Confirmed pre-commit transient error | Can retry with the same key. |
| Terminal business error | Persist or return failed state per contract; do not auto-create a new intent. |

Retry policies must coordinate across client, gateway, service, and message broker. If every layer retries independently multiple times, total call counts can multiply dramatically.

## 10. Transactions with external systems

Idempotency is harder when an operation spans two systems that do not share a transaction. For example, an order service writes an order to its own database and then calls an external payment gateway.

~~~text
Order service                Payment provider
     |                              |
     |---- charge order ------------>|
     |                              | record transaction
     |<--- response -----------------X connection lost
     |
     | unknown if charge succeeded?
~~~

The order service's database transaction cannot roll back funds already captured by the payment provider. Resending with a new key can trigger a second charge.

### Propagate keys end-to-end to the provider

If the provider supports idempotency keys, the order service should generate a stable key for the charge intent and reuse it across all retries. The key can be stored alongside the order/payment intent so another worker can resume if the original process dies.

If the provider does not support idempotency, use a client-generated unique reference code, query transactions at the provider, or run reconciliation. A local lock cannot prevent duplicates when the provider's response is lost.

### Transactional outbox

A common pattern is recording business state and the message to send in the same database transaction:

1. Transaction creates the order or payment intent.
2. In the same transaction, insert an outbox event with a unique event ID.
3. Commit.
4. Dispatcher reads the outbox and sends to the provider or broker.
5. If the dispatcher dies after sending but before marking sent, it may resend.
6. Consumer/provider uses the event ID or idempotency key to prevent duplicate side effects.

~~~mermaid
flowchart TD
    A["API receives request with idempotency key"] --> B["DB transaction"]
    B --> C["Save payment intent"]
    B --> D["Save outbox event with event_id"]
    C --> E["Commit in same transaction"]
    D --> E
    E --> F["Outbox dispatcher"]
    F --> G["Send event / call provider with stable key"]
    G --> H["Receive result or unknown status"]
    H --> I["Save result / retry / reconcile"]
~~~

Outbox ensures business state and message-emission intent are persisted together. It does not by itself guarantee single delivery; the dispatcher may resend. Consumers still need idempotent processing or deduplication.

### Sagas and compensation

In multi-service workflows, a single atomic transaction spanning everything is not always available. A **Saga** breaks the workflow into local steps, each paired with a compensating action if the workflow fails later.

Example: reserve inventory, collect payment, create shipment. If payment succeeds but shipment creation fails, the system can refund or cancel the reservation. Compensating actions must also carry identifiers and be idempotent; retrying a refund command must not refund twice.

Compensation is not a physical rollback: an email already sent cannot be "unsent." It is a new business action designed to bring the system back to an acceptable state.

## 11. Deduplication in message broker consumers

Many brokers guarantee *at-least-once delivery*: if a consumer does not ACK on time, the message may be redelivered. Consumers must therefore assume any event may appear multiple times.

### Inbox / deduplication table

A consumer can store processed message IDs in an inbox table:

~~~sql
CREATE TABLE processed_messages (
    consumer_name TEXT NOT NULL,
    message_id    TEXT NOT NULL,
    processed_at  TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, message_id)
);
~~~

When receiving an event:

1. Begin transaction.
2. Insert `(consumer_name, message_id)` under the unique constraint.
3. If the key already exists, treat this as a redelivery and do not repeat the side effect.
4. If the insert succeeds, apply business changes.
5. Commit the business changes and inbox record together.
6. Only ACK the message after commit.

If the consumer dies before commit, the transaction rolls back and the broker can redeliver; next time the consumer processes it. If commit succeeds but ACK is lost, the broker redelivers; the unique constraint makes the consumer skip the second side effect.

### Message IDs must be stable

Deduplication only works when all redeliveries keep the exact same message ID. If the producer generates a new ID on every retry, the consumer will not recognize them as the same intent. The ID should be created at the event origin and travel through all replays.

If the consumer calls an external system inside the DB transaction, the inbox cannot be atomic with the external side effect. In that case, an outbox, a target-side idempotency key, or reconciliation is needed.

## 12. Why must "exactly once" be stated carefully?

In distributed environments, messages can be resent and responses can be lost. A system may deliver messages at least once, at most once, or use transactions/identifiers to achieve semantics close to a single side effect within a bounded scope.

Do not conflate:

- **Exactly-once delivery:** the message is delivered to the consumer only once.
- **Exactly-once processing:** consumer code executes only once.
- **Exactly-once effect:** the observable business change happens only once.

The first two are very hard to guarantee generally in the presence of faults and retries. In practice, systems typically combine at-least-once delivery with idempotent processing, durable deduplication, and local transactions to achieve **a single business effect within a defined scope**.

For example, a consumer might execute multiple times while a unique constraint guarantees only one payment record is created. What matters is that the side effect sits in the same transaction as the deduplication marker or is protected by a key at the destination system.

No single idempotency table magically turns all external side effects into exactly-once. Email, SMS, payment gateways, and external services require their own idempotency contracts or reconciliation mechanisms.

## 13. Key retention periods and retry windows

Deleting idempotency records too early can cause an old retried request to be treated as a new intent and execute the side effect a second time.

Retention duration must consider:

- How long can clients retry?
- How long can brokers redeliver or replay events?
- How long afterward can jobs be recovered?
- How long can users resubmit requests from history?
- How long do reconciliation and incident response need to look up records?
- What do data retention and privacy regulations require?

### TTL is not the answer for every key type

For transient operations, a TTL may suffice if it exceeds the full supported retry and replay window. For financial transactions or operations requiring long-lived uniqueness, retain a business identifier or tombstone longer rather than completely deleting the deduplication marker.

If purging records is necessary, move them to cold storage or keep a minimal marker containing scope, key, fingerprint, final state, and transaction reference. Ensure cleanup never deletes `IN_PROGRESS` records or records awaiting reconciliation.

### Never reuse keys

A key used for one intent must never be reused for another intent, even after the old record expires in one component. If multiple layers have different retention periods, the old key may still exist at the provider while deleted in the calling service. That can produce inconsistent outcomes.

## 14. Designing clear idempotent APIs

An API supporting idempotency should specify:

- Which header or field carries the key.
- Whether keys are scoped by user, tenant, endpoint, or operation type.
- How requests are canonicalized and how key reuse with different payloads is handled.
- Behavior while the initial request is still processing.
- Response when the key has already completed.
- Which errors are persisted as terminal outcomes.
- Key retention period and size limits.
- How to look up status when the client receives no response.

### Example response contract

Initial call:

~~~http
HTTP/1.1 201 Created
Idempotency-Key: K-2026-00091
Location: /payments/PAY-9831

{
  "payment_id": "PAY-9831",
  "state": "SUCCEEDED"
}
~~~

Retry with the same key and same payload after completion:

~~~http
HTTP/1.1 201 Created
Idempotency-Replayed: true
Location: /payments/PAY-9831

{
  "payment_id": "PAY-9831",
  "state": "SUCCEEDED"
}
~~~

Retry with the same key but a different payload:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "error": "idempotency_key_reused",
  "message": "Key was already used for a request with different content."
}
~~~

A duplicate request arriving while the initial operation is still running can return `202 Accepted` with a status URL or `409 Conflict` per API design. What matters is that the client knows whether to wait, poll, or retry with the same key.

### Which response parts should be replayed?

If the server chooses to cache responses, store stable parts meaningful to the client: status code, body, resource ID, and certain headers like `Location`. Do not blindly replay dynamic headers such as `Date`, trace IDs, or connection-related headers. Clarify whether a replayed response represents the historical business result or a fresh snapshot of current state.

## 15. Security and privacy

An idempotency key is an identifier, not a standalone secret granting access to a transaction. Callers must still be authenticated and authorized on the resource. Guessable or leaked keys can leak data if lookup endpoints fail to verify the principal.

Important principles:

- Generate keys with sufficient entropy or use unguessable identifiers.
- Bind keys to tenant/account and operation type.
- Authenticate and authorize every lookup or retry.
- Verify fingerprints to catch key reuse with altered payloads.
- Do not log full sensitive payloads or store them in dedup records unnecessarily.
- Bound key length, payload size, and new key creation rates to prevent storage abuse.
- Set TTL and deletion policies aligned with business, audit, and privacy requirements.
- Never allow one caller to use another caller's key to retrieve a stored response.

## 16. Observability and operations

An idempotency design must be monitored as an operational component, not just request-handling code.

Useful metrics:

- New keys created.
- Requests recognized as duplicate/replay.
- Key fingerprint mismatches.
- `IN_PROGRESS` records and age of the oldest one.
- Expired leases and worker takeovers.
- Operations in `UNKNOWN` state.
- Retry counts by endpoint and error type.
- Time from start to completion or reconciliation.
- Outbox/inbox backlog count and oldest record age.
- Side effects rejected by providers due to already-used keys.

Logs and traces should include correlation IDs, partially masked or safely hashed idempotency keys, operation IDs, and external references. Avoid logging full keys if keys can be used to look up data or are sensitive.

### Meaningful alerts

- `IN_PROGRESS` records lingering beyond processing SLAs.
- Sudden spike in `UNKNOWN` counts.
- Unusual rise in duplicate rate.
- Retry rate rising simultaneously with latency or error rate.
- Outbox backlog growing continuously.
- Frequent key reuse with mismatched request hashes.
- Workers frequently taking over leases or stale fencing tokens being rejected.

Duplicates are not necessarily errors: they can prove retries are working. Alert when duplicate rates spike abnormally, results fail to replay properly, or side effects are duplicated.

## 17. Synthesis example: payment with timeout

A shopping application sends a request to pay 125,000 VND for order `ORD-2048`.

1. The client generates key `K-PAY-2048` for this payment intent.
2. The payment service authenticates the user, canonicalizes the payload, and computes the request hash.
3. The service claims the key via a unique constraint in the idempotency store.
4. Inside a transaction, the service creates the payment intent and writes an outbox event with a stable ID.
5. The transaction commits; the client times out before receiving the response.
6. The dispatcher sends the charge request to the provider with a stable key tied to the payment intent.
7. The provider executes the charge, but the response is lost.
8. The dispatcher marks the outcome as unknown and retains the job for lookup; it does not create a new payment intent.
9. A worker queries the provider by external reference or resends with the same key if the provider supports idempotency.
10. The provider returns that the charge succeeded.
11. The service updates the payment to `SUCCEEDED`, saves the outcome, and marks the operation complete.
12. The client retries with key `K-PAY-2048`; the service finds the `COMPLETED` record and returns the original payment ID.

As a result, the client can retry, workers can restart, and messages can be redelivered without creating an extra payment. This relies on the provider supporting idempotency or reliable lookup; if the provider has neither, the system must have manual/automated reconciliation workflows and cannot infer outcomes from timeouts alone.

## 18. Common misconceptions

- **Assuming a timeout means the server did not process:** the server may have committed and merely lost the response.
- **Generating a new key on each retry:** the server will treat each submission as a distinct intent.
- **Assuming check-then-insert key is enough:** two workers can pass the check together; unique constraints or atomic claims are required.
- **Assuming a Redis lock guarantees a single side effect:** leases can expire while the old worker keeps running; fencing and target-side idempotency are needed.
- **Assuming idempotency means identical byte responses:** what must be preserved is the business effect; response metadata may differ.
- **Assuming deduplicating on the client is sufficient:** proxies, brokers, workers, or other processes can also resend.
- **Assuming an outbox guarantees once-only delivery:** the dispatcher can resend after a lost ACK; consumers still need deduplication.
- **Assuming exactly-once delivery equals exactly-once effect:** a single message delivery does not automatically guarantee external side effects happen once.
- **Deleting keys too soon:** late retries can trigger duplicate side effects.
- **Caching responses without checking authorization:** leaked keys can become an unauthorized data-access path.
- **Treating `FAILED` and `UNKNOWN` identically:** confirmed failures differ from operations that may have succeeded without returning proof.
- **Retrying all errors immediately:** synchronized retries can amplify overload.

## 19. Self-check for understanding

Try analyzing these scenarios:

1. Why does a timeout after sending a payment not prove the transaction failed?
2. How can a counter-increment operation be designed to be idempotent?
3. Why must the same intent reuse the same idempotency key across all retries?
4. If the same key is sent with a different amount, how should the server respond?
5. Why is `SELECT` followed by `INSERT` insufficient to prevent two workers from creating concurrent transactions?
6. How does a unique constraint resolve that race condition?
7. When side effects and idempotency records live in the same DB, why should they commit in one transaction?
8. What two different problems do leases and fencing tokens solve?
9. Why can an old worker keep running after its lease expires?
10. When an external provider times out, why is lookup or retrying with the same key necessary?
11. What failure window does a transactional outbox close? Why do consumers still need deduplication?
12. Distinguish an `UNKNOWN` operation state from a confirmed `FAILED` error.
13. Which retry/replay windows should key TTLs be based on?
14. Why do idempotency keys not replace authentication and authorization?
15. How does "exactly-once effect" differ from "exactly-once delivery"?

If you can design stable keys, unique constraints, atomic transactions, retry flows, and reconciliation for a transaction with timeouts, you have grasped the foundation for building services resilient to duplicate messages and unknown outcomes.

## Conclusion

Distributed systems cannot assume every request is sent and processed only once. A timeout only shows the caller has not received a result; the operation may already have committed. Idempotent operations let the same intent repeat without multiplying business effects. Idempotency keys identify that intent across retries, while unique constraints and atomic transactions stop concurrent workers from creating duplicate side effects.

For long-running or multi-component workflows, manage `IN_PROGRESS` state, leases, fencing tokens, and worker recovery. When calling external systems, use end-to-end keys, transactional outboxes, inbox deduplication, or reconciliation. Clients must preserve keys on retry, look up status on unknown outcomes, and use backoff to avoid amplifying incidents. "Exactly once" is only meaningful within a specific scope and contract; ultimately, what must be protected is ensuring business effects are never duplicated.
