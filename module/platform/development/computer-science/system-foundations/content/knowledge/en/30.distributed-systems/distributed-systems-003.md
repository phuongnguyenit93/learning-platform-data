# Partial Failures, Lost Messages, and Unknown Outcome States

In a distributed system, a request may reach the server while the response is lost on the return path. The client times out and does not know whether the operation was executed. If the client resends the request, the server may execute the operation a second time; if it does not resend, an operation that never reached the server may be abandoned. This is the **unknown outcome** situation, a classic consequence of partial failures in distributed systems.

A distributed system consists of multiple processes or computers communicating over a network. Each component can run, slow down, lose connectivity, or stop independently of the others. Without an instant global view, a process often cannot tell whether a remote component has failed, is processing slowly, or simply had its response lost. This lesson focuses on recognizing that ambiguity and designing protocols to handle it safely.

Within the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, this topic connects networking, processes, storage, synchronization, and reliability. We analyze the lifecycle of a request, distinguish lost requests from lost responses, understand the limits of timeouts and retries, and build techniques such as idempotency keys, deduplication, durable operation state, and reconciliation to avoid executing side effects multiple times.

## 1. Partial Failures in Distributed Systems

On a single computer, if a process stops, the operating system can detect that the process has exited. In a distributed system, one machine cannot directly observe the internal state of another machine. It only sees incoming messages, responses, connections, and wait times.

A **partial failure** occurs when part of the system experiences a failure while other parts continue operating. For example:

- The web server is still running but cannot reach the database.
- The payment server recorded the transaction, but the response was lost.
- The message broker received the message, but the consumer stopped before sending an acknowledgment.
- One replica is network-partitioned while other replicas can still communicate.
- Slow DNS, storage, or network services cause some requests to exceed their deadline while others succeed.

The difficulty is that the system's state is not necessarily uniformly "up" or "down." A service may accept a request yet fail to complete it; a node may complete an operation yet fail to transmit the result; a consumer may process a message yet fail to acknowledge it to the broker in time.

### Common Failure Types

| Failure Type | Manifestation | Example |
|---|---|---|
| Crash failure | A process or node stops and ceases processing | A worker is killed or a server loses power |
| Omission failure | A message or send/receive operation does not occur | Request fails to reach server or response fails to reach client |
| Timing failure | A component responds later than the acceptable bound | Service responds after the request deadline |
| Network partition | A group of nodes cannot communicate with another group | Two network zones are temporarily isolated |
| Byzantine behavior | A component sends arbitrary, conflicting, or corrupted data | Compromised node or severe software bug |

Most ordinary service systems focus on handling crash, omission, timing, and partition failures. Byzantine failures require stronger trust models and specialized algorithms; they cannot be solved by retries or timeouts alone.

## 2. Why Cannot Status Be Concluded from a Timeout?

Suppose a client sends a `POST /payments` request to pay 500,000 VND. The server may process it in the following sequence:

1. Receive the request.
2. Validate the details and write the transaction to the database.
3. Send a `200 OK` response back to the client.

If the response is lost after step 2, the client waits until the deadline and receives a timeout. From the client's perspective, this situation cannot be reliably distinguished from the case where the request never reached the server.

| Scenario | What Happened at the Server | What the Client Observes |
|---|---|---|
| A. Request lost | Never received the request, payment not executed | Timeout |
| B. Server stops before commit | Received request, but did not durably record transaction | Timeout or connection reset |
| C. Response lost | Committed transaction successfully | Timeout |
| D. Server processing too slowly | Still processing or completed after client-side deadline | Timeout |

In all four scenarios, the client may observe only a timeout. Therefore:

- A timeout proves that the client did not receive a result within the wait window.
- A timeout does not prove the server never received the request.
- A timeout does not prove the operation failed.
- A timeout also does not prove the operation succeeded.

The informationally accurate result is **unknown**. This is not a phrasing issue; it reflects the observability limits of distributed systems.

### Failure Detectors Can Only Suspect

A node that misses heartbeats from another node can conclude that the other node is suspected, but cannot prove solely from missing heartbeats that the other node is dead. The node might be paused for garbage collection, CPU-overloaded, dropping packets, or network-partitioned.

In an asynchronous network, latency has no known upper bound. A delayed message can look identical to a lost message. Thus, timeouts and heartbeats typically produce **failure suspicion**, not absolute proof of a crash.

Practical systems still need timeouts to make progress. What matters is choosing timeouts aligned with service goals, using safe recovery mechanisms, and never turning the suspicion "node is unresponsive" into the conclusion "operation definitely did not occur."

## 3. Lost Requests and Lost Responses Create Two Different Risks

A request-response exchange has at least two communication directions:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Request: create payment
    Note over S: Validate and commit transaction
    S--xC: Response: payment succeeded (lost)
    Note over C: Deadline expired, outcome unknown
```

If the request is lost before reaching the server, the operation has not started. If the response is lost after the server commits, the operation has taken effect, yet the client does not know. These two cases produce the same timeout symptom on the client, but require different handling.

The risk appears when the client retries:

1. The client sends an order-creation request.
2. The server creates the order and commits to the database.
3. The response is lost.
4. The client resends the request assuming the first attempt failed.
5. The server creates a second order if it does not recognize this as the same logical operation.

Retries can increase the chance that a request reaches the server, but they can also repeat side effects. For read operations without side effects, the risk is usually lower. For payments, ticket bookings, sending emails, creating accounts, or deducting inventory, duplication can cause harm.

## 4. Distinguishing Transport State from Business State

An HTTP response, TCP ACK, or message acknowledgment indicates only part of the communication progress. It does not necessarily prove the entire business workflow has completed.

For example:

- A TCP ACK confirms data was received by the receiving TCP stack according to TCP semantics; it does not prove the application wrote the data to the database.
- HTTP `202 Accepted` typically means the request was accepted for processing, not that asynchronous work has finished.
- A message broker ACK tells the broker that the consumer acknowledged the message; the exact meaning depends on the broker and where the ACK is sent in the processing pipeline.
- A database commit confirms the transaction committed under the database's guarantees; yet the client can still lose the response reporting the commit.

State layers should be distinguished:

1. **Transport state:** connection, packets, ACKs, timeouts, or resets.
2. **Request state:** whether the request was received, validated, and enqueued.
3. **Operation state:** whether the business action is pending, running, succeeded, failed, or needs reconciliation.
4. **External side-effect state:** whether external systems such as a bank, shipping carrier, or email provider executed the side effect.

Business state should not be inferred solely from transport state. A transaction may succeed in the database while the client receives a connection error; conversely, a request may be accepted while the background task has not yet run.

## 5. At-Most-Once, At-Least-Once, and Exactly-Once

These terms describe how many times a message or operation is processed under a delivery model. One must be clear about whether the discussion refers to message delivery, handler invocation, or business effect.

| Semantics | Common Approach | Trade-offs |
|---|---|---|
| At-most-once | Do not retry or discard duplicates | Does not repeat operations, but operations can be lost if messages are dropped |
| At-least-once | Retry until acknowledged or limit reached | Increases processing likelihood, but handlers may receive the same message multiple times |
| Exactly-once effect | Identify logical operations, durably store results and side effects in a safely recoverable way | Requires stable identifiers, durable state storage, and atomicity control; the scope of guarantee must be defined |

### At-Most-Once

The client sends once and does not resend when no response is received. This avoids retry duplicates, but requests can be lost. For critical operations, the user may not know whether the action occurred and the system has no automatic recovery mechanism.

### At-Least-Once

The client or broker resends when no ACK is received. This is useful when message loss is unacceptable, but the consumer must tolerate duplicate deliveries. A message can be delivered multiple times if the consumer finished processing but the ACK was lost.

### Exactly-Once

"Exactly-once delivery" over an unreliable network is a misleading claim. The sender cannot know for sure whether the receiver performed the side effect if the ACK is lost; retries can create duplicates. Systems can construct **exactly-once effect within a defined scope** by combining operation identifiers, durable deduplication, transactions, and result replay mechanisms.

For example, an API can guarantee that a single idempotency key creates at most one transaction within the scope of an account and key retention window. That is a business-effect guarantee within a designed scope, not a promise that every message crosses the network exactly once.

## 6. Idempotency: Resending the Same Operation Without Repeating Effects

An operation \(f\) is called idempotent if applying it multiple times to the same input does not change the final result compared to applying it once:

\[
f(f(x)) = f(x)
\]

For example, setting an order status to `CANCELLED` can be idempotent if subsequent calls leave that status intact. Conversely, "deduct 100,000 VND from the balance" is not idempotent: calling it twice deducts twice.

HTTP methods generally have the following defined semantics:

- `GET`, `HEAD`, `PUT`, and `DELETE` are defined as idempotent under HTTP semantics.
- `POST` is not idempotent by default.
- An API can design an idempotent `POST` using an idempotency key or a client-supplied resource identifier.

Idempotency does not mean every call must return the exact same HTTP status code or headers. What matters is that the requested effect on business state is not duplicated. For instance, creating an order the first time returns `201 Created`, while retries may return the stored result or an equivalent response.

### Idempotency Key for a Payment-Creation API

The client creates a unique identifier for a business intent and resends the same key on retries:

```http
POST /payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: pay-intent-7f31c9

{
  "order_id": "order-1842",
  "amount": 500000,
  "currency": "VND"
}
```

The server stores the key along with request details and outcome. When receiving the same key again:

- If the request has completed, the server returns the stored result.
- If the request is still processing, the server may return `IN_PROGRESS` or details for the client to poll later.
- If the key is reused with a different payload, the server rejects it to avoid ambiguity.
- If the key has never been seen, the server creates an operation record and begins processing.

Keys should be generated per business intent, not regenerated on every retry. If each retry uses a different key, the server cannot recognize them as the same operation.

### Scope of an Idempotency Key

The design must specify:

- Within what scope the key is unique: user, merchant account, endpoint, or system-wide.
- How long the key is retained; too short a retention allows late retries to trigger new side effects.
- How payloads are canonicalized and compared; same key with different payload must be handled explicitly.
- What outcome is stored: final response, operation ID, business error code, or in-progress state.
- How two concurrent requests with the same key are serialized or protected using a unique constraint.

Keys should not be checked solely in the memory of a single instance. If a retry lands on a different instance or the server restarts, local memory is insufficient to prevent duplicates. Deduplication state must be stored in a shared durable store or consistently partitioned by key.

## 7. Deduplication and Duplicate-Prevention Windows

Deduplication is the process of recognizing a message or operation that has already been processed. A message typically carries a stable ID:

```json
{
  "message_id": "msg-82a1",
  "operation_id": "payment-7f31c9",
  "type": "PaymentRequested",
  "payload": {
    "order_id": "order-1842",
    "amount": 500000,
    "currency": "VND"
  }
}
```

The consumer stores the processed `message_id` or `operation_id`. When receiving the same ID again, the consumer skips repeating the effect and can ACK the message once it confirms the state has been durably recorded.

A simple inbox table may include:

| Field | Role |
|---|---|
| `consumer_name` | Distinguish consumers or handler types |
| `message_id` | Stable message identifier |
| `received_at` | Reception timestamp |
| `processed_at` | Processing completion timestamp |
| `result_ref` | Reference to the business result |

Place a unique constraint on `(consumer_name, message_id)` so two concurrent workers cannot both record a message as new. Writing the inbox record and updating business data should be inside the same database transaction if they belong to the same database.

### Why Is Recording the Processed ID Alone Not Enough?

Suppose a consumer executes:

1. Write the new balance to the database.
2. Write `message_id` to the dedup table.
3. Commit the transaction.
4. ACK the message to the broker.

If steps 1 and 2 are not in the same transaction, a crash can happen between the two steps:

- Effect written but ID not written: the message is redelivered and the effect is duplicated.
- ID written but effect not written: redeliveries are skipped even though the business action never occurred.

Therefore, the dedup record and the business effect should be committed atomically in the same transaction whenever possible. If the effect lives in an external system, an external idempotency key, outbox/inbox, or reconciliation process is needed; a local dedup table cannot by itself create an atomic transaction across independent systems.

## 8. Storing Durable Operation State

An API may return an `operation_id` so the client can query status after an initial request times out or is accepted for asynchronous processing.

Example of an operation record:

| Field | Example | Purpose |
|---|---|---|
| `operation_id` | `payment-7f31c9` | Identify the logical operation |
| `idempotency_key` | `pay-intent-7f31c9` | Detect client retries |
| `request_hash` | SHA-256 of canonicalized payload | Detect key reuse with different content |
| `status` | `IN_PROGRESS` | Current status |
| `result` | Transaction ID or outcome | Store completed result |
| `created_at`, `updated_at` | Timestamp | Track lifecycle |
| `version` | Monotonically increasing integer | Control concurrent updates |

States can be modeled as:

```mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> IN_PROGRESS
    IN_PROGRESS --> SUCCEEDED
    IN_PROGRESS --> FAILED
    IN_PROGRESS --> UNKNOWN
    UNKNOWN --> SUCCEEDED
    UNKNOWN --> FAILED
    UNKNOWN --> RECONCILING
    RECONCILING --> SUCCEEDED
    RECONCILING --> FAILED
    RECONCILING --> UNKNOWN
```

Meaning of the states:

- `ACCEPTED`: the server recorded the request, but work has not started or is waiting for a worker.
- `IN_PROGRESS`: a worker is processing it.
- `SUCCEEDED`: the business effect is confirmed and the result is stored.
- `FAILED`: the operation failed with a definite outcome; distinguish retryable errors from non-retryable errors.
- `UNKNOWN`: the system cannot yet determine the effect at a dependent component.
- `RECONCILING`: checking or reconciling state to resolve an unknown outcome.

Not every system needs all these states. However, systems handling payments, bookings, or commands to external services should explicitly represent the inconclusive case rather than lumping it into `FAILED`.

### Status Lookup API

A design may provide:

```http
GET /operations/payment-7f31c9
```

In-progress response:

```json
{
  "operation_id": "payment-7f31c9",
  "status": "IN_PROGRESS",
  "retry_after_seconds": 2
}
```

Success response:

```json
{
  "operation_id": "payment-7f31c9",
  "status": "SUCCEEDED",
  "result": {
    "payment_id": "txn-93421",
    "amount": 500000,
    "currency": "VND"
  }
}
```

The client uses the same `operation_id` to look up status after a timeout. The lookup API must read status from a source whose consistency matches the system's guarantees; if it reads from a lagging replica, the client may temporarily observe stale state.

## 9. Controlled Retries

Retries are useful when errors may be transient, but retrying is not the right reflex for every error. Before retrying, check the operation type, error code, operation status, and idempotency capability.

### Classifying Errors Before Retrying

| Outcome Type | Examples | Typically Appropriate Action |
|---|---|---|
| Authentication/authorization error | `401`, `403` | Fix credentials or permissions; do not retry indefinitely |
| Input error | `400`, validation error | Fix the request; retrying the same data usually does not help |
| Resource not found | `404` | Verify URL or resource; handle according to API semantics |
| Business conflict | `409` | Read state and decide the next action |
| Overload or rate limit | `429`, `503` | May retry according to `Retry-After` and backoff policy |
| Timeout/connection reset | No final result received | Status unknown; look up operation or retry with the same idempotency key |
| Terminal business failure | Locked account, payment declined | Record failure; do not auto-retry unless conditions change |

HTTP status codes are only one signal. Some APIs may return an error after side effects have already occurred; clients must rely on the API contract and operation state.

### Exponential Backoff and Jitter

Continuous retrying can further overload an already overloaded service. Exponential backoff increases the wait interval with the number of attempts:

\[
delay_k = \min(delay_{max}, delay_{base}\times 2^k)
\]

Adding random jitter prevents clients from retrying in lockstep at the same moment:

\[
wait_k = random(0, delay_k)
\]

For example, with `delay_base = 200 ms` and `delay_max = 5 s`, the cap intervals are 200 ms, 400 ms, 800 ms, 1.6 s, 3.2 s, and then up to 5 s. Jitter distributes the actual retry times within that range.

Retries must have limits: attempt count, overall deadline, retry budget, and cancellation policy. A client may enforce a percentage-based retry budget per request rate to avoid retries consuming total system capacity. If the server returns `Retry-After`, the client should respect it within its deadline and service policy.

### Avoid Retrying Simultaneously at Multiple Layers

If the browser, API gateway, service A, and service B each independently retry three times, a single request can amplify downstream calls manyfold. Define which layer owns retries, bound total attempts, and propagate deadlines/correlation IDs across calls. Do not retry non-idempotent operations without duplicate detection.

## 10. Deadlines, Timeouts, and Cancellation

A timeout is the maximum wait time for an operation or step. A deadline is the final point in time by which the entire request is still allowed to complete. A request with multiple downstream calls must share a time budget.

For example, total deadline is 2 seconds:

- Auth and cache read: 100 ms.
- Inventory service call: up to 500 ms.
- Payment service call: up to 1,000 ms.
- Write result and return response: remaining time.

If each layer independently sets a 2-second timeout, a request can drag on for many seconds across a call chain. Propagating the deadline or remaining timeout lets downstream layers see the time left and avoid continuing work that is no longer useful.

Canceling a request on the client also does not guarantee the server has stopped processing. The client may close the socket or send a cancellation signal, yet the server may have committed the transaction before receiving cancellation. Therefore, cancellation does not undo side effects that already occurred; undoing requires an explicit business compensation operation.

## 11. Safe Processing Pattern for Side-Effecting APIs

A common design flow:

1. The client generates an idempotency key once for a business intent.
2. The client sends the request with the key and payload.
3. The server opens a transaction, checks or creates an operation record with a unique key.
4. If the key already exists with an equivalent payload and is completed, the server returns the stored result.
5. If the key is currently processing, the server returns the operation ID and current status.
6. If the key is new, the server durably records the operation and the work to be processed.
7. The worker executes the side effect using the same operation ID/key if the target system supports idempotency.
8. The server stores the final result and returns the appropriate result/ACK only after the state is durably persisted.
9. If the response is lost, the client looks up by operation ID or resends with the same key.

Example server-side pseudocode:

```text
handle(request, idempotency_key):
    request_hash = hash(canonicalize(request.body))

    begin transaction
      operation = insert operation_if_absent(
          key = idempotency_key,
          request_hash = request_hash,
          status = ACCEPTED
      )

      if operation.was_created == false:
          operation = load existing operation by key
          if operation.request_hash != request_hash:
              rollback
              return 409 KEY_REUSED_WITH_DIFFERENT_REQUEST
          rollback
          return stored status or result

      insert outbox event for operation.id
    commit

    return 202 with operation.id
```

This is pseudocode illustrating the concept, not complete SQL or transaction syntax. The existing-key branch only returns the current status/result without creating additional work; the new-key branch writes an outbox event in the same transaction as the operation. In a real implementation, one must handle concurrent insert conflicts, worker ownership, lease/lock expiration, job retries, intermediate states, and how the publisher forwards outbox events to the broker. Transactional outbox is a common pattern for writing business data and events to publish within the same database transaction.

### Transactional Outbox and Inbox

If service A updates its database and then sends a message to a broker, those two operations are not automatically atomic:

- Database commit succeeds, but publishing the message fails: the system has the data without the event.
- Publish succeeds, but the database rolls back: the consumer receives an event for a change that does not exist.

Transactional outbox solves this by writing the business change and an outbox record in the same database transaction. A publisher reads the outbox and sends the message; if published multiple times, the consumer uses an inbox/dedup to eliminate duplicate effects. The publisher marks the record as sent after receiving confirmation per the broker's contract.

```mermaid
flowchart TD
    A["Service A receives command"] --> B["DB transaction"]
    B --> C["Write business data"]
    B --> D["Write outbox event"]
    C --> E["Commit same transaction"]
    D --> E
    E --> F["Outbox publisher sends message"]
    F --> G["Broker"]
    G --> H["Consumer receives message"]
    H --> I["Inbox/dedup + business update in transaction"]
    I --> J["ACK broker"]
```

Outbox does not turn the network into exactly-once delivery. The publisher may resend after a lost ACK; the consumer still needs idempotency/dedup. The goal is to ensure events are not decoupled from the source data transaction and that consumer side effects can recover safely.

## 12. Reconciling When the Outcome Remains Unknown

Not every target system supports idempotency keys or status queries. When an external operation has an unknown outcome, the calling system needs to keep the operation in the `UNKNOWN` state and perform reconciliation.

Example payment flow:

1. The payment service sends a command to the payment gateway with a stable merchant reference.
2. The connection times out before receiving a response.
3. The service marks the operation `UNKNOWN`, storing the request ID, merchant reference, timestamp, and lookup metadata.
4. The service calls the payment gateway's transaction lookup API or receives a signed webhook.
5. If a successful transaction is found, update to `SUCCEEDED`.
6. If the gateway confirms a decline or non-existence per its consistency contract, update to the appropriate status.
7. If still undeterminable, continue scheduled reconciliation and maintain the unknown status; do not automatically create a new transaction with a different identifier.

Reconciliation can use:

- Status lookup APIs by operation ID or merchant reference.
- Webhooks or asynchronous events from external systems.
- Transaction reports or end-of-day settlement files.
- Inspecting databases, ledgers, or logs with correlation identifiers.
- Manual intervention workflows when data is insufficient to conclude automatically.

Reconciliation must have rules for handling late and out-of-order events. A `SUCCEEDED` webhook might arrive after a timeout response; an older event must not overwrite a newer state. One can use versions, sequence numbers, reliable timestamps per contract, or state-transition rules allowing advancement only to valid states.

## 13. Sagas and Compensating Actions

A business workflow may span multiple services and cannot fit inside a single ACID transaction. For example, placing an order includes reserving inventory, payment, creating a shipment, and sending notifications. If a later step fails, the system needs to define how to compensate for earlier succeeded steps.

A saga splits a workflow into local steps with their own commits. Each step may have a compensating action:

| Step | Primary Effect | Example Compensating Action |
|---|---|---|
| Reserve stock | Mark a quantity of stock reserved for the order | Release the reserved stock |
| Payment | Authorize or capture funds | Refund or void transaction based on actual state |
| Create shipment | Create shipping request | Cancel shipment if carrier permits |
| Send notification | Send email/SMS | Usually cannot be recalled; may send a correction notice |

A compensating action is not a physical rollback like a database transaction. For instance, a refund creates a new transaction to offset a charge; it does not erase payment history. Compensation itself can fail or time out, so it also requires idempotency, state tracking, and reconciliation.

Sagas do not guarantee that all steps are undone instantaneously. Systems must represent intermediate states, bounded retries, and manual handling when automatic compensation fails.

## 14. Observability and Operations for Partial Failures

When investigating an operation with an unknown outcome, logs from a single machine are usually insufficient. A cross-cutting identifier is needed to link requests across client, gateway, service, worker, broker, and external systems.

Useful observability fields:

- `request_id` or `correlation_id`: links logs belonging to the same request flow.
- `operation_id`: stable business identifier across retries.
- `idempotency_key` or key hash: aids retry and dedup investigations; avoid logging unnecessary sensitive data.
- `message_id`: identifies messages across broker and consumer.
- `attempt`: retry attempt or message delivery count.
- `status` and `status_version`: current status and update version.
- `deadline`, `elapsed_ms`, `timeout_stage`: helps identify at which layer a timeout occurred.
- `dependency` and `remote_reference`: identifies external services or partner transaction IDs.

Metrics to track include timeout rates, retry counts, retry amplification, count of `UNKNOWN` operations, age of unfinished operations, queue lag, message redeliveries, dedup errors, and reconciliation duration. Alerts should focus on business impact rather than raw exception counts alone.

Key questions during incident response:

1. Which operation ID or idempotency key did the client send?
2. Did the server durably record the operation?
3. Did any transaction commit?
4. Was the message published and processed by the consumer?
5. Was the ACK lost, or did the handler actually fail?
6. Does the external system have a remote reference to look up?
7. Which states are confirmed and which remain assumptions?

## 15. Design Checklist for Handling Unknown Outcomes

Before releasing a side-effecting API or consumer, verify:

- [ ] Does each business intent have a stable identifier across retries?
- [ ] Does the API clearly define the idempotency key, uniqueness scope, and retention window?
- [ ] Is reusing the same key with a different payload rejected?
- [ ] Can two concurrent requests with the same key produce two side effects?
- [ ] Are operation state and results durably stored?
- [ ] Are the dedup record and business change committed atomically when in the same database?
- [ ] Can the consumer tolerate message redelivery?
- [ ] Is the ACK sent only after the protected effect is durably recorded?
- [ ] Do retries have backoff, jitter, attempt limits, deadlines, and budgets?
- [ ] Can the client look up the operation after a timeout?
- [ ] Do side effects in external services have idempotency keys or reconciliation APIs?
- [ ] Does the `UNKNOWN` state have a reconciliation and manual intervention workflow?
- [ ] Do logs and metrics correlate requests, operations, messages, and remote references?

## 16. Connecting to Networking, Storage, and Reliability

Partial failures stem from independent processes communicating over a network and storing state in multiple places. The network can drop requests or responses; processes can crash between steps; databases can commit while clients miss the result; brokers can redeliver messages after lost ACKs. No single timeout allows inferring the full business state with certainty.

Reliable design requires separating what is known from what is unknown. Stable operation identifiers help recognize retries; idempotency and deduplication limit duplicate side effects; transactions protect local updates; outbox/inbox connects databases with message brokers; operation state and reconciliation resolve unknown outcomes in external systems. Retries and timeouts enable progress, but are only safe when paired with state contracts and duplicate-prevention mechanisms.

When a request times out, the critical question is not just "should we retry," but **whether this is the same business intent, where the effect occurred, and what evidence confirms that state**. Asking this enables distributed systems to recover from disconnections while preserving data correctness and task integrity.
