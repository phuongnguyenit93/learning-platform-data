# Idempotency and the Impact of Retries

## 1. Why Can Retries Cause Business Logic Bugs?

In distributed systems, a client does not always know whether the server has already processed a request. A client sends a payment creation request, the server records it and forwards the charge to the payment gateway, and the connection drops before the response returns. From the client's perspective, the request simply timed out. If the client sends a new request and the server processes it again, the customer may be charged twice.

This is the problem of **idempotency** and **retries**. The two concepts must be designed together:

- Idempotency determines whether repeating the same operation produces additional business effects.
- Retries are how a client or intermediary tries again when no result has been received or a potentially transient error occurs.

A well-secured API must ensure that retries do not duplicate transactions, bypass limits, repeat side effects, or create opportunities for request replay abuse. This is especially critical for payments, ordering, refunds, permission grants, notifications, and other state-changing operations.

## 2. What Does Idempotency Mean in HTTP?

Under HTTP semantics, a method is idempotent if the intended effect on the server of multiple identical requests is the same as the effect of a single request. In other words, after the first request, resending that request does not mutate business state again.

Idempotency refers to the **intended effect on the server**—it does not require every call to return the exact same status code, response body, processing time, or log entry. For example, the first `DELETE` may return `204 No Content`, while a subsequent one may return `404 Not Found` because the resource has already been deleted; the final state is still that the resource no longer exists.

### Common Semantics of HTTP Methods

| Method | Safe? | Idempotent? | Design Notes |
|---|---|---|---|
| `GET` | Yes | Yes | Read data only; never use GET to create orders, deduct funds, or modify state. |
| `HEAD` | Yes | Yes | Same read semantics as GET, but returns no response body. |
| `OPTIONS` | Yes | Yes | Returns communication capabilities of the resource. |
| `TRACE` | Yes | Yes | Loopback diagnostic method; typically disabled when not needed. |
| `PUT` | No | Yes | Sets resource state to the submitted content; repeating the same content should not create extra side effects. |
| `DELETE` | No | Yes | Aims to make the resource no longer exist; responses across calls may differ. |
| `POST` | No | Not by default | Typically creates a resource or triggers an action; requires extra design for safe retries. |
| `PATCH` | No | Not by default | Depends on the update operation; setting a fixed value can be idempotent, incrementing a balance is not. |

"Safe" means the method is defined for reading and requests no business state changes. Safe methods are also idempotent. Methods defined as idempotent may still generate logs, metrics, or access history for each request; these operational records do not alter the primary business effect.

Do not rely solely on the HTTP method name to conclude an implementation is idempotent. For example:

- `PUT /users/42` setting `displayName` to `An` can be idempotent if resending it preserves that same value.
- If every PUT also increments `version`, sends an email, or awards loyalty points, the implementation introduces additional side effects.
- `PATCH /carts/42` with the operation "set quantity to 3" can be idempotent.
- `PATCH /accounts/42` with the operation "increase balance by 100" is not idempotent; resending it will add the amount again.

Design around the semantics of the operation and data state rather than relying on the client promising to send a request only once.

## 3. Why Clients Cannot Be Sure a Request Succeeded

A request traverses the client, network, proxies/gateways, API server, database, and potentially multiple external services. Failures can occur at any hop. In particular, a timeout only tells the client it did not receive a response in time; it does not prove the server did not execute the operation.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as Database
    participant P as Payment Provider
    C->>A: POST /payments
    A->>D: Save payment request
    D-->>A: Commit succeeded
    A->>P: Capture payment
    P-->>A: Funds charged
    Note over A,C: Connection drops before response reaches client
    C--xA: Timeout
    Note over C: Client does not know if transaction completed
    C->>A: Retry request
    A-->>C: Return result of previous operation
```

If the client initiates a brand-new operation for the retry, the server could create two payments. If the client resends the same operation identifier and the server recognizes it as a repeat, the server can return the stored result without charging again.

Therefore, distinguish between:

- **Request attempt:** a single transmission over the network. Each attempt may have its own request ID for tracing.
- **Logical operation:** a single business intent, such as "pay for order ORD-100". Every retry of that intent must share the same idempotency key.

The request ID helps locate logs for each individual call. The idempotency key helps identify calls belonging to the same business operation. These two values are not interchangeable.

## 4. When Should You Retry?

Retries are only appropriate when the error is likely transient and the operation can be safely resent. Unconditional retries can duplicate side effects, increase load precisely when the system is already overloaded, or trigger a failure loop across services.

| Scenario | Common Handling | Rationale |
|---|---|---|
| Connection error before receiving a response | May retry with limits | Outcome may be unknown; still requires idempotency if the request may have reached the server. |
| Timeout while waiting for a response | Retry with the same idempotency key if the API supports it | The server may have already completed the operation. |
| `408 Request Timeout` | May retry with limits | Request may not have been fully processed; consider gateway and API context. |
| `429 Too Many Requests` | Respect `Retry-After`, back off | The server is enforcing rate limits. |
| `502`, `503`, `504` | May retry with limits if the operation is safe | Typically gateway errors, temporary service unavailability, or upstream timeouts. |
| `400`, `401`, `403`, `404`, `422` | Usually do not retry automatically | Malformed request, unauthenticated, unauthorized, resource not found, or invalid data must be addressed first. |
| `409 Conflict` | Do not retry blindly | Business state or key may be in conflict; inspect error details and resource state. |

These are general guidelines, not absolute rules for every API. Clients must understand the endpoint's error contract. Some systems may define specific retryable cases; a `500` response also does not prove the operation produced no side effects.

### Bounded Retry Policies

- Only retry errors known to be transient.
- Cap the maximum number of attempts and total wait time according to the operation deadline.
- Use exponential backoff: increase wait intervals with each attempt, and add random jitter so clients do not retry simultaneously in lockstep.
- Respect `Retry-After` if returned by the server and compatible with the client's deadline.
- Avoid cascading retries across multiple layers simultaneously. If the client, gateway, and service all retry independently, actual request volume can multiply rapidly.
- Stop retrying once the operation reaches a final outcome, when input data needs correction, or when user intervention is required.

For example, a client might wait roughly 200 ms, 400 ms, 800 ms up to a cap, adding jitter and stopping after a fixed number of attempts. Numbers must be chosen based on actual service latency, deadlines, and load capacity.

## 5. Idempotency Keys for Create or Action Operations

For `POST` or a `PATCH` that is not naturally idempotent, the API can support a client-generated key per business intent. A common convention is the `Idempotency-Key` header:

The client should generate a unique, collision-resistant key for each logical operation (such as a random UUID), avoiding embedding personal data in the key. Keys may be logged in masked or fingerprinted form for correlation, but must never be used in place of an authentication token.

```http
POST /api/payments HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: 7f7f6e7a-1d4d-4c4d-a5a0-81c7e9bcb5c2
Content-Type: application/json

{
  "orderId": "ORD-100",
  "amount": 250000,
  "currency": "VND"
}
```

If the client times out and wants to retry the same operation, it resends the same key and the same business payload. When the user intentionally initiates a new payment, that is a separate logical operation and must use a new key.

### Server Processing Workflow

1. Authenticate the request and verify the principal's permissions on the relevant function, object, and tenant.
2. Validate the format, length, and scope of the idempotency key. The key must be bound to the principal/tenant and operation type; never use the key as an authentication credential.
3. Canonicalize the business payload and compute a request fingerprint (e.g., a hash of method, endpoint, principal/tenant, and canonicalized payload).
4. Attempt to create an idempotency record with a uniqueness constraint for the key scope.
5. If the key is new, record the operation and execute the business logic using an appropriate atomic mechanism.
6. If the key already exists and the fingerprint matches, do not re-execute side effects; return the saved result or report that the operation is still in progress.
7. If the key already exists but the fingerprint differs, reject the request—typically with `409 Conflict`—because one key must not represent two different intents.

A state storage table might have the following structure (PostgreSQL example):

```sql
CREATE TABLE idempotency_record (
    tenant_id       VARCHAR(100) NOT NULL,
    principal_id    VARCHAR(100) NOT NULL,
    operation       VARCHAR(150) NOT NULL,
    idempotency_key VARCHAR(200) NOT NULL,
    request_hash    VARCHAR(128) NOT NULL,
    state           VARCHAR(20) NOT NULL,
    response_code   INTEGER,
    response_body   JSONB,
    resource_id     VARCHAR(150),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at      TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, principal_id, operation, idempotency_key)
);
```

`operation` should distinguish operations with different semantics, such as `payment.create` and `refund.create`. `request_hash` detects key reuse with a different payload. `state` can be `IN_PROGRESS`, `COMPLETED`, or a clearly defined error state. Do not store sensitive data in saved responses unless necessary; if required, enforce access controls, retention limits, and appropriate encryption.

### Handling Repeated and Concurrent Requests

Two requests with the same key can arrive nearly simultaneously. Checking "does it exist yet?" before inserting without a uniqueness constraint creates a race condition: both requests observe no record and both execute the business action.

Use a unique constraint or atomic locking mechanism in the idempotency store. Only one request wins the right to create and own the new operation. The remaining request must read the created state:

- `COMPLETED`: verify permission to read the result, then return the stored result.
- `IN_PROGRESS`: wait within a reasonable bound, or return a response indicating the operation is in progress (e.g., `202 Accepted` or `409 Conflict` per the API contract) with instructions for polling/retrying.
- Same key but different fingerprint: return a conflict error and perform no side effects.

Recording the key and mutating business data should occur within the same database transaction when both live in the same database. If recording the key succeeds while business logic fails, or business logic succeeds before the key is marked complete, state can get stuck or execute twice. Clearly define recovery rules for every state and ensure atomic state transitions wherever possible.

### Service-Layer Orchestration Example

The code snippet below illustrates the service contract; transaction boundaries, unique constraints, and concurrency handling must be implemented in the repository/database:

```java
public PaymentResult createPayment(
        CreatePaymentCommand command,
        Principal principal,
        String idempotencyKey) {

    authorization.require(principal, "payment:create", command.orderId());

    String requestHash = fingerprint(command);
    IdempotencyDecision decision = idempotencyStore.reserve(
        principal.tenantId(),
        principal.id(),
        "payment.create",
        idempotencyKey,
        requestHash
    );

    if (decision.isPayloadConflict()) {
        throw new IdempotencyConflictException();
    }
    if (decision.isCompleted()) {
        authorization.requireCanRead(principal, decision.resourceId());
        return decision.savedPaymentResult();
    }
    if (decision.isInProgress()) {
        throw new PaymentStillProcessingException();
    }

    return paymentWorkflow.startOnce(command, principal, idempotencyKey);
}
```

`reserve` cannot simply be a plain SELECT followed by an INSERT; it must guarantee that only one request wins creation of the key. `startOnce` must persist business state and results using transactions or a state machine. This example also checks authorization before returning a saved result so that a caller whose permissions were revoked cannot read data merely by knowing the key.

## 6. Multi-Service Transactions and External Side Effects

A single database transaction cannot by itself guarantee that an operation at a payment gateway, email service, or inventory system runs only once. Suppose the API calls a payment provider, the provider captures the funds, and the connection times out. The API cannot be sure of the result, and if it sends a new capture command, the customer could be charged again.

Common countermeasures:

- **Propagate idempotency keys:** if the provider supports them, send the same key on every retry of the same logical operation.
- **Transactional outbox:** in one transaction, save the business change and an outbox event. A worker sends the event after commit; the event carries a stable ID so downstream consumers can deduplicate.
- **Idempotent consumer:** consumers store processed event IDs or business operation IDs with a unique constraint; receiving the same event again does not reapply side effects.
- **State reconciliation:** when an external outcome is uncertain, query the transaction by reference ID before deciding to resend.
- **State machine:** model `PENDING`, `PROCESSING`, `SUCCEEDED`, `FAILED`, or appropriate states; define valid transitions and recovery logic if a worker crashes mid-flight.

If an external service neither supports idempotency nor provides a reliable status lookup API, the system cannot automatically guarantee that retrying after an ambiguous timeout is safe. In that case, design unique business reference IDs, reconciliation workflows, or manual review/business compensation processes.

Do not claim a system has "exactly once" semantics merely because you added an idempotency key. In practice, messages or requests can still be delivered multiple times; the system achieves an effectively-once outcome through deduplication and durable state within a defined scope, retention window, and contract.

## 7. Security and Data Integrity Risks

An idempotency key is client-supplied input. Flawed designs can introduce vulnerabilities:

- **Cross-user or cross-tenant replay:** if keys are looked up globally by key string alone, another user could guess or obtain a key and read the response of an earlier operation. Scope keys by tenant, principal, and operation; check resource permissions before returning saved results.
- **Reusing a key with a different payload:** without comparing fingerprints, a client or attacker could accidentally or intentionally turn an old key into a different command. Reject such requests.
- **Treating keys as secrets:** keys do not replace access tokens, signatures, or authorization. Possessing a key never implies permission to view the result.
- **Key-store exhaustion attacks:** an attacker sends countless distinct keys to bloat storage. Restrict key size, operation count, record creation rate, and retention TTL; apply per-principal/tenant quotas.
- **Data leakage in stored responses:** responses may contain personal or payment data. Store only necessary fields, protect stored data, and re-verify permissions on replay.
- **Expiring records too early:** if the TTL is shorter than the real retry window, a delayed request may be treated as a new operation. Retention must match business requirements; high-value transactions should use unique business references or long-lived constraints.
- **Stuck in-progress states:** a worker or server crashes while a record is `IN_PROGRESS`. Use leases/timeouts, recovery mechanisms, and reconciliation; never arbitrarily delete records and rerun side effects.
- **Retry storms:** many clients retrying simultaneously can overwhelm the system. Use backoff, jitter, rate limits, concurrency limits, and circuit breakers appropriately.

Never reuse a single key across all operations for a user. Each logical operation needs its own key; the same key may only be reused across retry attempts of that exact operation. Also never accept client-supplied keys without length and format validation.

## 8. Testing Idempotency and Retries

Testing must verify resulting state and side effects, not just response codes. For a payment creation endpoint, you can build the following test cases:

| Test Case | Action | Expected Result |
|---|---|---|
| Sequential retry | Send two requests with the same key and same payload. | Only one payment/business operation is created; the second returns the stored result or processed state. |
| Concurrent retry | Send multiple requests with the same key nearly simultaneously. | Unique constraint/lock allows only one request to initiate side effects. |
| Different payload | Reuse the key while changing amount or order ID. | Rejected; no second operation created. |
| Different principal | User B uses User A's key. | Cannot read A's result and cannot affect A's operation. |
| Different tenant | Tenant B uses the same key string as Tenant A. | Both scopes are isolated per policy; no cross-tenant data leakage. |
| Timeout after commit | Server completes business logic but response is lost. | Retrying with the same key does not repeat side effects. |
| Mid-execution server crash | Kill worker before/after calling an external service. | Recovers via state machine, reconciliation, and deduplication. |
| Expired key | Resend after record TTL expires. | Behavior matches retention contract; critical transactions remain protected by business references if needed. |
| Overload | Multiple clients retry when server returns `429` or `503`. | Clients respect backoff/Retry-After; server load is not amplified unboundedly. |

Also verify metrics such as external provider call counts, database records created, number of charges, emails dispatched, and state transitions. These metrics prove whether side effects truly happened only once within the design scope.

## 9. Checklist for Designing Retryable Endpoints

- [ ] Methods and business effects are defined; clarified whether the endpoint is naturally idempotent or requires an idempotency key.
- [ ] Clients distinguish request attempts from logical operations and reuse the same key on retries.
- [ ] The API authenticates and authorizes at the functional, object, property, and tenant levels before processing or returning stored results.
- [ ] Keys are scoped by principal/tenant/operation with format, size, and creation-rate limits.
- [ ] Payloads are canonicalized and fingerprinted; reusing a key with a different payload is rejected.
- [ ] Key creation and data mutations are protected against race conditions via transactions, unique constraints, or appropriate locks.
- [ ] Concurrent requests and `IN_PROGRESS` states have explicit response contracts, timeouts, and recovery logic.
- [ ] External side effects are deduplicated, key-propagated, recorded via outbox, or reconciled.
- [ ] TTL is long enough for the retry window and business requirements; stored data is protected.
- [ ] Client retries enforce limits, backoff, jitter, deadlines, and respect `Retry-After`.
- [ ] Tests cover timeouts after commit, concurrent retries, altered payloads, different principals, and mid-flight failures.
- [ ] Logs and metrics trace individual request attempts and logical operations without leaking tokens or sensitive data.

Idempotency ensures a business operation preserves the same effect when a request is resent. Retries help systems recover from transient errors. Only when both mechanisms are designed alongside authentication, authorization, transactions, resource controls, and monitoring can an API handle network failures without turning a single timeout into multiple charges, duplicate orders, or repeated side effects.
