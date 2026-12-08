# Idempotency and Anti-Replay for Side Effects

APIs often receive the same request multiple times even when the client only intended to perform an action once. A client may time out after the server finished processing, a proxy may retry, a mobile app may resend upon losing connectivity, or an attacker may replay a captured request. For read-only operations, repeated requests rarely cause harm. For payments, refunds, order creation, permission grants, or sending notifications, each repeated execution can create additional side effects.

Idempotency allows an operation to be resent without creating additional business effects. Anti-replay helps detect and reject a previously used message or request. The two techniques are related yet serve different purposes: a legitimate retry should receive the result of the prior operation, whereas an unauthorized replay must typically be rejected. API design must distinguish these two cases and store sufficiently reliable state to handle concurrent requests, mid-flight failures, and multiple instances.

## 1. Side effects and risks when requests are repeated

A side effect is an observable change outside the return value of a function. In an API, a side effect can be:

- Writing a new record or changing an order's status.
- Charging money, issuing a refund, recording a payment, or changing a balance.
- Sending an email, SMS, webhook, or push notification.
- Issuing an API key, creating a session, granting permissions, or revoking credentials.
- Reserving seats, holding inventory, creating a shipment, or starting a background job.
- Publishing an event to a message broker or calling an external service.

A common scenario is a client sending a payment request, the server calling the payment provider and the transaction succeeding, yet the response is lost on the way back. The client sees only a timeout and resends the request. If the API treats the second request as a new transaction, the customer could be charged twice.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant P as Payment Provider
    C->>A: POST /payments
    A->>P: Charge 500.000
    P-->>A: Payment accepted
    A--xC: Response lost / timeout
    C->>A: Retry POST /payments
    A->>P: Charge 500.000 again
    P-->>A: Second payment accepted
```

The problem does not lie in the client retrying. Distributed networks cannot guarantee the client always knows whether the server completed processing. The API must be designed so that retries are recognized as the same business intent.

## 2. Distinguishing idempotency, retries, and replay attacks

### 2.1. Idempotency

An operation is idempotent when executing it one or more times with the same intent and the same inputs produces the same business effect as executing it once.

In REST/HTTP, `GET`, `HEAD`, `PUT`, and `DELETE` are defined as idempotent by protocol semantics. This does not automatically guarantee the API's code obeys those semantics. For example, `DELETE` may return `204` the first time and `404` subsequently while the final state remains identical; conversely, if every `PUT` call sends another email or deducts more money, the implementation creates unintended side effects.

`POST` is typically used for creating or executing commands and is usually non-idempotent. APIs can add an idempotency key mechanism so clients can retry safely.

### 2.2. Legitimate retries

A retry is when a client resends a request because it did not receive a reliable result. Retries can stem from timeouts, connection errors, HTTP 502/503/504, or SDK retry policies. The client may not know whether the previous attempt was processed.

For legitimate retries, the API should recognize the same operation and return the recorded result, or indicate that the operation is still in progress. The API does not execute side effects again.

### 2.3. Replay attacks

A replay attack occurs when a party resends an observed request or message to repeat an action, reuse authentication evidence, or cause unauthorized effects. For example, an attacker captures an HMAC-signed request and resends it repeatedly while the signature remains valid.

For replay attacks, the goal is usually to reject reuse. Single-use nonces, timestamps, request signatures, and stores recording used nonces are common mechanisms.

| Mechanism | Purpose | When receiving the same value again |
|---|---|---|
| Idempotency key | Identify the same business intent for safe retries | Return prior result or in-progress status |
| Single-use nonce | Prove the request has never been used before | Reject the request if the nonce already appeared |
| Timestamp | Limit the age of a signed request | Reject requests outside the time window |
| Request signature | Prove the request was created by the key holder and content is unmodified | Verify signature; signature alone does not prevent replay |

Do not treat nonces and idempotency keys as two names for the same thing. If a client retries with a new nonce on each attempt, the server may treat each attempt as a new request. If a client retries with the same idempotency key, the server can recognize the same operation and return the prior result.

## 3. Designing idempotency keys

An idempotency key is a unique identifier generated by the client for a single business intent. The client sends the same key on every retry of that operation. When starting a new operation, the client generates a new key.

Example:

```http
POST /api/payments HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: 8d5b2f30-8b72-4f41-aac2-61e9f7b3c2a1
Content-Type: application/json

{
  "orderId": "ORD-42",
  "amount": 500000,
  "currency": "VND"
}
```

If the client receives no response, it resends the request with the same key and the same content. The server looks up the key's state, determines whether the operation has completed, and returns the appropriate result.

### 3.1. Requirements for keys

- Generated using a cryptographically secure random generator or UUID with an appropriate entropy source.
- Bounded in length and format to prevent malformed input.
- Reused intact across retries of the same operation.
- Must not contain personal data, account numbers, or secret data.
- Must not be treated as a credential or proof of authorization.

Idempotency keys do not need to be kept secret. An attacker knowing a key should not be able to execute the operation without passing authentication, authorization, and other business checks.

### 3.2. Uniqueness scope of a key

Do not use the key alone as a system-wide unique key without considering the subject and action. Two independent clients could accidentally generate the same string; or the same client could use an identical key for two different operation types.

A key scope typically includes:

```text
tenant_id + client_or_subject_id + operation + idempotency_key
```

For example, a key used for `payments:create` by client `partner-17` in tenant `tenant-4` does not collide with the same string from another client. Scope selection must fit the business model; if a transaction must be unique at the order level, a separate business constraint on `order_id` is still needed.

### 3.3. Binding the key to a request fingerprint

The server must verify that submissions sharing a key genuinely represent the same request. A fingerprint can be built from:

- Normalized HTTP method and route.
- Operation or API version.
- Tenant and authenticated subject/client.
- Body after parsing and normalization per the API contract.
- Business-impacting headers such as currency or account context.

Do not include arbitrary headers in the fingerprint because headers like `Date`, `User-Agent`, tracing IDs, or header ordering can change across retries without altering business intent. Explicitly choose meaningful fields and normalize them consistently.

Example:

```text
request_fingerprint = SHA256(
    canonical_method || canonical_path || canonical_payload || business_context
)
```

If the same key has a different fingerprint, the API must reject the request. Otherwise, a key originally used to pay for order A could be reused to pay for order B or with a different amount.

Storing the raw request body is not strictly necessary. You can store the hash/fingerprint, minimal metadata, and sanitized results. For payloads containing sensitive data, avoid storing plaintext copies merely to support idempotency.

## 4. Storing idempotency state on the server

For APIs running multiple instances, idempotency state must live in a shared store or a system with appropriate consistency. Per-instance local memory is insufficient: the first attempt may hit instance A, the retry may hit instance B, and B would not know the operation was processed.

A storage table might include:

| Field | Purpose |
|---|---|
| `tenant_id` | Tenant scope |
| `principal_id` | Authenticated user or client |
| `operation` | Business action name |
| `idempotency_key` | Client-sent key |
| `request_fingerprint` | Detects key reuse with a different payload |
| `state` | `IN_PROGRESS`, `SUCCEEDED`, `FAILED`, or defined states |
| `resource_id` | Created transaction or resource ID |
| `response_status` | HTTP status of the completed result |
| `response_snapshot` | Replayable portion of the response if needed |
| `created_at`, `expires_at` | Record lifecycle |
| `updated_at` | Tracks processing progress |

Simplified SQL schema example:

```sql
CREATE TABLE idempotency_records (
    tenant_id            VARCHAR(64) NOT NULL,
    principal_id         VARCHAR(128) NOT NULL,
    operation            VARCHAR(100) NOT NULL,
    idempotency_key      VARCHAR(128) NOT NULL,
    request_fingerprint  BYTEA NOT NULL,
    state                VARCHAR(20) NOT NULL,
    resource_id          VARCHAR(128),
    response_status      INTEGER,
    response_snapshot    JSONB,
    created_at           TIMESTAMP NOT NULL,
    updated_at           TIMESTAMP NOT NULL,
    expires_at           TIMESTAMP NOT NULL,
    PRIMARY KEY (
        tenant_id, principal_id, operation, idempotency_key
    )
);
```

`BYTEA` and `JSONB` types are PostgreSQL examples. Other databases can use equivalent binary and JSON types. Do not store access tokens, API keys, or secrets in idempotency records.

A unique constraint is a critical defense so two concurrent requests cannot create two records for one key. Do not rely solely on code like "SELECT first, if missing then INSERT" because two instances can both read that it does not exist and both execute side effects.

## 5. Idempotent request processing workflow

A baseline flow:

1. Authenticate the caller and resolve principal and tenant.
2. Check function permissions, resource permissions, and input validation.
3. Read the idempotency key, validate format, and compute the request fingerprint.
4. Attempt to create an `IN_PROGRESS` record via an atomic operation or transaction with a unique constraint.
5. If created successfully, this request becomes the owner of this execution.
6. If the key already exists, compare fingerprints and read the current state.
7. If fingerprints differ, reject the key reuse.
8. If already `SUCCEEDED`, verify the current caller is still authorized to receive the result and return the stored response.
9. If `IN_PROGRESS`, return the in-progress status per the API contract; do not run side effects again.
10. When processing finishes, save the result and transition the state consistently.

```mermaid
flowchart TD
    A[Receive request] --> B[Authentication and authorization]
    B --> C[Normalize request, compute fingerprint]
    C --> D[Atomically claim idempotency key]
    D --> E{Key already exists?}
    E -->|No| F[Set IN_PROGRESS]
    F --> G[Execute business logic]
    G --> H[Save result and SUCCEEDED]
    H --> I[Return response]
    E -->|Yes| J{Fingerprint matches?}
    J -->|No| K[Reject key reuse]
    J -->|Yes| L{State?}
    L -->|SUCCEEDED| M[Check permission to receive result]
    M --> N[Return stored response]
    L -->|IN_PROGRESS| O[Return in-progress status]
    L -->|FAILED| P[Apply defined retry policy]
```

The ordering of authorization before returning a cached response is critical. The caller's permissions may have been revoked since the first attempt. An idempotency record is not a ticket granting eternal access to read the result; the API must verify the current caller is still permitted to receive that data.

## 6. Handling concurrent requests

Two requests with the same key can arrive nearly simultaneously. If both read "no record yet" and run business logic, idempotency has failed.

Approaches to use:

- Unique constraints and transactions so only one request claims the key.
- Atomic insert-if-absent or compare-and-set in the data store.
- Distributed locks with leases and fencing tokens when operations require holding a lock longer than a transaction.
- Conditional state transitions so only the current owner can finalize the record.

Example of claiming a key with SQL:

```sql
INSERT INTO idempotency_records (
    tenant_id, principal_id, operation, idempotency_key,
    request_fingerprint, state, created_at, updated_at, expires_at
)
VALUES (
    :tenant_id, :principal_id, :operation, :key,
    :fingerprint, 'IN_PROGRESS', CURRENT_TIMESTAMP,
    CURRENT_TIMESTAMP, :expires_at
)
ON CONFLICT DO NOTHING;
```

The application must check the number of inserted rows. If zero rows were inserted, the request must read the existing record and act according to its state; it must not proceed to call the payment service.

If using distributed locks, account for paused processes, expired leases, and stale requests resuming after the lock was granted to a new owner. Fencing tokens or versioning mechanisms prevent an old owner from overwriting a new owner's result. For short operations within a single database, transactions and unique constraints are generally simpler.

## 7. Managing state and mid-flight failures

Not all errors carry the same meaning. The API must distinguish errors occurring before side effects, errors guaranteed not to have executed side effects, and indeterminate outcomes due to timeouts after an external system may have processed the request.

| Scenario | Idempotency handling to consider |
|---|---|
| Validation fails before claiming key | Can reject without saving a record, per API contract |
| Authorization fails | Do not execute side effects; do not return old results if caller lacks permission |
| Key claimed, business logic not started | Can release or retain state for controlled retries |
| Business logic completes and result saved | Mark `SUCCEEDED`, replay result |
| Business logic fails definitively before side effect | Record `FAILED` or allow retry per policy |
| Timeout calling provider, unknown if processed | Hold state requiring reconciliation; do not immediately create a new transaction |
| Process crashes while `IN_PROGRESS` | Have mechanisms to detect stuck records and recover safely |

### 7.1. Never release a key when the outcome is unknown

Suppose the API sends a charge request to a provider and the connection times out. If the API deletes the idempotency record and allows retries as a new request, the provider could receive two charges. When the outcome is unknown, keep the state pending reconciliation and use the same provider idempotency key when querying or retrying.

Do not transition `IN_PROGRESS` to `FAILED` merely because the client timed out. A client-side timeout does not prove business execution failed. Use states like `UNKNOWN` or `RECONCILING` if you need to represent an indeterminate outcome.

### 7.2. Replaying completed responses

The response snapshot should contain only the result portion needed for replay, such as status code, resource ID, and sanitized response body. Do not store all headers or cookies by default. Do not store tokens, `Set-Cookie`, authentication details, or unnecessary data.

If the resource changed after the initial attempt, the API must decide whether the replay contract returns the original result or the current representation. For payment creation, returning the original receipt or payment ID is usually appropriate. For profile update endpoints, returning either the original operation result or current resource per the published contract works.

## 8. Preserving idempotency across external systems

A single database transaction cannot automatically wrap writing data and calling a payment, email, or message broker system. Situations can occur where the database committed yet the process crashed before sending the external request, or the provider processed it yet the API failed to save the result.

For external side effects, combine:

- Idempotency keys at the inbound API.
- Transactional outbox to record intent to emit events in the same transaction as database changes.
- Idempotency keys or unique reference codes when calling providers if the provider supports them.
- Consumer deduplication so messages delivered multiple times do not create multiple effects.
- Reconciliation jobs to cross-check state when outcomes are uncertain.
- Sagas or compensating procedures for multi-service workflows that cannot use distributed transactions.

Example payment flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant DB as Database + Outbox
    participant W as Worker
    participant P as Payment Provider
    C->>A: POST payment + Idempotency-Key K
    A->>DB: Claim K and create PENDING payment
    A->>DB: Commit payment + outbox event
    A-->>C: 202 Accepted + payment ID
    W->>DB: Read outbox event
    W->>P: Charge with provider key bound to payment ID
    P-->>W: Charge result
    W->>DB: Update payment and outbox state
    C->>A: Retry with same key K
    A->>DB: Read result of prior operation
    A-->>C: Return payment ID/current status
```

An outbox ensures intent to send an event is not lost between database commit and publish. Workers may still dispatch messages multiple times, so consumers must deduplicate or call providers using a stable idempotency key. Never generate a new provider key on each retry.

Not every provider supports idempotency. If unavailable, find a mechanism to query transactions by unique merchant reference, check status before resending, or design a manual reconciliation workflow. End-to-end exactly-once cannot be guaranteed merely by saving a key at the API.

## 9. Anti-replay for signed requests

Idempotency solves repeated side effects caused by retries. For requests requiring message-level replay protection, clients can be required to sign request content and include a timestamp and nonce.

A request may look like:

```http
POST /api/transfers HTTP/1.1
X-Client-Id: partner-17
X-Request-Timestamp: 1795000000
X-Request-Nonce: 1e9a6a34-2c2a-4b6a-9c2d-3c8f1a5d9e01
X-Content-SHA256: <body-digest>
X-Signature: <request-signature>
Content-Type: application/json

{"source":"A-100","destination":"B-200","amount":500000}
```

The signature should cover critical components such as:

- Normalized HTTP method.
- Path and query normalized by a single rule.
- Timestamp and nonce.
- Body digest.
- Client ID or key ID.
- Business headers requiring protection.

The server recomputes the signature from received content and verifies it via HMAC or asymmetric signature per an agreed protocol. Do not invent ad-hoc ambiguous string concatenation; client and server must share the same canonicalization, encoding, and algorithm. With HMAC, secret keys must be managed per client or workload; with asymmetric signatures, the server verifies using registered public keys.

A valid signature proves the request was created by the key holder and content was not altered per the algorithm. It does not inherently prevent the request from being replayed. An attacker can copy the body, timestamp, nonce, and signature and resend them intact within the valid time window.

## 10. Timestamps and single-use nonces

### 10.1. Limiting request age

Timestamps allow the server to reject requests that are too old or skewed too far from server time. For example, a system might allow a maximum drift of a few minutes depending on requirements and clock synchronization.

Timestamps alone are insufficient to prevent replays within the accepted window. The exact same signed request can be sent multiple times during that window if the server does not record nonces.

Clocks between client and server must be synchronized. Overly wide windows increase replay opportunity; overly narrow windows can reject legitimate clients during clock skew or slow networks. Set thresholds based on risk, empirical observation, and handle clock drift properly.

### 10.2. Storing used nonces

A nonce is a unique value for a single signed request. After verifying the signature and timestamp, the server must atomically claim the nonce within the client/key scope and time window. If the nonce already exists, reject the request as a replay.

Example storage key:

```text
replay:{client_id}:{key_id}:{nonce}
```

An equivalent of `SET key value NX EX ttl` in Redis can be used so only one request claims the nonce and it auto-expires after the acceptance window. The TTL must be long enough to cover the period a request can be accepted, plus an appropriate clock skew margin.

Processing order must be consistent:

1. Validate format, size, and timestamp.
2. Verify client/key is still active.
3. Compute and verify the request signature.
4. Check function permissions, resource scope, and required business conditions.
5. Atomically claim the nonce before performing side effects.
6. If the nonce already exists, reject the replay.
7. Proceed with business processing.

Do not claim a nonce before verifying the signature if that allows outsiders to send fake nonces to exhaust storage or squat on valid nonces. However, claiming the nonce must happen before side effects. If a valid request fails after the nonce was claimed, the client may need to create a new request with a new nonce while using the same idempotency key to guarantee the operation is not duplicated.

### 10.3. Nonce store must be shared and atomic

If each API instance stores nonces in its own memory, the first request hitting instance A and a replay hitting instance B could both be accepted. The nonce store must be shared or have routing mechanisms ensuring all requests in the same scope go through a store with appropriate consistency.

If the nonce store is unreachable, endpoints requiring anti-replay should not silently bypass the check. Behavior can be temporary rejection or falling back to an evaluated backup mechanism. Capacity limits, TTLs, nonce-count monitoring, and protection against floods of junk nonces are needed.

## 11. Combining idempotency keys with nonces

A request can use both:

- The idempotency key identifies business intent across retries.
- The nonce proves each signed message is fresh and unused.

For example, a client sends an initial request with idempotency key `K` and nonce `N1`. On timeout, the client re-signs the same content and key `K`, generating a new nonce `N2`. The server accepts the new message because `N2` is unused, looks up idempotency key `K`, and returns the prior result or in-progress status. If an attacker replays the original request with `N1`, the server rejects it because the nonce was already claimed.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant N as Nonce Store
    participant I as Idempotency Store
    C->>A: Request K + nonce N1 + signature S1
    A->>N: Claim N1
    N-->>A: New nonce
    A->>I: Claim idempotency key K
    I-->>A: Execute operation
    A-->>C: Response lost
    C->>A: Retry K + nonce N2 + signature S2
    A->>N: Claim N2
    N-->>A: New nonce
    A->>I: Lookup K
    I-->>A: Existing completed result
    A-->>C: Return prior result
    C->>A: Replay original N1/S1
    A->>N: Claim N1
    N-->>A: Already used
    A-->>C: Reject replay
```

This combination is useful when an API requires request signing while also needing to support retries. If an API only needs to prevent duplicate side effects from retries in a trusted client-server environment, idempotency keys alone may suffice. Add nonces/signatures only when the threat model demands message replay protection or request integrity verification.

## 12. Protecting idempotency results and access rights

Idempotency records may hold resource IDs, payment states, or response snapshots. Someone who knows a key must not automatically be able to read that data.

Every retry must:

- Authenticate the caller like a normal request.
- Verify the caller belongs to the exact tenant and principal scope that created the record.
- Check current permissions before returning a response snapshot.
- Compare fingerprints to ensure the same business intent.
- Never return headers or sensitive fields no longer permitted to be viewed.

If a user had permissions revoked after the first attempt, the API may withhold the old response even though the prior operation completed. It can return a minimal status or require the caller to hold appropriate permissions. Retaining idempotency outcomes and permission to read outcomes are two distinct decisions.

Do not use idempotency keys like passwords. Do not put them in URLs, public logs, or metric labels unnecessarily. In storage, restrict table read access, encrypt sensitive data, and set appropriate retention periods.

## 13. Retention and cleanup

If records are deleted too early, late client retries may be treated as new operations and create side effects again. If kept forever, storage grows unbounded and may retain sensitive responses longer than necessary.

TTLs should be based on:

- Maximum retry window permitted for SDKs/clients.
- Processing and reconciliation times of external systems.
- Business window during which a duplicate operation remains dangerous.
- Audit, financial, and data retention requirements.
- Likelihood of clients resending requests after extended offline periods.

For payments or order creation, a business constraint lasting longer than the idempotency TTL may be needed, such as an order having at most one active payment attempt or a unique merchant reference. Do not rely on short TTLs to prevent duplicate transactions across the entire business lifecycle.

Cleanup processes should purge expired response snapshots and metadata per policy, while keeping required audit aggregates or reference codes if regulations mandate. Never delete an `IN_PROGRESS` record merely for exceeding TTL if external side effects have not been reconciled.

## 14. Common implementation mistakes

**Generating a new idempotency key for every retry.** The server will treat each request as a new operation. Clients must retain the original key until a final outcome is received or the business process ends.

**Same key without comparing request fingerprints.** A client or attacker can reuse a key with a different amount, resource, or payload. Reject when fingerprints mismatch.

**Storing keys only in single-instance memory.** Retries hitting another instance will not see prior state. Use a shared store and atomic claim operations.

**Using SELECT then INSERT without a unique constraint.** Two concurrent requests can both execute side effects. Enforce uniqueness in the database or via equivalent atomic primitives.

**Marking FAILED on client timeout.** Timeouts do not prove the provider did not execute the transaction. Keep an indeterminate state and reconcile before resending.

**Using timestamps alone for anti-replay.** Requests can still be replayed within the timestamp window. Single-use nonces or equivalent mechanisms are needed.

**Assuming HMAC signatures prevent replay.** Signatures protect request integrity and origin; an exact copy still has a valid signature. Timestamps and nonces are required for anti-replay.

**Returning response snapshots without verifying current permissions.** A user whose permissions were revoked could read old data. Re-authenticate and re-authorize before replaying responses.

**Deduplicating only at the API but not at providers/consumers.** Workers or messages can be processed multiple times. Propagate stable idempotency references downstream and implement deduplication.

## 15. Testing idempotency and replay protection

Tests must verify both responses and business effects. A request returning `200` or `202` does not prove side effects occurred only once.

| Scenario | Outcome to verify |
|---|---|
| Send initial request with new key | Only one operation is claimed and processed |
| Resend same key, same payload after completion | Prior result returned; no new side effects created |
| Send same key with different payload | Rejected; does not alter initial operation |
| Two concurrent requests with the same key | Only one request executes side effects |
| Retry while state is `IN_PROGRESS` | Side effects do not run in parallel; in-progress status returned per contract |
| Client times out after provider processes | Retry does not create a second provider transaction |
| Process crashes after database commit before publishing event | Outbox lets worker continue dispatching without losing intent |
| Consumer receives same event multiple times | Deduplication prevents duplicate business processing |
| Resend used nonce with valid signature | Rejected as replay |
| New nonce with old idempotency key | Prior result or processing status returned, no new side effects |
| Timestamp outside window | Rejected before business execution |
| Invalid signature or tampered body | Rejected; nonce/key not illegitimately occupied |
| Nonce store unreachable | Does not silently bypass anti-replay |
| Caller loses permission after initial attempt | Cannot read response snapshot beyond current permissions |
| Idempotency record TTL expires | Behavior aligns with long-term business anti-duplication constraints |

Integration tests across multiple API instances or concurrency simulations should verify atomic claims. Inspect the database, provider mocks, outbox, message broker, and audit logs to confirm actual side-effect counts. Mid-flight failure tests should simulate timeouts after the provider accepted yet before the API saved the response.

## 16. Checklist for designing endpoints with side effects

Before releasing an endpoint that creates or mutates data, confirm:

- [ ] Identified side effects and consequences if a request is executed twice.
- [ ] Decided whether the endpoint needs idempotency keys, nonces/signatures, or both.
- [ ] Idempotency keys are scoped to the appropriate tenant, principal, and operation.
- [ ] Request fingerprint covers method, route, payload, and critical business context.
- [ ] Same key with differing payload is rejected.
- [ ] Key claiming is atomic via unique constraints or equivalent primitives.
- [ ] `IN_PROGRESS`, completed, failed, and indeterminate states are handled clearly.
- [ ] Retries create no new side effects and do not replay data beyond current permissions.
- [ ] Providers and message consumers have corresponding idempotency/deduplication.
- [ ] Timestamps and nonces are verified if the threat model requires anti-replay.
- [ ] Nonces are stored in a shared store, claimed atomically, and have appropriate TTLs.
- [ ] Behavior when the database, nonce store, or provider fails is defined.
- [ ] Reconciliation exists for indeterminate results and cleanup exists for expired records.
- [ ] Tests cover concurrency, retries, replays, permission revocation, and actual side effects.

## 17. Design principles

For APIs with side effects, assume requests can arrive multiple times and responses can be lost after business execution finishes. Idempotency keys identify the same intent for safe retries; request fingerprints prevent key reuse across differing payloads; shared state stores and atomic claim operations prevent multiple instances from executing the same operation.

When message-level anti-replay is required, use request signatures together with timestamps and atomically stored nonces. Signatures do not prevent replay on their own; timestamps do not stop copies within the acceptance window; nonces do not replace idempotency for legitimate retries. For side effects across external systems, combine outboxes, provider idempotency, consumer deduplication, and reconciliation to handle mid-flight failures.

**The goal is not to assume the network delivers only once. The goal is to guarantee a single business intent produces only its authorized effect, whether the request is retried, sent concurrently, or replayed.**
