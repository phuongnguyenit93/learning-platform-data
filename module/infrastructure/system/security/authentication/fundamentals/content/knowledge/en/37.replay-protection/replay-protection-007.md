# Idempotency: Handling Repeated Requests Safely

> **Chapter:** Replay Protection  
> **Scope:** Module **SECURITY_AUTHENTICATION_FUNDAMENTALS** explores identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. This lesson explains idempotency in APIs and authentication systems: how to retry a request after a timeout without creating extra transactions, credentials, or side effects; how to bind keys to principals and payloads; and how to handle contention, crashes, retention, and the limitations of the mechanism.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain idempotency and distinguish it from replay protection, authentication, and authorization.
2. Identify operations requiring idempotency such as creating transactions, issuing credentials, resetting passwords, delivering webhooks, and creating resources.
3. Design idempotency keys with clear scope, entropy, expiration, and reuse rules.
4. Generate request fingerprints from canonicalized business data.
5. Handle concurrent requests using unique constraints, transactions, and state machines.
6. Design retry behavior for timeouts, lost responses, pre-/post-commit failures, and service restarts.
7. Use transactional outboxes/sagas for side effects outside the database.
8. Prevent key collisions, cross-account reuse, payload mismatches, storage abuse, and response leaks.
9. Implement an idempotency service in Java/Spring and build a test matrix.

## 2. What is Idempotency?

An operation is **idempotent** when repeating the same request within the same context produces the same business effect as executing it once.

Examples:

- A client submits a request to create a payment; the server commits it, but the response is lost over the network.
- The client does not know whether the operation succeeded, so it retries.
- Without idempotency on the server, the retry may create a second payment.
- When the server processes idempotently, the retry is recognized as the same operation and does not create a second side effect.

Idempotency primarily resolves uncertainty when a client retries. It does not prove who sent the request, does not verify tokens, and does not by itself prevent all forms of replay.

### Simple Example

Suppose a client sends:

~~~http
POST /api/transfers
Idempotency-Key: 8d5f...random-value
Content-Type: application/json

{
  "sourceAccount": "A-104",
  "beneficiary": "B-205",
  "amount": 250000,
  "currency": "VND"
}
~~~

The server records the key and the transaction result. When the client resends with the same key, same principal, and same content, the server returns the stored result instead of creating a new transfer.

If the client reuses that key with a different amount, the server must detect the payload mismatch and reject it. It must never silently treat this as a new request.

## 3. How Does Idempotency Differ from Replay Protection?

The two mechanisms are related, yet protect different goals:

| Mechanism | Question | Example |
|---|---|---|
| **Idempotency** | Do repeated requests create additional business side effects? | Retrying payment creation creates only one payment |
| **Replay protection** | Is an already-used proof/credential/message being resent to bypass verification? | A WebAuthn/OIDC/DPoP nonce is accepted only once |
| **Authentication** | Has the requester proven an identity/credential? | Valid JWT signature or passkey assertion |
| **Authorization** | Does the principal have permission to perform the action on the resource? | User is permitted to transfer from this account |
| **Deduplication** | Have two messages with the same event identity already been processed? | Webhook delivery ID already seen |

A request may require both replay protection and idempotency. For example, a webhook has a signature and timestamp to verify its source, a delivery ID to prevent duplicate processing, and a business transaction ID to prevent creating duplicate side effects.

An idempotency key is not a password, access token, or proof of identity. An attacker must never be allowed to perform an operation merely because they know a key.

## 4. HTTP Methods and Idempotency

HTTP defines several methods with idempotent semantics:

| Method | Common Semantics | Notes |
|---|---|---|
| GET | Safe and idempotent | Never use GET to trigger business side effects |
| HEAD | Safe and idempotent | Similar to GET but returns no representation body |
| PUT | Idempotent | Replaces resource state with the specified representation |
| DELETE | Idempotent | Calling again does not delete the resource further |
| POST | Not idempotent by default | May create resources or execute commands; often needs an idempotency key |
| PATCH | Not idempotent by default | Depends on patch document/operation semantics |

HTTP-level idempotent semantics do not mean every implementation is safe. For example, `DELETE` might send multiple emails or create duplicate audit side effects if repeated-call handling is careless.

Conversely, `POST` can be designed idempotently using server-side keys and state. Evaluate actual business effects rather than looking only at the method name.

## 5. When Is Idempotency Needed?

Consider idempotency for operations such as:

- Creating payments, transfers, refunds, or transaction commands.
- Creating accounts, orders, invoices, bookings, or tickets.
- Issuing API keys, client secrets, recovery codes, or credentials.
- Performing password resets or authenticator replacements.
- Sending costly or business-impacting emails/SMS/push notifications.
- Handling webhooks and event deliveries with retries.
- Provisioning/deprovisioning users or workloads across multiple systems.
- Running asynchronous commands from queues.

A shared idempotency table is not necessarily needed for every GET or read operation. Choose places where side effects exist, retries are unavoidable, and the consequences of duplication are significant.

## 6. What is an Idempotency Key?

An idempotency key is an identifier generated by a client or gateway to represent a single logical operation. The server uses this key to recognize retries of the same operation.

A good key needs to:

- Be hard to guess or have high entropy if generated randomly by the client.
- Contain no PII, passwords, access tokens, or business data.
- Have a clearly defined usage scope.
- Never be shared across unrelated principals.
- Never be reused for a different operation within the retention window.
- Have bounded size and format.

Clients can generate a random UUID or a random value with sufficient entropy. The key is not an authentication secret, yet it should not be placed in public logs or treated as an authorization credential.

### Keys Must Be Scoped

Do not look up records by key globally across the entire system. A complete identifier can include:

~~~text
scope:
  tenant_id
  principal_id
  client_id
  operation_name
  idempotency_key
~~~

Scoping prevents one user from accidentally or maliciously colliding with another user's key, and prevents the same key on a different endpoint from being treated as the same operation.

For webhooks, scope can be `provider + endpoint + event type + delivery ID`. For workloads, scope can be `service identity + operation`.

## 7. Request Fingerprinting

An idempotency key only reflects the client's claim that this is the same operation. The server must verify that the payload actually matches the original request.

A **request fingerprint** is a digest computed from a canonical representation of the business-meaningful fields.

For example, a transfer fingerprint should include:

- Source account verified from server-side context.
- Beneficiary ID.
- Amount and currency.
- Action/operation.
- Tenant/resource.
- Transaction version or attributes affecting the outcome.

Do not include in the fingerprint data that varies across retries without affecting business semantics, such as:

- A fresh trace ID.
- A new request timestamp if the timestamp is only for telemetry.
- The `User-Agent` header.
- A rotated authorization token when the principal remains the same.
- Network IP.

Depending on the API, client-supplied account IDs should be replaced with the account resolved after authorization. Never hash raw payloads without canonicalization; JSON key ordering, numbers like `1` vs. `1.0`, Unicode normalization, or default values can cause equivalent requests to yield different digests.

### Canonicalization

One approach:

1. Parse the request against a defined schema.
2. Validate data types, ranges, and required fields.
3. Obtain principal, tenant, account, and permissions from trusted server context.
4. Normalize amount/currency/identifiers per business rules.
5. Build a representation with deterministic field ordering.
6. Compute an HMAC or hash digest per the threat model.

Example:

~~~text
canonical_transfer_v1:
  tenant = tenant-9
  principal = user-104
  source = account-A104
  beneficiary = beneficiary-B205
  amount_minor_units = 250000
  currency = VND
  operation = TRANSFER
  version = 1
~~~

Versioning the canonical format enables controlled schema evolution. If the canonicalization algorithm changes, the server needs to know which version created older records.

## 8. Basic Idempotency Flow

A typical flow:

1. Authenticate the request and obtain principal/client/tenant from trusted context.
2. Check authorization for the action/resource.
3. Validate the request and compute the canonical fingerprint.
4. Find or create a record under the idempotency scope.
5. If no record exists, atomically claim the key and execute business logic.
6. Persist the result along with completion state.
7. Return the response.
8. If a repeat request arrives with the same key and fingerprint, return the stored result.
9. If the same key arrives with a different fingerprint, return a conflict.

~~~mermaid
flowchart TD
    A["Receive request"] --> B["Authenticate and authorize"]
    B --> C["Validate and canonicalize payload"]
    C --> D["Compute request fingerprint"]
    D --> E["Lookup scoped idempotency key"]
    E --> F{"Record exists?"}
    F -->|"No"| G["Atomically claim key"]
    G --> H["Execute business operation"]
    H --> I["Persist result and COMPLETED state"]
    F -->|"Yes"| J{"Fingerprint matches?"}
    J -->|"No"| K["409 Conflict"]
    J -->|"Yes, completed"| L["Return stored result"]
    J -->|"Yes, in progress"| M["Return pending/retry guidance"]
    I --> N["Respond"]
    L --> N
~~~

Authentication and authorization must still be checked on every retry request. Never return prior result data to a different principal merely because they guessed or know the key.

## 9. Idempotency Record State Machine

A record may have the following states:

| State | Meaning | Behavior on Retry |
|---|---|---|
| `IN_PROGRESS` | Key claimed, operation running | Return pending, wait, or provide `Retry-After` |
| `COMPLETED` | Business outcome committed | Return stored result |
| `FAILED_FINAL` | Operation failed and failure outcome saved per policy | Return corresponding error |
| `RETRYABLE` | System confirmed no side effect occurred and retry is safe | Allow worker/client to proceed per rules |
| `EXPIRED` | Retention window elapsed | Deduplication under that record is no longer guaranteed |

Not every exception can be marked `RETRYABLE`. If a service calls a payment provider, the provider processes it, and the response is lost, the system does not know whether the side effect happened. Reconciliation via provider transaction ID or a provider-side idempotency key is required.

### Terminal States and Errors

Distinguish:

- Validation errors before claiming the key: the request can be fixed and sent with a new key per contract.
- Authorization errors: do not store a successful result; every retry must still check permissions.
- Deterministic business failures before side effects: can store `FAILED_FINAL` so retries with the same key receive the same result.
- Timeouts with unknown side effects: keep pending/unknown state and reconcile; never blindly re-run.
- Infrastructure failures before processing begins: can permit retry after verifying no side effect occurred.

## 10. Atomicity and Handling Concurrent Requests

Two identical requests can arrive almost simultaneously. If code performs:

1. `SELECT` to check the key does not exist.
2. Both requests see no record.
3. Both create the payment.

then idempotency is broken.

Solutions:

- Unique constraint over the full key scope.
- Atomic key insert/claim operation.
- DB transaction spanning business record creation and idempotency record completion when possible.
- Row locks or conditional updates so only one worker owns the operation.
- The other request reads `IN_PROGRESS`/`COMPLETED` state instead of executing side effects.

~~~sql
CREATE TABLE idempotency_record (
    tenant_id          VARCHAR(100) NOT NULL,
    principal_id       VARCHAR(200) NOT NULL,
    operation_name     VARCHAR(100) NOT NULL,
    key_hash           VARCHAR(128) NOT NULL,
    request_fingerprint VARCHAR(128) NOT NULL,
    state              VARCHAR(24) NOT NULL,
    response_status    INTEGER,
    response_body      TEXT,
    created_at         TIMESTAMP NOT NULL,
    expires_at         TIMESTAMP NOT NULL,
    completed_at       TIMESTAMP,
    PRIMARY KEY (
        tenant_id,
        principal_id,
        operation_name,
        key_hash
    )
);
~~~

Illustrative DDL; data types, collations, indexes, and transaction isolation must fit the actual DB. Do not make `key_hash` globally unique if the key scope includes tenant/principal/operation.

### Atomically Claiming a Key

An `INSERT` with a unique constraint and duplicate-key conflict handling can be used. Only the transaction whose insert succeeds earns the right to execute business logic. The request that loses the race reads the existing record and applies fingerprint/state rules.

Do not rely on homegrown distributed locks when DB unique constraints and transactions solve the problem. If a distributed lock is used, lease expiry, owner tokens, fencing tokens, and crashes must be handled so an old worker cannot continue committing after its lock expires.

## 11. Database Transactions and Business Side Effects

If the idempotency record and business mutation reside in the same database, perform them in a single transaction:

1. Claim key.
2. Create business record.
3. Store response/result reference.
4. Mark `COMPLETED`.
5. Commit.

If the transaction rolls back, both the business record and idempotency completion roll back. If the commit succeeds yet the response is lost, the retry sees `COMPLETED` and returns the old result.

Never save `COMPLETED` before the business mutation commits. If the record reports success while the payment was never created, retries will not repair the state.

For side effects outside the database, a single transaction is insufficient.

## 12. External Side Effects: Transactional Outbox and Sagas

Example: creating a payment in the database and then calling a payment provider:

- A DB transaction creates the payment intent and an outbox event.
- A worker reads the outbox and calls the provider with a stable idempotency key.
- The provider returns a provider transaction ID.
- The worker stores the result and marks the event processed.
- If the worker crashes after the provider processes the call but before updating the DB, the worker retries with the same provider key so the provider deduplicates.

~~~mermaid
sequenceDiagram
    autonumber
    participant API as Application API
    participant DB as Database
    participant W as Outbox worker
    participant PSP as Payment provider

    API->>DB: Claim idempotency key + create payment intent + outbox
    DB-->>API: Commit
    API-->>API: Return accepted/pending
    W->>DB: Read pending outbox event
    W->>PSP: Create payment with stable provider idempotency key
    PSP-->>W: Provider payment ID/result
    W->>DB: Store result and mark outbox complete
    Note over W,PSP: Retry uses same provider key after timeout
~~~

The outbox guarantees the event is persisted alongside the business transaction, though workers may deliver an event multiple times. Consumers and providers still require idempotency/deduplication.

For multi-system workflows, a saga can use compensation steps when already-executed side effects cannot be rolled back. Compensation does not erase history; it creates a reversing business operation.

Never claim exactly-once delivery across a distributed network using only an idempotency table. In practice, systems achieve at-least-once delivery combined with idempotent processing and reconciliation.

## 13. Retries, Timeouts, and Crash Recovery

Clients need to know when to retry:

| Scenario | Recommended Behavior |
|---|---|
| Unable to connect before request reaches server | Retry with the same key |
| Server returns validation error before processing | Fix request per contract; use a new key if payload changed |
| Server committed `COMPLETED` but response was lost | Retry with the same key to retrieve the result |
| Server reports `IN_PROGRESS` | Wait or poll status; do not mint a new key |
| Server timeout, status unknown | Retry with same key or query operation status |
| Provider timeout after possible execution | Retry with same provider key or reconcile |
| Server crashes before commit | Transaction rolls back; key can be reclaimed per policy |
| Server crashes after commit before response | Retry returns stored result |

Clients should not generate a new key on every retry. Doing so turns one logical operation into multiple distinct operations.

### Retry Budget

Retry design requires:

- Exponential backoff and jitter.
- Bounds on retry count and total retry duration.
- Respecting `Retry-After` when provided by the server.
- Never retrying deterministic errors such as 400/401/403/409 indefinitely.
- Keeping the key stable for the same logical operation.
- Using operation IDs to query status for asynchronous requests.

## 14. Response Replay and Sensitive Data

When a request repeats, the server can return the stored response. However, not every response should be persisted verbatim.

Notes:

- Never store access tokens, refresh tokens, passwords, OTPs, or recovery codes in response snapshots.
- Do not store personal data beyond what is necessary.
- For responses containing sensitive data, re-verify authentication and authorization before returning.
- Store resource IDs/statuses instead of full bodies and reconstruct the current response per permissions.
- Clearly define which response statuses/headers are replayed.
- Do not replay headers with changing values such as `Date`, trace IDs, or `Set-Cookie` when inappropriate.
- Never return another principal's response even with the same idempotency key.

Idempotency records are security-sensitive data: they require access controls, encryption at rest where appropriate, retention policies, and auditing.

## 15. Retention and Key Expiration

Idempotency records do not necessarily need to be kept forever. Retention must exceed the maximum retry window and align with the business lifecycle.

Examples:

- Simple APIs: a few hours or one day depending on the contract.
- Payments/orders: may require longer retention per reconciliation rules.
- Webhooks: retention aligned with the provider's retry window and event history.
- Credential issuance: operation IDs/audit records may be kept longer than deduplication key records.

When a record expires:

- Old requests are no longer guaranteed to be deduplicated.
- Clients should not reuse old keys for a new operation.
- Systems must define how key reuse after expiry is handled.
- For financial transactions, unique business references may need to outlive the idempotency cache.

Never delete an `IN_PROGRESS` record solely due to a short TTL if a worker may still be executing. Use leases/heartbeats and reconciliation to determine whether a worker died or the operation is still pending.

## 16. Idempotency in Credential Issuance and Authentication

Idempotency is useful for authentication operations with side effects:

- Creating a recovery grant.
- Issuing an API key or certificate.
- Registering an authenticator.
- Rotating a refresh token.
- Creating an OAuth authorization artifact or client registration.
- Sending costly notifications.

For example, a client retries an API key issuance request because the first response was lost. Without idempotency, the server could create multiple active keys while the client never knows the secrets of the earlier ones.

Design:

- Key scope bound to principal/client and operation.
- Fingerprint includes credential type, purpose, audience, scopes, and policy version.
- Record stores key ID/resource ID and status, never the plaintext secret.
- Secrets are displayed only once; if the response is lost after issuance, the plaintext secret cannot be replayed from a verifier hash.
- Can return issued status and require revoking the unreceived key, or use a controlled new activation/rotation flow.

This is a critical distinction: business idempotency does not mean the server can always replay a one-time secret. The contract must define how lost responses containing secrets are handled.

## 17. Webhook Idempotency and Event Deduplication

Webhook providers typically retry when consumers time out or return non-2xx responses. Consumers must verify signatures/timestamps first, then deduplicate by event ID or delivery ID.

Flow:

1. Verify signature against the provider secret/key.
2. Check timestamp/replay window if supported by the protocol.
3. Extract event ID from the verified payload/header.
4. Atomically claim the event ID within the provider/account scope.
5. Validate event type and schema.
6. Apply business updates idempotently.
7. Persist outcome and return acknowledgement.

Do not deduplicate solely by raw payload hash; two distinct legitimate events may have identical payloads. Prefer stable provider-assigned event IDs.

Webhook signature validation and event deduplication are separate layers. An already-processed event ID never permits skipping signature verification for a new request.

## 18. Idempotency and Replay Attacks

An attacker can deliberately replay valid requests. Idempotency limits duplicate side effects, but is not a complete replay defense:

- If the endpoint does not authenticate the principal, an attacker can still send the first request.
- If the idempotency scope is too broad, an attacker can cause key collisions or make legitimate requests receive wrong results.
- Once a record expires, an old request may create side effects again.
- If an endpoint returns sensitive responses to unauthorized callers, keys could be abused to exfiltrate data.
- If a request changes its payload without server fingerprinting, the same key could be used for different content.

For authentication proofs, nonces, challenges, timestamps, audiences, signatures, one-time consumption, and replay caches are still required per protocol.

For financial operations, in addition to idempotency keys, enforce business invariants such as unique transaction references, balance/limit checks, transaction state machines, and reconciliation.

## 19. Abuse Controls and Protecting the Idempotency Store

Idempotency stores can be abused to increase load or consume storage:

- Flooding endless random keys to create records.
- Sending the same key with different payloads to trigger conflicts.
- Leaving many operations in `IN_PROGRESS`.
- Using oversized keys or request bodies to inflate hashing/storage costs.
- Attempting to guess keys or exploit response replay.
- Racing requests to trigger multiple side effects.

Controls:

- Restrict key size and character set.
- Rate-limit by principal/client/tenant and operation.
- Bound the number of pending records and lease durations.
- Cap payload size and canonicalization cost.
- Enforce TTL/retention and controlled cleanup.
- Unique constraints and atomic claims.
- Monitor conflict rates, duplicate rates, long-pending operations, and storage growth.
- Never return response snapshots if current authorization does not permit it.
- Protect status-lookup endpoints from enumeration.

Do not use IP as the sole scope; NAT and proxies cause many users to share IPs. Verified principal/client/tenant are the essential scope components.

## 20. Java/Spring: Idempotency Data Model

Example records:

~~~java
enum IdempotencyState {
    IN_PROGRESS,
    COMPLETED,
    FAILED_FINAL,
    RETRYABLE
}

record IdempotencyScope(
    String tenantId,
    String principalId,
    String operation,
    String keyHash
) {}

record IdempotencyRecord(
    IdempotencyScope scope,
    String requestFingerprint,
    IdempotencyState state,
    String resourceId,
    Integer responseStatus,
    Instant createdAt,
    Instant expiresAt
) {}

sealed interface ClaimResult {
    record Acquired(IdempotencyRecord record) implements ClaimResult {}
    record Existing(IdempotencyRecord record) implements ClaimResult {}
    record PayloadConflict() implements ClaimResult {}
}
~~~

### Claiming and Processing a Transfer

~~~java
@Service
class TransferCommandService {
    private final IdempotencyRepository idempotency;
    private final TransferRepository transfers;
    private final TransferAuthorizer authorizer;
    private final FingerprintService fingerprints;

    TransferCommandService(
            IdempotencyRepository idempotency,
            TransferRepository transfers,
            TransferAuthorizer authorizer,
            FingerprintService fingerprints) {
        this.idempotency = idempotency;
        this.transfers = transfers;
        this.authorizer = authorizer;
        this.fingerprints = fingerprints;
    }

    @Transactional
    TransferResult create(
            AuthenticatedPrincipal principal,
            String idempotencyKey,
            CreateTransferRequest request) {

        TransferIntent intent = authorizer.authorizeAndResolve(
            principal, request
        );
        String fingerprint = fingerprints.forTransfer(
            principal, intent
        );
        String keyHash = fingerprints.hashKey(idempotencyKey);

        ClaimResult claim = idempotency.claim(
            principal.tenantId(),
            principal.id(),
            "CREATE_TRANSFER",
            keyHash,
            fingerprint
        );

        if (claim instanceof ClaimResult.PayloadConflict) {
            throw new IdempotencyPayloadConflictException();
        }

        if (claim instanceof ClaimResult.Existing existing) {
            IdempotencyRecord record = existing.record();
            return switch (record.state()) {
                case COMPLETED -> transfers.findResult(record.resourceId());
                case IN_PROGRESS -> throw new OperationInProgressException();
                case FAILED_FINAL -> throw new StoredOperationFailureException();
                case RETRYABLE -> throw new RetryPolicyRequiredException();
            };
        }

        Transfer transfer = transfers.create(intent);
        idempotency.complete(
            principal.tenantId(),
            principal.id(),
            "CREATE_TRANSFER",
            keyHash,
            transfer.id()
        );
        return TransferResult.from(transfer);
    }
}
~~~

This is a skeleton example. `claim` in the repository must use a unique constraint/atomic insert and match the fingerprint inside the transaction. When a new record is created, the business mutation and completion record must commit in the same transaction if using the same database. Never use an unlocked `SELECT`-then-`INSERT` because of race conditions. Existing results must be returned only after verifying the principal, authorization, and current read permissions on the resource.

### Fingerprint Canonicalization

~~~java
record TransferIntent(
    String sourceAccountId,
    String beneficiaryId,
    long amountMinorUnits,
    String currency,
    String tenantId
) {}

String canonical(TransferIntent intent) {
    return String.join("|",
        intent.tenantId(),
        intent.sourceAccountId(),
        intent.beneficiaryId(),
        Long.toString(intent.amountMinorUnits()),
        intent.currency(),
        "TRANSFER_V1"
    );
}
~~~

This is a simple illustration; production code should use unambiguous length-prefixed/delimited encoding or standard canonical serialization. Never concatenate strings carelessly if field values might contain the delimiter character.

## 21. Java/Spring: Idempotent Webhook Consumer

~~~java
@Transactional
void handleWebhook(VerifiedWebhook event) {
    boolean firstDelivery = inboxRepository.insertIfAbsent(
        event.providerId(),
        event.eventId()
    );

    if (!firstDelivery) {
        return;
    }

    webhookBusinessHandler.apply(event);
    inboxRepository.markProcessed(
        event.providerId(),
        event.eventId()
    );
}
~~~

`VerifiedWebhook` must only be constructed after verifying signature, timestamp, and provider identity. The inbox insert needs a unique constraint on provider/event ID. If business updates and inbox records share the DB, commit in one transaction; if there are external side effects, use an outbox and idempotency at downstream consumers/providers.

## 22. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Client generates a new key per retry | Every retry becomes a new operation | Keep key stable for the same logical operation |
| Key lacks principal/tenant scope | Cross-user collisions or response leaks | Scope by tenant, principal, client, and operation |
| Not comparing request fingerprints | Same key can swap payload | Canonical fingerprint and conflict on mismatch |
| Non-atomic `SELECT` then `INSERT` | Race creates duplicate side effects | Unique constraint and atomic claim |
| Saving `COMPLETED` before business commit | Record says succeeded while resource does not exist | Commit mutation and completion in one transaction |
| Calling external provider inside DB transaction then blindly retrying | Provider may have processed before timeout | Outbox, provider idempotency key, and reconciliation |
| Treating idempotency as replay protection | Replayed proofs/tokens may still pass | Separate nonces/challenges/replay caches |
| Returning stored response without permission checks | Another principal retrieves data | Authenticate/authorize every retry |
| Replaying raw responses containing secrets | Leaks tokens/API keys/recovery codes | Do not snapshot secrets; use resource references |
| Deleting `IN_PROGRESS` on simple TTL | Worker still running leads to duplicate side effects | Leases/heartbeats/reconciliation |
| Retention too short | Late retries recreate side effects | Retention aligned with retry window and business needs |
| Infinite retention | Unbounded storage growth and stale data | TTL, cleanup, and controlled archiving |
| Hashing raw JSON payloads | Equivalent requests produce different fingerprints | Schema validation and canonicalization |
| Retrying all errors indefinitely | Overload and duplicate risk | Retry budget, backoff, jitter, error classification |
| Treating key as bearer authorization | Anyone knowing the key can invoke endpoint | Still authenticate and authorize independently |

## 23. Idempotency Test Matrix

| Test | Expected Result |
|---|---|
| First request with new key | One operation created |
| Same key, same principal, same payload after `COMPLETED` | Returns same operation/result, no new side effect |
| Same key with different amount/beneficiary | Conflict, original operation unchanged |
| Same key under different principal | Does not return first principal's result; scopes separated |
| Same key under different operation | No collision due to operation scoping |
| Two concurrent requests with same key/payload | Only one worker creates side effects |
| Two concurrent requests with same key/different payload | One claims; the other gets conflict |
| Response lost after commit | Retry returns stored result |
| Process crashes before DB commit | Transaction rolls back; retry handled per state |
| Process crashes after commit before response | Retry receives `COMPLETED` result |
| External provider times out after processing | Retry with same provider key or reconcile; no second payment |
| `IN_PROGRESS` record with valid worker lease | Retry receives pending/`Retry-After` |
| Worker dies and lease expires | Recovery worker reconciles before re-running |
| Key reaches end of retention | Reuse behavior clearly defined; business invariants still protect |
| Authorization revoked before retry | Sensitive data not returned and new side effects disallowed |
| Stored response contains secret | Test catches it; secrets must not be snapshotted |
| Overly long key or invalid characters | Rejected per validation |
| Sending thousands of random keys | Rate limits/quotas protect store |
| Duplicate webhook event ID | Business handler executes only once |
| Webhook invalid signature with existing event ID | Still rejected because signature verification precedes dedup |
| Lost credential issuance response | No duplicate active credentials; one-time secret handled per contract |
| Retry with rotated Authorization token, same principal | Still recognizes operation via defined scope/fingerprint |
| Canonical payload with different JSON key order | Fingerprint matches if semantics match |
| Invalid currency/amount representation | Validation rejects before claim |

Tests must measure the count of created business records, ledger entries, emails/SMS, provider calls, and events; checking HTTP status codes alone is insufficient.

## 24. Scenario Analysis

### Scenario A: Payment Committed but Response Lost

A client sends a `POST` to create a payment. The server commits the payment, but the connection drops before returning the response. The client retries with the same idempotency key.

**Analysis:** The server locates the `COMPLETED` record with matching scope and fingerprint, verifies current authorization, and returns the stored resource/result. No new payment is created.

### Scenario B: Same Key with Altered Payload

A client sends key `K` to transfer 100,000 VND, then resends key `K` for 900,000 VND.

**Analysis:** The fingerprints differ. The server returns a conflict, leaves the original operation intact, and does not change the amount.

### Scenario C: Two Concurrent Requests

Two threads simultaneously check that the key does not exist and both issue money transfer commands.

**Analysis:** `SELECT`-then-`INSERT` is insufficient. Unique constraints and atomic claims determine the sole owner of the key; the other request reads state.

### Scenario D: Provider Processed Call but Worker Timed Out

An outbox worker calls a payment provider. The provider creates the transaction, but the response is lost; the worker does not know the outcome.

**Analysis:** Use the same provider idempotency key on retry or query by merchant reference. Do not generate a new key and submit as a fresh payment. Reconcile status before marking complete.

### Scenario E: API Key Issued but Response Containing Secret Was Lost

The issuance service created the key and stored only its verifier, yet the client never received the plaintext secret due to a network failure.

**Analysis:** The server cannot recover plaintext from the verifier. The contract should show the key in pending/active state, allow revoking the unreceived key, and issue a new key under control; never store plaintext long-term just to replay responses.

## 25. Design and Operations Workflow

Before implementing idempotency, determine:

1. Which logical operations need deduplication and which side effects could be duplicated?
2. Who generates the idempotency key and does it have proper entropy/format/size?
3. What tenant, principal, client, and operation make up the scope?
4. Which business fields belong in the request fingerprint and how are they canonicalized?
5. How does same-key/different-fingerprint return a conflict?
6. Does the state machine cover `IN_PROGRESS`, `COMPLETED`, `FAILED_FINAL`, `RETRYABLE`, and `EXPIRED`?
7. Is key claiming atomic and protected by a unique constraint?
8. Do business mutation and idempotency completion share a transaction?
9. Do external side effects have an outbox, downstream idempotency keys, and reconciliation?
10. How are retries/timeouts/crashes classified; how does the client keep keys stable?
11. Do response snapshots contain secrets or data disallowed from replay?
12. What are the retention, TTL, cleanup, and key-reuse policies?
13. Is authorization re-checked before replaying a response?
14. Are rate limits, quotas, and monitoring in place for pending/conflict/storage growth?
15. Have duplicate deliveries, races, process crashes, and provider timeouts been rehearsed?

## 26. Key Takeaways

- **Idempotency makes retries safe with respect to side effects.** The same logical operation does not create duplicate business outcomes.
- **Idempotency differs from replay protection.** Authentication, authorization, nonces/challenges, and protocol-specific replay defenses are still required.
- **Keys must have scope and fingerprints.** Same key with different payload must conflict; never silently mutate the prior operation.
- **Atomic claiming is mandatory under concurrency.** Use unique constraints/transactions instead of unlocked `SELECT`-then-`INSERT`.
- **Business mutations and idempotency completion should commit in the same transaction** when sharing a database.
- **External side effects require outboxes, downstream keys, and reconciliation.** Distributed networks are typically at-least-once paired with idempotent processing.
- **Timeouts do not equal failures.** When side effects are uncertain, retain pending/unknown state and reconcile before re-running.
- **Response replay still requires authorization.** Never let a key become a credential or data-leak vector.
- **Retention and retry contracts must be explicit.** Expired records may lose deduplication guarantees; business invariants may need to outlive them.
- **Credential issuance must handle one-time secrets separately.** Plaintext secrets cannot be replayed if the system stores only verifiers.

Idempotency is a contract among the client, API, database, and downstream systems. When keys are bound to the right principal and payload, claims are atomic, results are persisted at the right moment, and external side effects have reconciliation, retries can be safe without turning one operation into multiple transactions.
