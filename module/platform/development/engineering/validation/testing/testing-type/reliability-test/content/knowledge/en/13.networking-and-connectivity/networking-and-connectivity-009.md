# Verifying zero data loss and zero duplicate operations on retries

*Chapter: Networking and Connectivity*

Within the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, reliability testing must verify that a system preserves correct business state when dependencies slow down, connections drop, responses are lost, or components fail over. A particularly error-prone scenario is **a client sends a request, receives no response, and retries**. The first request may never have reached the server, may still be running, may have committed with its response lost, or may have finished while the acknowledgment failed to arrive. Seeing only a timeout, the client cannot tell what happened.

If the system treats the retry as a brand-new operation, it may create two orders, charge twice, double-record inventory deductions, or emit duplicate side effects. If the system wrongly discards repeated requests, it may lose a valid operation. Therefore, testing must simultaneously prove two properties:

- **Zero loss of acknowledged side effects:** valid committed operations never vanish after timeouts, retries, process restarts, or failovers.
- **Zero duplication of side effects:** multiple deliveries of the same business intent produce a single final outcome under designed semantics.

The core mechanism is typically idempotency combined with transactions, unique constraints, inbox/outbox tables, queryable operation states, and reconciliation procedures. This lesson explains how to design and test these mechanisms on unreliable networks.

## 1. Why retrying requests can lose or duplicate data

### 1.1. Timeouts only mean the client received no result

A timeout is a wait limit at the client or an intermediary layer. It never proves the server failed to receive the request, skipped execution, or did not commit data.

A request passes through multiple steps:

1. Client builds and sends the request over the network.
2. Gateway receives the request and forwards it to the service.
3. Service authenticates, checks idempotency, and begins processing.
4. Service calls databases or dependencies.
5. Business changes commit durably.
6. Service builds the response.
7. Response travels back through gateways and the network.
8. Client receives the response and updates UI or workflow state.

Disconnecting at any step can prevent the client from getting a result. Specifically, if failure strikes after commit but before the client receives the response, the client enters an **outcome unknown** state.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Service
    participant DB as Database
    C->>S: POST /orders (key K)
    S->>DB: Write order
    DB-->>S: COMMIT succeeds
    S--xC: Response lost on network
    C->>C: Timeout, outcome unknown
    C->>S: Resend POST /orders (key K)
    S->>DB: Look up idempotency key K
    DB-->>S: K completed, cached outcome exists
    S-->>C: Return stored outcome
~~~

If the service fails to recognize the retry, it may create a second order. If the service implements idempotency but stores keys non-durably or outside the business transaction, failures can still occur.

### 1.2. Critical failure windows

| Failure timing | Possible state | Risk on retry |
|---|---|---|
| Before leaving client | Server never received request | Retry is typically needed for execution |
| Request in transit | Unknown whether server received it | Either zero or one execution may happen |
| Server received, pre-commit | Task may be running or aborted | Concurrent retry may trigger double execution |
| Inside transaction pre-commit | Transaction may roll back or still run | Must determine transaction outcome |
| Post-commit, pre-response | Data changed, client unaware | Retry without idempotency creates duplicates |
| Response in transit | Server may have finished | Client may time out and resend |
| Client received response, crashed before local persist | Server finished, client restarts | Workflow may resend request |
| Message processed, ack lost | Side effects may have committed | Broker redelivers message; consumer may double-run |

Tests must actively target high-risk windows, especially between commit and acknowledgment. Simulating only server 500 errors before database writes misses post-commit response loss.

### 1.3. Separating requests, transactions, and side effects

These three concepts are not identical:

- **Request:** one message transmission from client to service.
- **Transaction:** a unit of data mutation with commit/rollback boundaries.
- **Business effect:** observable business outcome, such as creating an order, charging money, or issuing a ticket.

One request can spawn multiple transactions or side effects. Multiple requests can represent a single business intent. Tests must identify business intent using a stable key rather than connection IDs or request timestamps.

For instance, a user clicks "Pay" twice due to an unresponsive UI. Two distinct HTTP requests may represent one payment intent. If each carries a different request ID without a shared idempotency key, the backend cannot tell they share one intent.

## 2. Repetition semantics: at-most-once, at-least-once, and exactly-once

### 2.1. At-most-once

At-most-once means an operation runs no more than once within the chosen semantic scope. Systems may drop duplicate requests, yet if the first attempt fails prior to execution without proper retries, the operation may never occur.

The benefit is avoiding duplicate effects within guaranteed bounds. The risk is lost operations if requests or acknowledgments drop and the system lacks safe confirmation and retry mechanisms.

### 2.2. At-least-once

At-least-once allows resending until acknowledgment arrives or retry limits hit. This raises the likelihood of execution, yet the same message or request may be delivered multiple times.

Consumers and endpoints must be idempotent or use deduplication so repeated deliveries do not produce repeated side effects.

### 2.3. Exactly-once requires bounded scope

"Exactly-once" normally holds only inside a defined boundary—such as a single database transaction, one broker producer/consumer pair, or an operation guarded by an idempotency key. It does not automatically extend across multiple services and external providers under arbitrary failures.

When a service writes to its database and then calls a payment provider, both steps span separate systems. If the database commits while the provider response drops, no local transaction automatically rolls back an external charge. Provider-side idempotency, status lookup APIs, outbox/inbox patterns, or saga/compensation workflows are required.

| Semantics | Priority | Risk to manage |
|---|---|---|
| At-most-once | No repeated execution | Operation may never happen if request/ack drops |
| At-least-once | Operation eventually delivered/processed | May arrive multiple times; needs dedup/idempotency |
| Exactly-once within a transaction boundary | Single commit outcome within supported scope | Does not automatically span systems outside the transaction |
| Effectively-once at business level | Retries may happen, yet final outcome yields one side effect | Requires stable keys, durable state, and reconciliation |

When writing test criteria, clarify whether "once" means received once, committed once, published once, consumed once, or one unique business side effect.

## 3. Idempotency: same intent, same result

### 3.1. Definition

An idempotent operation yields no further business state changes when repeated with the same identifier and intent after initial execution. For order creation or payment APIs, clients pass an **idempotency key** so services recognize retries of the same intent.

Example:

- First call with key `order-submit-7f2` creates the order and stores the result.
- Client times out and resends the same key.
- Service finds the completed key and returns the prior result.
- No second order or extra side effect is created.

Idempotency does not mean every request with identical payloads represents one operation. Two identical orders can represent two distinct purchase intents. Keys must be minted at the business-intent boundary and reused across retries of that exact intent.

### 3.2. Key generation and scoping rules

A strong idempotency key should be:

- Generated once per business intent.
- Preserved across timeouts, reconnects, process restarts, and retries.
- High-entropy enough to avoid collisions.
- Scoped by principal/tenant and operation if the system namespaces keys.
- Free of unnecessary secrets or personal data.
- Propagated across every layer processing the same intent.
- Retained long enough to span expected retry and redelivery windows.

Never generate a fresh key on every client timeout. If each resend carries a new key, the server treats it as a new operation and idempotency fails.

Keys can be UUIDs or equivalent random identifiers. When clients generate keys, servers must still enforce ownership and scope so one tenant cannot inspect another tenant's results.

### 3.3. Binding keys to payloads

Servers should store a request fingerprint or meaningful business fields alongside the key. Upon seeing the same key again:

- Same payload/intent: return stored status or result.
- Different payload: reject with an explicit conflict error.
- Key currently processing: return in-progress status or guide client to poll/retry per policy.
- Key unseen: begin single execution.

If a key is reused with a changed payload and the server silently returns the old result, the client may mistakenly assume the new operation ran. Validate payload hashes or canonical representations.

Compute hashes over semantically meaningful business fields. Exclude volatile metadata such as request timestamps, trace IDs, or unstable JSON key ordering if they do not alter intent.

### 3.4. Idempotency records

A record may include:

| Field | Purpose |
|---|---|
| Scope/tenant | Separates namespaces and ownership |
| Idempotency key | Identifies the business intent |
| Operation | Operation type or endpoint |
| Payload hash | Detects key reuse with differing payloads |
| State | In-progress, succeeded, failed-final, or queryable state |
| Business reference | Order ID, payment ID, or transaction ID |
| Response/result reference | Result returnable to the client |
| Created/updated time | Tracks lifecycle and aids investigation |
| Expiry/retention | Controls deduplication record lifetime |
| Version/lease | Supports concurrency control where needed |

Storing full raw responses is optional if responses can be reconstructed from business state. Returned outcomes must stay consistent with the initial run without exposing unauthorized data.

## 4. Persisting idempotency durably and atomically

### 4.1. Why in-memory storage is insufficient

If keys reside only in process memory, restarts or failovers erase history of processed requests. Retries hitting another instance appear fresh and generate duplicates.

Similarly, storing idempotency records in evictable caches or short-TTL stores risks losing keys before clients or brokers stop retrying. Storage durability must match business requirements and the failure model.

### 4.2. Coupling deduplication with business transactions

A key principle is giving idempotency record updates and business mutations an atomic boundary. When supported by the database, store the key, business rows, and result within the same transaction.

Conceptual flow:

1. Receive key and validate scope.
2. Compute payload fingerprint.
3. Begin transaction.
4. Insert or lock idempotency record by unique key.
5. If key already completed, read result and end transaction.
6. If key is new, write business mutations.
7. Save business reference and completed status.
8. Commit transaction.
9. Return response.

If step 6 commits while step 7 fails in a separate transaction, retries can spawn a second operation. Conversely, marking a key completed before business writes commit causes retries to return success when business data does not exist.

### 4.3. Unique constraints and race conditions

Two requests carrying the same key can reach two instances nearly simultaneously. Both could read "key does not exist" and proceed to create data without concurrency constraints.

Enforce unique constraints or equivalent atomic primitives at the idempotency store. Never rely solely on a check-then-insert (`SELECT` then `INSERT`) pattern.

Illustrative schema:

~~~sql
CREATE TABLE idempotency_records (
    tenant_id       VARCHAR(100) NOT NULL,
    operation       VARCHAR(100) NOT NULL,
    idempotency_key VARCHAR(200) NOT NULL,
    payload_hash    VARCHAR(128) NOT NULL,
    state           VARCHAR(30) NOT NULL,
    business_id     VARCHAR(100),
    result_json     TEXT,
    created_at      TIMESTAMP NOT NULL,
    updated_at      TIMESTAMP NOT NULL,
    expires_at      TIMESTAMP,
    PRIMARY KEY (tenant_id, operation, idempotency_key)
);
~~~

Actual schemas must adapt to database engines, types, retention policies, and security rules. Here the primary key enforces uniqueness per tenant, operation, and key.

### 4.4. Illustrative processing flow

~~~text
handle(request):
    scope = authorize_and_resolve_scope(request)
    key = require_idempotency_key(request)
    fingerprint = canonical_payload_hash(request)

    begin transaction

    record = insert_idempotency_if_absent(
        scope, request.operation, key, fingerprint, "IN_PROGRESS"
    )

    if record was not inserted:
        existing = read_record_for_update(scope, operation, key)

        if existing.payload_hash != fingerprint:
            rollback
            return CONFLICT

        if existing.state == "SUCCEEDED":
            result = existing.saved_result
            commit
            return result

        if existing.state == "IN_PROGRESS":
            commit
            return IN_PROGRESS_OR_STATUS_URL

        if existing.state == "FAILED_FINAL":
            result = existing.saved_failure
            commit
            return result

    business_result = apply_business_change(request)

    save_business_reference_and_result(key, business_result)
    mark_idempotency_succeeded(key, business_result)

    commit
    return business_result
~~~

This pseudocode illustrates principles, not production-ready implementation. Unique conflict handling, row locking, isolation levels, transaction retries, and in-progress responses must match the target database. If a transaction rolls back, ensure no orphan in-progress record stays stuck without recovery.

### 4.5. In-progress states and leases

For long or asynchronous work, holding an open database transaction while waiting on external dependencies is unfeasible. Systems may persist an in-progress state with a lease or worker ownership.

Define clearly:

- Who currently owns the work?
- When does the lease expire?
- How can another worker take over?
- How do we distinguish a still-running old worker from a new worker?
- If the old worker returns post-expiry, could it overwrite newer results?
- Which key or fencing token protects side effects?

An expired lease alone does not prove the old worker stopped. Enforce fencing tokens, versions, or conditional atomic updates so stale workers cannot commit after ownership transferred.

## 5. Idempotency for messages and consumers

### 5.1. Why brokers deliver messages multiple times

Brokers typically redeliver when consumers fail to ack, disconnect, or crash:

1. Consumer receives message.
2. Consumer commits business data.
3. Consumer crashes before acking or committing offsets.
4. Broker redelivers the message.
5. A new consumer processes the message again.

This is standard at-least-once behavior. Consumers must handle redeliveries safely without assuming single delivery.

### 5.2. Inbox/deduplication tables

A common pattern persists processed message IDs inside the same transaction as business effects, often called an inbox or processed-message table.

~~~sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(120) NOT NULL,
    message_id    VARCHAR(200) NOT NULL,
    processed_at  TIMESTAMP NOT NULL,
    business_ref  VARCHAR(120),
    PRIMARY KEY (consumer_name, message_id)
);
~~~

Conceptual flow:

1. Consumer receives a message with a stable message ID.
2. Begin database transaction.
3. Insert message ID into `processed_messages`.
4. If the key exists, skip business mutations and finish duplicate handling.
5. If the key is new, apply business changes.
6. Commit business changes and the processed-message row atomically.
7. Ack the message or commit offsets per broker semantics.

Because deduplication and business mutations share one transaction, a pre-commit crash rolls back both so redelivery retries cleanly. If commit succeeds yet the ack drops, redelivery hits the existing message ID and skips duplicate effects.

### 5.3. Transaction boundaries with brokers

Database transactions and broker acknowledgments rarely share a distributed transaction. Commit and ack ordering therefore matters greatly.

| Ordering | Failure | Outcome to handle |
|---|---|---|
| Ack first, business commit second | Consumer crashes post-ack, pre-commit | Message may vanish from broker with no business effect |
| Business commit first, ack second | Consumer crashes post-commit, pre-ack | Message redelivers; inbox must block duplicates |
| Both succeed | Normal | Effect exists and message is acknowledged |
| Transaction rollback | Pre-commit error | Message should retry or route per policy |
| Ack outcome unknown | Connection drops during ack | Broker may redeliver; consumer must be idempotent |

No universal order suits every broker. Use native broker transaction/offset support where available while still verifying database business effects. In many architectures, inbox/outbox clarifies boundaries and aids recovery.

## 6. Transactional outbox for outbound events

### 6.1. The dual-write problem

A service often updates its database and publishes events. When both steps sit outside one transaction:

- Database commits while publish fails: data changed, yet no event emitted.
- Publish succeeds while database rolls back: consumers receive events for nonexistent changes.
- Publish succeeds while ack drops: publisher retries and may emit duplicates.

This is the dual-write problem.

### 6.2. Outbox pattern

An outbox stores outbound events in the same transaction as business changes. A separate publisher reads the outbox and sends events to the broker, carrying stable event IDs for consumer deduplication.

Flow:

~~~mermaid
flowchart TD
    A["Business request"] --> B["Database transaction"]
    B --> C["Business row"]
    B --> D["Outbox event"]
    C --> E["Atomic commit"]
    D --> E
    E --> F["Outbox publisher"]
    F --> G["Message broker"]
    G --> H["Consumer inbox/dedup"]
    H --> I["Business effect"]
~~~

Publishers may emit events multiple times if broker acks are lost. Thus, outbox alone does not guarantee publish-once; it guarantees business mutations and publish intent commit atomically, while consumers use idempotency to handle redelivery safely.

### 6.3. Outbox state and recovery

Persist event ID, aggregate/business ID, sequence, payload reference, creation timestamp, and published state or checkpoint. Implement processes to:

- Retry unpublished events.
- Detect publisher crashes after broker receipt.
- Prevent stale events from overwriting newer state.
- Preserve ordering when required by business logic.
- Monitor outbox backlog and oldest unpublished event age.
- Reconcile published events with consumer states.

Use broker transactions or producer idempotence where supported, while retaining consumer deduplication for business side effects.

## 7. Safe retries over the network

### 7.1. Retry only when semantics permit

Not every failure retries equally. Classify errors:

- **Guaranteed unexecuted:** e.g., request rejected prior to processing per contract. Retryable once input conditions are fixed.
- **Transient without side effects:** retryable per policy.
- **Indeterminate outcome:** timeout or connection reset after possible server processing. Requires idempotency or status lookup.
- **Permanent error:** validation failures or denied permissions; blind retries will not help.
- **Conflict:** same key with differing payload; fail and handle as a business conflict rather than retrying blindly.

Well-behaved clients know whether an operation is idempotent, which errors are retryable, remaining deadlines, and which key must be preserved.

### 7.2. Exponential backoff and jitter

Immediate tight-loop retries overload degraded dependencies further. Exponential backoff stretches wait intervals; jitter spreads retries across clients.

Illustrative example:

~~~text
base_delay = 200 ms
max_delay  = 5 s
attempt    = 1, 2, 3, ...

delay = min(max_delay, base_delay * 2^(attempt - 1))
wait  = random(0, delay)
~~~

Bound both retry count and total deadline. Implementations may use full jitter, equal jitter, or platform policies. When dependencies return `Retry-After`, honor it within deadline and policy bounds.

### 7.3. Retry budgets and amplification

A single business request can trigger multiple dependency calls. Track:

- Initial business requests.
- Total attempts.
- Percentage of requests retried.
- Mean and p99 attempts.
- Total extra traffic induced by retries.
- Retry success rate.
- Final completion time.
- Unique transactions or side effects.

Retry budgets cap retry load within a window. Synchronized client retries can hit dependencies with waves of traffic. Test backoff, jitter, circuit breakers, and admission control together.

### 7.4. Overall deadlines and cancellation

Every attempt must fit inside the operation's overall deadline. Never let retries stretch wait times beyond user commitments.

When clients cancel or deadlines expire, check whether cancellation actually stops server execution. HTTP client cancellation does not roll back committed transactions. If the server accepted and kept running, work may still finish after the client stops waiting.

## 8. Network scenarios to test

### 8.1. Request lost before reaching server

Client emits the request, yet the network drops it before ingress. Server holds no transaction. Retrying with the same key executes the operation for the first time.

Evidence:

- Client scheduled/sent request.
- Gateway lacks matching request ID.
- Retry attempt received.
- One business record created.
- Idempotency record holds one terminal outcome.

### 8.2. Server commits, response is lost

A high-risk failure window. Server committed while client timed out. Retries must return the cached outcome or queryable status.

Evidence:

- Transaction ID and commit position prior to timeout.
- Dropped response or connection reset.
- Retry preserving the exact idempotency key.
- Zero second business records.
- Retry response referencing the same business ID.

### 8.3. Response reaches client, client fails to persist outcome

Client receives the response yet crashes before saving local state. Upon restart, the client resends the operation. The server must recognize the key and return the prior outcome.

Tests focusing only on network drops often miss this scenario. Test client process restarts or local state loss in test environments.

### 8.4. Connection reset during commit

Connections can reset while a database or service commits. Clients do not know whether the transaction succeeded or rolled back. Systems must query transaction state or retry with the same key for safe resolution.

Never classify all connection resets as "uncommitted." Outcomes may be committed, rolled back, or still completing.

### 8.5. Concurrent requests with the same key

Clients or gateways may fire retries before the first call finishes. Two instances receive the same key concurrently.

Tests must verify:

- Unique constraints or atomic claims let only one worker create business effects.
- The second request waits, receives in-progress status, or receives the finished outcome.
- Differing payloads with the same key are rejected.
- Worker crashes do not wedge the key permanently.
- Leases/fencing prevent stale workers from overwriting newer worker results.

### 8.6. Retries after failover

The first request hits the old primary, followed by failover. Client retries against the new primary. Both idempotency records and business state must survive per RPO.

If business rows replicate while idempotency records lag behind, retries can create duplicates. Failover tests must reconcile both datasets and verify shared durability boundaries.

## 9. Idempotency retention and expired keys

### 9.1. Choosing retention

Retention must span:

- Client retry windows.
- Gateway/proxy resend windows.
- Broker redelivery windows.
- Workflow or batch rerun windows.
- Incident recovery windows.
- Operational delays before reconciliation completes.

If keys expire after 10 minutes while brokers redeliver messages up to 24 hours later, late redeliveries can still create duplicates.

### 9.2. Expired keys and late arrivals

Define behavior when an existing key arrives post-retention:

- Treat key as fresh and re-run?
- Keep key tombstones to reject reuse?
- Require clients to look up via business references first?
- Can operations replay safely from event logs?

For financial or irreversible operations, tombstones or unique business constraints may need to outlive response caches. Never purge deduplication markers merely because response caches expired.

### 9.3. Never reuse keys across intents

Clients must never recycle old keys for new intents. Servers should catch payload mismatches and return conflicts. API documentation must specify key scope, retention, replay outcomes, and expired-key semantics.

## 10. Testing zero data loss and zero duplicates

### 10.1. Define invariants upfront

Tests require verifiable boolean assertions. Examples:

- One idempotency key links to at most one final business ID.
- One payment intent creates at most one valid charge.
- One order submission creates one order.
- Recorded totals equal acknowledged totals.
- Each message ID triggers at most one business effect.
- Every pre-fault acknowledged write survives recovery.
- Event sequences show zero gaps when consumers resume.
- Related rows satisfy foreign keys and business invariants.

When business logic legitimately produces multiple sub-effects, specify the exact uniqueness grain. For example, an order has many line items; the goal is one valid order aggregate per submission, not literally one database row.

### 10.2. Prepare a transaction inventory

Before testing, build a list of operations with unique IDs:

| Field | Example |
|---|---|
| Run ID | retry-run-2026-04 |
| Operation ID | submit-000184 |
| Idempotency key | idem-7b... |
| Payload hash | sha256:... |
| Expected business ID | order-... |
| Initial state | NOT_SUBMITTED |
| Acknowledged? | false |
| Expected effects | One order, one outbox event |

Post-test, query by key and reconcile:

- Business row count.
- Idempotency record count.
- Outbox/event count.
- Processed message count.
- External system side-effect counts.
- Terminal state and linked references.

Row counts alone are insufficient. Verify IDs, states, values, and cross-record relationships.

### 10.3. Fault injection matrix

| ID | Injection point | Failure window | Retry behavior tested | Required outcome |
|---|---|---|---|---|
| RETRY-01 | Client/network | Request lost before ingress | Resend same key | One business effect |
| RETRY-02 | Response path | Post-commit, before client receipt | Retry same key | Returns cached result, zero duplicates |
| RETRY-03 | Process | Service crash post-commit, pre-response | Client retries post-restart | Data and key remain durable |
| RETRY-04 | Database | Transaction rollback pre-commit | Retry per policy | Only one successful commit |
| RETRY-05 | Concurrency | Concurrent requests sharing one key | Hit multiple instances | One worker creates effect |
| RETRY-06 | Payload | Same key, different payload | Send conflicting request | Conflict, zero state changes |
| RETRY-07 | Broker | Consumer commits business data, crashes pre-ack | Broker redelivers | Inbox blocks duplicates |
| RETRY-08 | Publisher | Outbox publish succeeds, ack drops | Publisher resends event | Consumer deduplicates |
| RETRY-09 | Failover | Primary changes post-commit | Retry on new primary | Business rows and keys stay consistent |
| RETRY-10 | Retention | Retry near or post-expiry | Resend key | Behavior matches retention contract |

Every scenario requires a baseline, fault ID, injection time, retry count, before/after state, and cleanup method. Test faults individually before combining them.

### 10.4. Step-by-step execution

1. Create a business intent with a unique idempotency key.
2. Record payload hash, transaction inventory, and initial state.
3. Send the initial request and log request/trace IDs.
4. Inject the fault at the chosen window.
5. Log client-observed outcomes: success, timeout, reset, or unknown.
6. Resend the same intent with the same key per retry policy.
7. Optionally send concurrent retries to exercise race conditions.
8. Query idempotency records and business data.
9. Reconcile outbox/inbox tables, messages, and external side effects.
10. Clear faults and verify backlogs and terminal states.
11. Reconcile the full transaction inventory.
12. Classify pass/fail/inconclusive against predefined invariants.

## 11. Example: order creation API

Suppose clients create orders via `POST /orders`. Each user confirmation generates an idempotency key persisted alongside operation status. On timeout, the client retries with the same key.

### 11.1. Expected behavior

- First request creates one order ID and stores the result.
- Response drops post-commit.
- Client times out and retries with the same key.
- Service returns the exact same order ID.
- Database order count remains one.
- Outbox holds one business event by event ID.
- Consumers may receive the event multiple times yet create only one downstream effect.

### 11.2. Reconciliation table

| Call | Key | Client outcome | Server state | Business effect |
|---|---|---|---|---|
| 1 | K-100 | Timeout | Committed order O-55 | Created O-55 |
| 2 | K-100 | Success | Returned stored result | No extra order |
| 3 | K-100 | Success | Returned same result | No extra order |
| 4 | K-101 | Success | Processed new intent | Created new order O-56 |
| 5 | K-100 with different payload | Conflict | Key/payload mismatch | No data modified |

A pass proves calls 1–3 produced a single order, call 4 created an independent intent, and call 5 failed to hijack the old key to alter data.

## 12. Example: payment processing with an external provider

Payments carry high risk because internal services and payment providers do not share a database transaction.

### 12.1. Safe flow

- Create an internal payment intent with a stable ID.
- Send provider requests carrying idempotency keys per provider contract.
- On timeout, never create a new payment intent.
- Query provider status by reference or retry with the same key if contractually permitted.
- Persist the provider transaction ID and terminal state.
- Reconcile provider transactions against internal ledgers.

### 12.2. States to distinguish

| State | Meaning | Action |
|---|---|---|
| Created | Internal intent created | Safe to initiate provider call |
| Submitted | Request sent | Wait for response or look up status |
| Unknown | Timeout, provider status unclear | Query by key/reference |
| Authorized | Provider authorized | Do not issue new authorize with a different key |
| Captured | Funds captured | Record one charge |
| Failed-final | Provider confirmed terminal failure | Permit new flow per business rules |
| Reversed/refunded | Compensating action occurred | Link to original transaction and reconcile |

Never flip `Unknown` to `Failed` merely because of a client timeout. Retrying with a fresh key risks charging twice.

### 12.3. What if the provider lacks idempotency?

When providers omit idempotency keys or reliable lookups, design explicit unknown-handling workflows:

- Supply unique merchant references if provider search supports them.
- Never auto-retry unsafe mutating calls when outcomes are unknown.
- Route the transaction into a reconciliation-needed state.
- Match against settlement files or provider reports.
- Permit follow-up actions only after resolving prior status.
- Issue compensation/refunds if duplicate charges are confirmed.

Client retries alone cannot guarantee zero duplicates if external systems provide no way to identify or query the same intent.

## 13. Measuring correctness after retries and failovers

### 13.1. Quantitative checks

Compute:

- `unique_business_effects`: count of distinct business side effects.
- `duplicate_effects`: side effects exceeding expected count.
- `missing_acknowledged_effects`: acknowledged operations absent post-recovery.
- `unknown_outcomes`: operations lacking resolved terminal state.
- `duplicate_messages`: count of message redeliveries.
- `deduplicated_messages`: repeated messages safely caught and skipped.
- `idempotency_conflicts`: requests reusing keys with differing payloads.
- `retry_attempts`: total attempts executed.
- `recovery_duration`: elapsed time from fault until business flows meet criteria.

Every operation ID should resolve to one terminal business effect or an explicit failure per contract. Never let unknown transactions linger indefinitely without resolution workflows.

### 13.2. Querying and reconciling

Query by idempotency key and business ID:

~~~sql
SELECT
    tenant_id,
    operation,
    idempotency_key,
    payload_hash,
    state,
    business_id,
    created_at,
    updated_at
FROM idempotency_records
WHERE tenant_id = :tenant
  AND operation = :operation
  AND idempotency_key = :key;
~~~

Verify business effects by reference:

~~~sql
SELECT business_id, COUNT(*) AS effect_count
FROM business_operations
WHERE operation_reference = :reference
GROUP BY business_id;
~~~

Exact queries must match application schemas and semantics. Grouping by business key, payment intent, event ID, or aggregate ID may be necessary. Having `COUNT(*) = 1` in one table does not prove downstream side effects happened only once.

### 13.3. Cross-system reconciliation

When flows span multiple components, correlate references across:

- Client operation ID.
- API idempotency key.
- Database transaction/business ID.
- Outbox event ID.
- Broker message ID and offset.
- Consumer inbox key.
- Provider transaction ID.
- Ledger or downstream business reference.

A correlation table exposes where records dropped or duplicated. If a system lacks linking IDs, document the observability gap and add references in the next design iteration.

## 14. Common mistakes

- **Minting a new idempotency key per retry:** servers treat each attempt as a new intent. Keep the same key for one intent.
- **Treating timeouts as failures:** servers may have committed. Handle unknown states and query by reference.
- **Storing keys only in volatile memory/caches:** restarts or evictions wipe dedup history. Persist durably per durability requirements.
- **Saving idempotency records after business commit in a separate transaction:** crashes between steps open a duplicate window. Couple records and effects in one transaction where possible.
- **SELECT-then-INSERT without unique constraints:** concurrent requests both pass the check. Use unique keys or atomic claims.
- **Returning cached results when the same key carries a different payload:** clients may assume the new change took effect. Validate payload fingerprints and return conflicts.
- **Acking messages before business commit:** crashes drop messages with zero effect. Align transaction boundaries and ack ordering.
- **Committing business effects while skipping dedup rows:** redeliveries execute side effects twice. Store inbox rows in the same transaction.
- **Assuming outbox publishes once:** publishers resend after lost acks. Consumers still need idempotency.
- **Expiring keys too early:** late retries or post-failover redeliveries spawn duplicates. Retention must cover retry windows.
- **Ignoring stale workers post-lease expiry:** old workers can commit after new workers take over. Enforce fencing/versions or conditional writes.
- **Checking only row counts:** duplicates and missing rows can cancel out numerically. Reconcile by business ID and invariants.
- **Auto-retrying unknown-state payments:** risks double charges. Query providers first or enforce provider idempotency keys.
- **Testing only pre-commit failures:** misses post-commit response/ack loss windows. Inject faults across every lifecycle stage.
- **Skipping post-failover reconciliation:** idempotency records and business data may replicate asymmetrically. Verify both after switchovers.

## 15. Retry/idempotency test specification template

This YAML template defines reproducible scenarios. Replace placeholders with verified values; never default outcomes to pass.

~~~yaml
experiment:
  run_id: "<unique-run-id>"
  service: "<service-name>"
  business_operation: "<operation-name>"
  environment: "<approved-test-environment>"
  build: "<commit-or-version>"

request:
  operation_id: "<stable-business-intent-id>"
  idempotency_key: "<same-key-for-all-retries>"
  tenant_or_scope: "<authorized-scope>"
  payload_hash: "<canonical-payload-hash>"
  expected_business_effects: 1
  retry_policy:
    max_attempts: "<limit>"
    backoff: "<policy>"
    total_deadline: "<duration>"

fault:
  injection_point: "<request-path-response-path-process-broker-or-network>"
  failure_window: "<before-receive-before-commit-after-commit-before-ack>"
  fault_type: "<drop-timeout-reset-crash-partition>"
  start_condition: "<deterministic-trigger>"
  duration: "<bounded-duration>"
  fault_id: "<unique-fault-id>"

idempotency:
  storage: "<durable-store>"
  unique_scope: "<tenant-operation-key>"
  payload_mismatch_behavior: "conflict"
  in_progress_behavior: "<wait-status-or-retry-after>"
  retention: "<duration>"
  transaction_boundary: "<business-write-and-dedup-atomicity>"

expected:
  same_key_same_payload: "same-final-result"
  same_key_different_payload: "conflict"
  concurrent_same_key: "one-business-effect"
  acknowledged_write_survives: true
  duplicate_business_effects: 0
  missing_acknowledged_effects: 0

evidence:
  request_ids: ["<request-id>"]
  transaction_ids: ["<transaction-id>"]
  business_ids: ["<business-id>"]
  outbox_event_ids: ["<event-id>"]
  message_ids_offsets: ["<message-id-or-offset>"]
  provider_references: ["<provider-reference>"]
  metrics: ["<metric-reference>"]
  logs_traces: ["<artifact-reference>"]

assessment:
  retries_sent: "<count>"
  unique_business_effects: "<count>"
  duplicate_effects: "<count>"
  missing_acknowledged_effects: "<count>"
  unknown_outcomes: "<count>"
  reconciliation: "pass | fail | inconclusive"
  limitations: ["<evidence-gap>"]
~~~

If a test involves no message broker or external provider, mark those fields `not_applicable`. If a side effect cannot be verified, mark `inconclusive` rather than guessing from HTTP responses.

## 16. Checklist for verifying zero data loss and zero duplicates

- [ ] Every business intent has a stable operation ID and idempotency key.
- [ ] All retries of the same intent preserve the key and payload semantics.
- [ ] Servers scope keys by tenant/principal and operation.
- [ ] Differing payloads with the same key are caught and return conflict.
- [ ] Idempotency records are persisted durably with unique constraints.
- [ ] Business writes and dedup records share proper transaction boundaries.
- [ ] Concurrent requests sharing one key produce at most one business effect.
- [ ] In-progress, unknown, and failed-final states carry explicit semantics.
- [ ] Retries enforce limits, backoff, jitter, budgets, and overall deadlines.
- [ ] Post-commit timeouts are tested.
- [ ] Pre-/post-commit and pre-ack process crashes are tested.
- [ ] Message redeliveries are guarded by inbox/dedup tables.
- [ ] Outbox publishers and consumers handle repeated publishes/deliveries safely.
- [ ] Retention spans retry, redelivery, and recovery windows.
- [ ] Failovers preserve business and idempotency state as required.
- [ ] Acknowledged transactions are reconciled post-recovery.
- [ ] Zero duplicate effects, missing effects, or unresolved unknown outcomes remain.
- [ ] Evidence links requests, transactions, events, messages, and provider references.
- [ ] Outcomes are classified pass, fail, or inconclusive per invariants.

## 17. Conclusion criteria

A test passes when all predefined criteria are proven with data:

1. The fault occurred in the target window with evidence at the injection point.
2. Clients or brokers retried per policy.
3. Identical intents were matched via stable keys.
4. Concurrent requests or redeliveries created zero duplicate business effects.
5. Every acknowledged operation survived recovery.
6. Operations with unknown outcomes were queried or reconciled to terminal state.
7. Related state across business tables, outbox, inbox, brokers, and providers remained consistent per contract.
8. SLIs, RTO/RPO, and backlog recovery met targets if within test scope.

Classification:

- **PASS:** all critical invariants verified; zero acknowledged effects lost or duplicated; pending states resolved.
- **FAIL:** acknowledged operations lost, side effects duplicated, or retry/idempotency contracts violated.
- **INCONCLUSIVE:** missing transaction inventory, provider references, commit positions, or telemetry needed to determine terminal state.

Never declare PASS merely because the API returned HTTP 200 or total row counts stayed unchanged. Prove that each intent produced one business outcome and every acknowledged operation survived once the fault cleared.

Request retries are normal in distributed systems; what matters is ensuring retries never alter business outcomes unintentionally. With stable idempotency keys, deduplication stored durably and atomically with business effects, bounded retries, and cross-system reconciliation, teams can prove systems neither lose data nor create duplicate operations during network or component failures.
