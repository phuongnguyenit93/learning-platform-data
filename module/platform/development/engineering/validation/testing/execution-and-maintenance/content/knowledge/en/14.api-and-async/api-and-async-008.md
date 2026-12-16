# Testing Idempotency When Requests or Messages Are Retried

In distributed systems, a request may be processed even though the response never reaches the sender. The client observes a timeout and does not know whether the operation succeeded. If the client resends the request, the server may execute the business logic a second time: creating two orders, charging twice, or sending two notifications. With message queues, a broker can also redeliver a message when a consumer finished processing yet crashed before acknowledging.

Idempotency ensures that resending the same business intent does not produce extra unintended effects. For APIs, systems commonly use an idempotency key to recognize the same logical request and return the recorded outcome. For messages, consumers store a processing marker using a stable identifier and combine that marker with business changes inside the same transaction whenever possible.

Idempotency does not mean every identical-looking request is the same request. Two separate purchases of the same product can be two valid intents. Systems must distinguish a retry of one intent from a brand-new operation. Therefore, the design must establish who creates the key, the key's scope, which payloads count as the same request, where processing state is stored, and how long markers are retained.

## Learning Outcomes

After this lesson, learners will be able to:

- Explain idempotency and distinguish it from deduplication.
- Design idempotency keys for APIs and preserve the same key when retrying one intent.
- Store fingerprints, states, and results to handle repeated requests.
- Prevent two concurrent requests with the same key from producing side effects twice.
- Build idempotent consumers using an inbox or processed-messages table.
- Combine transactions, transactional outbox, and idempotency in downstream services.
- Classify retryable errors, apply backoff, and handle indeterminate outcomes.
- Write tests for sequential retries, concurrent retries, redelivery, and crash boundaries.

## 1. What is idempotency?

An operation is idempotent if executing it multiple times with the same intent and same business preconditions yields the same final effect as executing it once.

It can be expressed conceptually as:

\[
f(f(x)) = f(x)
\]

In real systems, what matters is the business effect and observable state. Setting an account status to `inactive` can be idempotent: calling it again keeps the account `inactive`. Increasing a balance by 100 units is not idempotent: calling it twice increases the balance by 200.

Examples:

| Operation | Can It Be Idempotent? | Reason |
|---|---|---|
| Set order status to cancelled | Yes | Resending keeps status cancelled if no duplicate side effects occur |
| Delete a resource by ID | Usually yes in final effect | Resource remains non-existent on subsequent calls |
| Increment inventory stock by 1 | No | Each call adds to the quantity |
| Create a new order | Not by default | Each call can create a new order |
| Record a payment | Not by default | Can create transactions or charge multiple times |
| Set configuration to a fixed value | Usually yes | Repeating leaves configuration at the same value |

An API can make an inherently non-idempotent operation retry-safe by attaching a unique identifier to the business intent and saving the outcome of the first execution.

### 1.1. How idempotency differs from deduplication

The two concepts are related yet distinct:

- **Idempotency:** designing behavior so repeating the same intent causes no extra unintended business effects.
- **Deduplication:** identifying and dropping duplicate deliveries based on an identifier or matching criteria.

Deduplication is often a technique for building idempotent consumers. However, merely skipping duplicate messages is insufficient if the first execution recorded the message marker without completing the business update. The processed marker and side effects must be persisted consistently.

### 1.2. Idempotency is not exactly-once delivery

Networks, brokers, and clients can deliver or send the same message multiple times. Systems typically combine at-least-once delivery with idempotent processing to achieve once-only business effects within a designed boundary.

Do not assume brokers or APIs guarantee a message arrives exactly once. Messages can be redelivered; publishers can resend after timeouts; consumers can finish work and crash before acking. Idempotency ensures those repetitions do not double the effect.

## 2. Defining a single business intent

Before generating an idempotency key, define what counts as the same operation. For example, a user clicks Pay once and the network times out. The subsequent retry still belongs to the same payment intent. If the customer later returns and deliberately places another order, that is a new intent even if the payload is identical.

Therefore, do not automatically generate keys by hashing the full payload and treating identical payloads as one intent. Two identical orders can still be two valid purchases.

Keys should be generated per business intent on the client or orchestrating service, then kept constant across all retries of that intent.

Example:

~~~text
First payment intent:
  idempotency key = pay-intent-8f2...

Retry after timeout:
  idempotency key = pay-intent-8f2...

Customer initiates a new payment intent:
  idempotency key = pay-intent-b91...
~~~

Keys can be UUIDs or sufficiently collision-resistant random values. Do not use local sequence numbers that reset on app restart if keys could collide within storage scope.

### 2.1. Key scope

A key needs an explicit scope. For example, identify keys by the combination of:

- Tenant or caller account.
- Operation name or endpoint.
- Client-supplied idempotency key.

Do not use a global key scope alone if two independent customers might generate the same value. Conversely, do not scope keys so narrowly that the same intent looks new when a request hits a different instance or region.

Scope must be enforced consistently across all instances serving that operation. If each server stores keys only in local memory, a retry routed to another server may execute again.

### 2.2. Keys are not credentials

An idempotency key identifies an intent, not authentication or authorization proof. The server must still authenticate the caller and verify permission to read the outcome linked to the key. Never let users guess someone else's key and retrieve responses or sensitive data.

Avoid logging raw keys or sensitive payloads unnecessarily. Log a fingerprint or truncated value for traceability when appropriate.

## 3. Designing API idempotency

An API creating resources or triggering side effects can accept an idempotency key header:

~~~http
POST /payments
Idempotency-Key: pay-intent-8f2c
Content-Type: application/json

{
  "orderId": "ORD-100",
  "amount": 250000,
  "currency": "VND"
}
~~~

The server uses the key scoped to caller and operation to detect retries. On first arrival, the server executes the operation and saves the outcome. If the same key arrives again with the same content, the server returns the stored response or current processing state. If an existing key is reused with different content, the server must reject it per published contract.

### 3.1. Request fingerprinting

Alongside the key, servers often store a request fingerprint to check whether the same key is being reused for the same payload. Fingerprints can be computed from canonicalized payloads containing business-significant fields.

When building fingerprints, determine:

- Which fields affect business outcomes.
- Which fields are metadata only or may vary across retries.
- How JSON, field ordering, decimals, and encodings are canonicalized.
- Whether defaults are applied before computing the fingerprint.
- Whether caller, tenant, and operation are scoped separately.

Do not hash raw JSON strings when equivalent field ordering or formatting can change across sends. Two payloads with identical business meaning should yield identical fingerprints under API rules.

### 3.2. Storing keys and outcomes

An idempotency table might contain these columns:

| Field | Purpose |
|---|---|
| scope | Tenant, caller, or operation scope |
| operation | Operation name or request type |
| idempotency_key | Key received from caller |
| request_fingerprint | Fingerprint of request content |
| status | State such as `IN_PROGRESS` or `COMPLETED` |
| response_status | Stored response status code |
| response_body | Replayable outcome |
| resource_id | ID of created business resource |
| created_at / expires_at | Creation and expiration timestamps |

A unique constraint typically covers `(scope, operation, idempotency_key)`. This unique constraint is a vital safeguard when concurrent requests with the same key arrive simultaneously.

Conceptual DDL example:

~~~sql
CREATE TABLE idempotency_records (
    scope_id             VARCHAR(100) NOT NULL,
    operation            VARCHAR(100) NOT NULL,
    idempotency_key      VARCHAR(200) NOT NULL,
    request_fingerprint  VARCHAR(128) NOT NULL,
    status               VARCHAR(20) NOT NULL,
    response_status      INTEGER,
    response_body        TEXT,
    resource_id          VARCHAR(100),
    created_at           TIMESTAMP NOT NULL,
    expires_at           TIMESTAMP,
    PRIMARY KEY (scope_id, operation, idempotency_key)
);
~~~

Data types, key lengths, JSON types, and timestamp syntax must adapt to the actual database. Never store responses containing secrets or personal data beyond what replay requires.

### 3.3. Request handling workflow

A general workflow:

1. Authenticate caller and verify permissions.
2. Validate key presence and format.
3. Compute fingerprint from the canonicalized request.
4. Look up or create the idempotency record within the defined scope.
5. If the key is completed and fingerprint matches, replay the stored outcome.
6. If the key is in progress, return status per contract, such as `202` or `409` with retry guidance.
7. If the key was used with a different fingerprint, reject.
8. If the key is new, execute business logic and persist the outcome per transaction strategy.

Exact HTTP codes depend on the API contract. What matters is that clients know when to wait, when to retry with the same key, and when to fix the request or start a new intent.

### 3.4. Same key with a different payload

First request:

~~~http
Idempotency-Key: pay-intent-8f2c

{"orderId":"ORD-100","amount":250000}
~~~

Later request with the same key but altered amount:

~~~http
Idempotency-Key: pay-intent-8f2c

{"orderId":"ORD-100","amount":300000}
~~~

The server must neither silently replay the old payment result as if the new request succeeded nor execute a second payment. Return a conflict error per contract, such as HTTP `409`, stating the key was already used for a different request.

### 3.5. Replaying responses

When a repeated request matches both key and fingerprint, the server can return the stored status code and response body. Some APIs also attach a header indicating the response was replayed from an earlier execution.

Define clearly which data is stored and replayed. Avoid caching single-use tokens or expired data without reviewing semantics. If the underlying resource changed after creation, the API contract must specify whether to replay the original response or return current resource state.

## 4. Handling two concurrent requests with the same key

Checking for a key via `SELECT` before running `INSERT` is not enough. Two instances can simultaneously observe no record and both proceed to execute business logic. That is a race condition.

Example buggy sequence:

~~~text
Request A: SELECT key -> not found
Request B: SELECT key -> not found
Request A: create payment
Request B: create payment
Request A: INSERT idempotency record
Request B: INSERT or duplicate business write
~~~

Synchronization must live in shared storage—typically a unique constraint, row lock, or atomic insert. In-memory locks on one instance do not protect other instances.

### 4.1. Claiming keys via unique constraint

One strategy creates an `IN_PROGRESS` record before running side effects. Only one request succeeds in inserting under the unique key. The competing request reads the existing record and responds based on its state.

Pseudocode:

~~~text
BEGIN

INSERT idempotency_record(scope, operation, key, fingerprint, IN_PROGRESS)

If insert succeeds:
    execute business logic in appropriate transaction
    save response and transition status to COMPLETED
    COMMIT

If unique conflict:
    read existing record
    if fingerprint differs: return conflict
    if COMPLETED: replay response
    if IN_PROGRESS: wait or return in-progress status
~~~

Details of handling unique conflicts and reading existing rows depend on the database and isolation level. Check whether transactions get marked aborted after constraint violations and how to inspect state in a fresh transaction.

### 4.2. Keeping claim and business logic in one transaction

When side effects live strictly inside the same database, the strongest approach writes the idempotency record, business data, and response in one transaction. If the transaction rolls back, both claim and business writes roll back together, allowing future retries to try again.

If `IN_PROGRESS` is committed separately before business execution starts, build recovery for crashed processes leaving dangling in-progress rows. Use leases, ownership timeouts, heartbeats, or worker reconciliation. Never delete `IN_PROGRESS` rows based solely on a short timeout while the older request might still be executing.

### 4.3. Long-running in-progress states

A request can stall or its process can terminate after claiming a key. `IN_PROGRESS` records need enough metadata to establish:

- Who owns execution, such as worker ID or lease token.
- Start timestamp and latest heartbeat.
- When the lease expires.
- Whether retrying is safe or side effects must be checked first.
- Who is permitted to take over.

Do not let a new request take over merely because an old record aged out if an external operation may still be running. For payments or partner APIs, query status on the target system using the business ID or idempotency key before retrying.

## 5. Transactions and external side effects

Storing idempotency records alongside business changes in one transaction protects data inside that database. It does not automatically protect emails, message brokers, object storage, or external APIs.

Example:

1. Server claims the key.
2. Calls payment gateway, which charges the card.
3. Server crashes before saving the outcome to its database.
4. Client retries with the same key.

If the server calls the payment gateway again with a fresh key or lacks coordination, the customer can be charged twice.

### 5.1. Propagate idempotency keys downstream

If the payment provider supports idempotency keys, forward a stable identifier for that payment intent. Reuse that exact key on retries. The target service can replay the outcome or return the prior transaction state.

Internal and downstream keys may differ in format, provided they map deterministically to the same business operation. Never generate fresh keys per retry.

### 5.2. Transactional outbox

When an operation must both update a database and emit a message, transactional outbox prevents gaps between database commits and message publishing:

1. In one transaction, write business data.
2. In the same transaction, write an outbox event with a stable event ID.
3. Commit.
4. A publisher reads unsent outbox events and publishes them to the broker.
5. After broker confirmation, the publisher marks events sent in a retry-safe way.
6. Consumers process events idempotently.

If the transaction rolls back, neither business data nor the outbox event commits. If the publisher succeeds yet crashes before marking sent, the event may be republished; consumers still require deduplication.

### 5.3. Compensation and Sagas

When workflows span systems that cannot share a single transaction, Sagas may be required. Each step maintains its own state and a compensating action if a later step fails.

Compensation is a new business action, not a database rollback. It can also fail or require retries. Every step and compensation should carry a business ID, idempotency key, and durable state.

## 6. Idempotency for message consumers

Message brokers typically deliver messages with at-least-once semantics. Consumers can receive the same message repeatedly, for example:

1. Consumer receives message.
2. Processes and commits database changes.
3. Process crashes before ack.
4. Broker redelivers the message.

Without consumer idempotency, redelivery can apply side effects a second time.

### 6.1. Stable message IDs

Every message should carry a unique ID created at the producer and preserved across redeliveries. Consumers use that ID to determine whether the message was already processed.

Do not use broker delivery tags or receipt handles as business message IDs when they change per delivery. Distinguish:

- **Message ID:** identifies a specific message.
- **Business operation ID:** identifies the business intent the message represents.
- **Correlation ID:** links messages or requests within one flow.
- **Delivery attempt:** which broker delivery attempt this is; may increment on redelivery.

One business operation is sometimes expressed across different messages. Deduplicating purely by message ID will not prevent two messages with different IDs from creating the same business effect. Pick deduplication keys matching consumer semantics.

### 6.2. Inbox or processed-messages table

Consumers can record processed message IDs in an inbox table:

~~~sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(100) NOT NULL,
    message_id    VARCHAR(200) NOT NULL,
    processed_at  TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, message_id)
);
~~~

Within one transaction:

1. Attempt to insert the message ID into the inbox.
2. If it already exists, the message was already processed; skip side effects and ack.
3. If the insert succeeds, apply business updates.
4. Commit both the inbox record and business updates together.
5. After commit, ack the message.

The unique constraint prevents two concurrent consumers from treating the same message ID as new. When business updates and inbox records share a database transaction, they commit or roll back atomically.

### 6.3. Why write the inbox in the same transaction?

If a consumer commits the inbox first and writes business updates separately, a crash in between causes redeliveries to look already processed even though side effects never occurred, losing work.

If a consumer writes business updates first and commits the inbox separately, a crash between them leaves side effects applied without an inbox marker, causing redeliveries to duplicate side effects.

Therefore, whenever both reside in the same database, commit the marker and business changes in one transaction. For external side effects, pair with an outbox or target-system idempotency.

### 6.4. Ack after commit

Typically, consumers should ack only after the transaction holding business updates and inbox records commits. Acking before commit followed by a rollback prevents broker redelivery and drops work.

If commit succeeds yet ack fails, the broker redelivers. The inbox record allows redelivery handling to see the message is already processed.

## 7. Controlled retries

Retries recover from transient errors such as timeouts, brief disconnects, rate limits, or temporary service unavailability. Retries cannot fix validation errors, permission rejections, or malformed requests.

### 7.1. Error classification

| Error Category | Example | Typical Action |
|---|---|---|
| Input/permanent error | Invalid payload, missing required field | Do not retry until request is fixed |
| Authorization error | 401 or 403 | Authenticate/authorize properly; do not retry blindly |
| Business conflict | State forbids transition | Read state and handle per rules |
| Transient error | 429, 503, timeout | Retry with backoff and caps |
| Indeterminate outcome | Connection dropped waiting for response or commit | Look up using same key before starting a new operation |

HTTP status codes alone are not always enough to classify. Inspect error codes and service contracts. For example, `409` may mean an in-progress key or a business conflict; clients must interpret the specific response.

### 7.2. Exponential backoff and jitter

Continuous immediate retries can overload an already struggling service. Exponential backoff progressively lengthens waits; jitter adds randomness so clients do not retry in lockstep.

Conceptual policy example:

~~~text
delay = random(0, min(max_delay, base_delay * 2^attempt))
~~~

Real policies need:

- Maximum retry count.
- Maximum delay cap.
- Overall deadline for the request or workflow.
- Respect for `Retry-After` when provided.
- Allowlist of retryable errors.
- Logging of attempts and retry reasons.

### 7.3. Keep the same key across all retries

Retries of one intent must preserve the same idempotency key, business operation ID, and semantically identical payload. Generating a new key per attempt makes the server treat each call as a new operation and defeats idempotency.

If a user edits business content, that may constitute a new intent needing a new key. Do not alter payloads across retries under the same key; if changes are needed, submit a new request per API contract.

### 7.4. Avoid uncoordinated multi-layer retries

Clients, API gateways, services, and HTTP libraries may each configure retries. If every layer retries independently, downstream call volume can grow exponentially. Designate which layer owns retries, propagate the same key end-to-end, and enforce an overall deadline.

Never retry non-idempotent operations lacking a key or equivalent protection. For indeterminate errors, check status before deciding to resend.

## 8. Retention windows for keys and deduplication data

Idempotency records cannot always be stored forever in every system. Yet purging records too early lets late retries execute as brand-new requests.

Retention duration should reflect:

- How long clients are permitted to retry.
- How long messages can live or be redelivered.
- Broker retry and dead-letter workflow durations.
- Batch or scheduler delays.
- Reconciliation and audit obligations.
- Storage costs and security policies.

For payments or financially consequential operations, business operation IDs may need longer retention than response-cache TTLs. Do not delete business audit trails simply because idempotency response caches expired.

### 8.1. Key expiration

APIs should publish or document internal key lifetimes. Once expired, the same key may be treated as new per policy, which can duplicate side effects if clients retry too late.

For critical operations, enforce secondary business constraints—such as unique order IDs, payment intent IDs, or domain uniqueness constraints—to prevent duplicates even after temporary idempotency records expire.

### 8.2. Safe record cleanup

Cleanup tasks should:

- Delete only records expired per policy.
- Never delete `IN_PROGRESS` records with active valid leases.
- Use batch sizes and database load limits.
- Emit metrics on deleted records and abnormally old records.
- Preserve audit trails required by business rules.

Do not use TTL cleanup as a substitute for processing state tracking and reconciliation. Long-stuck records may warrant investigation rather than deletion.

## 9. Designing API idempotency tests

Tests must verify both returned responses and actual side-effect counts. Asserting two responses match is insufficient if the server created two transactions while coincidentally returning identical bodies.

### 9.1. Sending the same request twice

Scenario:

1. Send POST with key `K` and payload `P`.
2. Save response and resource ID.
3. Resend with key `K` and payload `P`.
4. Verify replayed response matches the contract.
5. Verify only one resource or business transaction exists.

Conceptual assertion example:

~~~java
var first = client.createPayment(key, request);
var second = client.createPayment(key, request);

assertEquals(first.statusCode(), second.statusCode());
assertEquals(first.body(), second.body());
assertEquals(1, paymentRepository.countByOrderId(request.orderId()));
verify(paymentGateway, times(1)).charge(any());
~~~

The example assumes the API replays identical responses and uses a mocked gateway inside the test. Against real APIs, inspect both the database and appropriate downstream systems or sandboxes.

### 9.2. Same key with a different payload

Send the first request with key `K` and payload `P1`, then send key `K` with payload `P2`. Verify the server rejects the conflict without creating new side effects. Verify the original record keeps its initial fingerprint and outcome.

### 9.3. Identical payloads with different keys

Send two requests with identical payloads under keys `K1` and `K2`. When representing two distinct intents, the system must process both per contract. This test catches buggy implementations that deduplicate by payload hash and mistakenly merge two valid purchases.

### 9.4. Concurrent retries

Launch multiple concurrent requests with the same key and same payload. Verify:

- Only one request executes the business side effect.
- Remaining requests receive the completed response or in-progress status per contract.
- No duplicate records exist.
- Two workers never both claim ownership of the key.
- Raw unique-constraint exceptions are not leaked externally as unhandled errors.

Do not test sequentially only. Race conditions rarely surface when the second request arrives after the first has finished.

### 9.5. Timeout after server processing

Simulate the case where the server commits yet the client misses the response. The client retries with the same key. Verify the server returns the prior outcome without repeating side effects.

This test is crucial for irreversible operations such as order creation, payments, reservations, or dispatches.

## 10. Designing message consumer idempotency tests

Consumer tests should simulate redeliveries and crashes across processing, commit, and ack boundaries.

### 10.1. Redelivering the same message ID

1. Publish message `M` with ID `E-100`.
2. Consumer processes and commits.
3. Redeliver the exact message ID `E-100`.
4. Verify the consumer recognizes the message as already processed.
5. Verify side effects occurred exactly once.

If the consumer uses an inbox table, verify only one row exists for `(consumer_name, message_id)` and business mutations applied once.

### 10.2. Crash after commit, before ack

This is a critical failure window:

1. Consumer writes inbox and business updates in one transaction.
2. Transaction commits.
3. Consumer crashes before ack.
4. Broker redelivers the message.
5. Consumer reads the inbox, sees the message is already processed, and acks without repeating side effects.

Tests must prove database state after redelivery retains only one effect.

### 10.3. Crash before commit

If a consumer crashes before commit, both the inbox record and business updates in the same transaction must roll back together. Upon broker redelivery, the consumer can reprocess the message.

Tests must verify there is no state where the inbox committed while the business update did not.

### 10.4. Two messages with different IDs for one business operation

A producer might accidentally emit the same business command under two distinct message IDs. If both represent one operation, deduplicating purely by message ID will not prevent duplicate side effects.

Tests should verify business operation IDs or domain uniqueness constraints prevent duplicate effects—without collapsing two messages with different IDs when they genuinely represent separate valid intents.

## 11. Testing states and boundary scenarios

A thorough test suite should cover:

| Scenario | Outcome to Verify |
|---|---|
| New key | Creates record and executes business logic exactly once |
| Same key, same payload, completed | Replays outcome without repeating side effects |
| Same key, different payload | Rejects conflict, preserves original outcome |
| Same key in progress | Returns status/wait per contract without executing a second time concurrently |
| Two concurrent requests with same key | Only one claims and runs side effects |
| Transaction rollback | Leaves no completed marker or partial business data |
| Crash after commit, before response | Retry receives stored outcome |
| Crash after commit, before ack | Redelivery does not repeat side effects |
| Already-processed message ID | Consumer skips duplicate effect and acks promptly |
| Different message IDs, same business ID | Domain constraint prevents duplicates if single intent |
| Key expired | Behaves per TTL policy and business uniqueness rules |
| Downstream timeout | Looks up or retries same key without creating a new transaction |
| Duplicate outbox publish | Consumer still handles idempotently |
| Retries exhausted | Moves to traceable error state or DLQ |

Use real-compatible databases or brokers when verifying concurrency semantics, unique constraints, transactions, and redelivery. Mocks alone test invocation logic yet cannot prove real infrastructure synchronization.

## 12. Observing and operating idempotency

Idempotency must be monitored in live environments to detect misused keys, stalled `IN_PROGRESS` rows, or retry spikes.

Useful metrics:

- Counts of new requests vs. replayed requests.
- Count of same-key differing-fingerprint conflicts.
- Count of requests hitting an in-progress key.
- Count of `IN_PROGRESS` records exceeding expected durations.
- Message redelivery rates and deduplicated message counts.
- Retry counts by error type and attempt.
- Dead-letter queue event counts.
- Processing time from first attempt to completion.
- Pending compensations or reconciliations.

Logs should correlate request ID, truncated idempotency key, business operation ID, message ID, trace ID, and resource ID. Never log tokens, credentials, or unnecessary sensitive payloads.

When alerts fire, teams must distinguish:

- Normal duplicates from retries or redeliveries.
- Clients generating fresh keys for the same intent.
- Keys reused with different payloads.
- Dead workers leaving stale `IN_PROGRESS` records.
- Downstream having processed while caller missed the outcome.
- Consumers acking at the wrong boundary or transactions missing the inbox.

## 13. Common mistakes

- **Generating a new key per retry:** servers treat retries as brand-new operations.
- **Hashing payloads as the sole key:** two valid intents with identical payloads get merged.
- **Checking key existence before inserting:** concurrent requests can both pass the check.
- **Missing unique constraints:** multiple instances can claim the same key.
- **Saving idempotency records and business effects in separate uncoordinated transactions:** risks lost outcomes or duplicate side effects.
- **Committing inbox before business updates separately:** crashing between steps drops messages.
- **Acking before commit:** transactions roll back yet brokers never redeliver.
- **Using message delivery tags as message IDs:** redeliveries can carry different identifiers.
- **Deduplicating purely by message ID:** two differently-ID'd messages for one business intent still duplicate side effects.
- **Expiring keys too soon:** late retries execute as new operations.
- **Leaving `IN_PROGRESS` indefinitely:** new requests cannot tell whether to wait, retry, or take over.
- **Retrying permanent errors:** amplifies load and noise with no chance of recovery.
- **Uncoordinated multi-layer retries:** multiplies downstream call volume.
- **Assuming brokers give exactly-once across all side effects:** databases or external APIs can still be called repeatedly.
- **Checking responses only without checking side effects:** two requests can return identical bodies while creating two transactions.

## Idempotency Verification Checklist

- [ ] One business intent keeps one stable key across all retries.
- [ ] New intents receive fresh keys even if payloads match prior intents.
- [ ] Keys have clear caller/tenant and operation scoping.
- [ ] Servers authenticate and check permissions before replaying outcomes.
- [ ] Request fingerprints accurately reflect canonicalized business content.
- [ ] Same key with a differing payload is rejected.
- [ ] Unique constraints or atomic claims prevent race conditions.
- [ ] `IN_PROGRESS` states have leases or recovery workflows.
- [ ] Business writes and idempotency outcomes share one transaction when in the same database.
- [ ] External side effects have downstream keys, outbox, or compensation.
- [ ] Consumers use stable message IDs and durable inbox/deduplication.
- [ ] Inbox records and business updates commit atomically whenever possible.
- [ ] Messages are acked only after durable processing.
- [ ] Retries enforce error classification, backoff, jitter, deadlines, and caps.
- [ ] TTLs exceed retry/redelivery windows.
- [ ] Tests cover sequential, concurrent, crash-before/after-commit, and redelivery paths.
- [ ] Tests check actual side-effect counts rather than comparing responses alone.
- [ ] Metrics and logs link requests, messages, and business operations.

## Conclusion

Idempotency ensures resending the same intent does not double business effects within its designed scope. For APIs, stable keys, fingerprints, unique constraints, and stored outcomes let servers handle retries safely. For messages, inbox markers must commit alongside business updates and acks must happen only after durable processing. External side effects require downstream idempotency, outboxes, or compensation. Tests must exercise sequential retries, concurrent retries, timeouts, crashes, and redeliveries while checking actual side-effect counts to prove safety whenever requests or messages are retried.