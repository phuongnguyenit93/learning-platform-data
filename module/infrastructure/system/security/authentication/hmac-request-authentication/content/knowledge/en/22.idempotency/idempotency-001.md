# What Is Idempotency in HTTP APIs and HMAC Request Authentication?

## Learning Objectives

In the **Idempotency** chapter, *idempotency* is the ability to perform an operation multiple times while the **intended effect on system state** remains the same as performing it once. In HTTP APIs, this concept is especially important when the client **does not know whether the first request was processed** due to a timeout, connection error, or lost response, and therefore needs to resend the request.

This lesson belongs to the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module: designing HTTP request authentication using **HMAC with a shared secret**, constructing a **canonical request** from the method, URI, and headers/body per the contract, verifying signatures, preventing replay with timestamp/nonce, managing key rotation, testing proxies/gateways, and distinguishing **authentication** from **authorization**.

After completing this lesson, you can:

- State the definition of **idempotency** and distinguish it from **safe methods**, **replay protection**, **deduplication**, **at-most-once**, and "exactly once" claims.
- Explain why `GET`, `PUT`, and `DELETE` are defined by HTTP with different semantics than `POST`; avoid equating method properties with backend implementation outcomes.
- Point out the risks when a **response is lost after the server commits**, especially for payments, order creation, sending emails, or emitting events.
- Design an **Idempotency-Key** per **logical operation**, principal/audience scope, request fingerprint, result retention period, and handling of concurrent requests.
- Include the Idempotency-Key in the **HMAC canonical request**, while still generating a **fresh timestamp, nonce, and MAC** for each signed attempt.
- Illustrate how to use **Java 17** to verify HMAC, prevent nonce replay, and simulate idempotency when a client retries after a timeout.
- Identify the boundaries between **anti-duplication mechanisms**, transactions, key rotation, proxies/gateways, authorization, and limitations in multi-node deployments.

## 1. Definition: What Does Idempotent Mean?

In mathematics, a transformation `f` is called idempotent if:

```text
f(f(x)) = f(x)
```

For example, setting a field's value to `ACTIVE` twice can leave the same final state as setting it once. Conversely, **adding 1** twice does not produce the same result as adding it once.

In HTTP, `RFC 9110` defines this in terms of the **intended effect on the server**: multiple identical requests sent consecutively have the same intended effect as a single request. This **does not require** the status code, response body, access logs, audit events, or network cost to be completely identical across submissions.

### 1.1. An Intuitive Example

Suppose a resource has an initial state:

```json
{
  "id": "file-123",
  "state": "DRAFT",
  "retryCount": 0
}
```

Two ways of handling it:

```text
(A) PUT /v1/files/file-123/state
    {"state":"ACTIVE"}

    Attempt 1 -> state=ACTIVE
    Attempt 2 -> state=ACTIVE
    Attempt 3 -> state=ACTIVE

    Final intended effect: state=ACTIVE

(B) POST /v1/files/file-123/increment-retry-count
    {}

    Attempt 1 -> retryCount=1
    Attempt 2 -> retryCount=2
    Attempt 3 -> retryCount=3

    The final intended effect accumulates.
```

The snippet above **illustrates semantics**; when building real APIs, choosing `PUT` or `POST` also has to match the resource model and HTTP contract. An endpoint named `/state` does not automatically guarantee idempotency if its handler executes unwanted new side effects on every receipt.

### 1.2. Idempotency Does Not Mean "The Server Does Nothing on the Second Attempt"

A `PUT` can be processed multiple times by the server and:

- Write an access log for each request.
- Update monitoring metrics.
- Return `201 Created` on the first attempt, and `200 OK` or `204 No Content` on subsequent attempts.
- Perform certain validation checks or create audit records according to policy.

Therefore, **idempotent** primarily refers to the **intended effect under HTTP semantics**, not that **all overall side effects and all responses are identical**. If an operation has an effect that must not be repeated (such as debiting funds), a clearer business idempotency mechanism is required.

### 1.3. "Setting State" vs. "Creating Another"

| Intent | Behavior when sent twice | Idempotent by design? |
| --- | --- | --- |
| Set `state=ACTIVE` on the same resource | Same target state | Usually yes, if the handler follows the semantics. |
| Replace the entire representation at the same URI with `PUT` | Same target representation | Yes under `PUT` HTTP semantics; may need a precondition to avoid overwriting a newer version. |
| Delete a resource with `DELETE` | Target resource still no longer exists | Idempotent in **intended effect**; the response may differ. |
| Increment a counter by 1 | Two increments result in 2 | **No**. |
| Create a new order from an identical payload | May create two orders | **No**, without business-level protection. |
| Transfer 120,000 VND twice | Risk of debiting twice | **No**, unless the API has an idempotency contract and backend protection. |

**Key takeaway:** Identical request content is a signal, but **is not sufficient** to determine whether two requests belong to the same logical operation. A user may **intentionally buy the same product twice**. The system must distinguish a "retry of an old transaction" from a "new transaction with identical data."

## 2. Safe, Idempotent, and Cacheable Are Three Distinct Concepts

### 2.1. HTTP Methods Have Distinct Semantics

Under HTTP semantics:

| Method | Safe? | Idempotent per standard? | Notes |
| --- | --- | --- | --- |
| `GET` | **Yes** | **Yes** | Used to read a representation; the client does not request a state change. |
| `HEAD` | **Yes** | **Yes** | Same read semantics as GET, but without sending a response content body. |
| `OPTIONS` | **Yes** | **Yes** | Queries capabilities/communication options. |
| `TRACE` | **Yes** by semantics | **Yes** | Often disabled on systems for security reasons; not directly related to business APIs. |
| `PUT` | **No** | **Yes** | Creates/replaces resource state at a specified URI. |
| `DELETE` | **No** | **Yes** | Requests removal of the target association/resource per API semantics. |
| `POST` | **No** | **Not guaranteed** | Lets the server process per its own semantics; may create resources/transactions. |
| `PATCH` | **Not guaranteed by HTTP standard** | **Not guaranteed** | Can be designed as an idempotent patch operation, depending on the patch document and logic. |

**Safe** means the client does not request a **state-changing effect**; the server may still record logs and metrics. **Idempotent** means multiple identical requests have the **same intended effect** as a single request. **Cacheable** is a separate property concerning whether a response can be reused under HTTP cache rules, and does not follow from idempotency.

Note: an implementation **can violate** these semantics—for example, `GET /transfer?amount=...` debiting funds. That is a dangerous design; naming the method `GET` does not make the transaction safe in practice.

### 2.2. Idempotent PUT/DELETE Still Need Concurrency Control

Example:

```text
T1: PUT /v1/files/123   -> content A
T2: PUT /v1/files/123   -> content B
T3: Retry old PUT       -> content A
```

The request at T3 is identical to T1 but arrives **after another change**, and can **overwrite** B. HTTP idempotency of PUT **does not solve lost updates/concurrency**. You need **ETag/If-Match**, version numbers, preconditions, or application policies.

Similarly, DELETE being idempotent does not mean repeating DELETE will always return the same status. The first call might return `204`, and subsequent calls `404` or `410` depending on the API, even though the resource was deleted as intended. Do not assume that different HTTP status codes prove DELETE is non-idempotent.

### 2.3. POST Can Become Idempotent at the Business Layer

For:

```http
POST /v1/payouts?tenant=merchant-42
Idempotency-Key: operation-abc
```

The server **can publish a contract** stating that all attempts with the same Idempotency-Key and the same operation content within the same scope will create **at most one payout**. This is **idempotency of the API contract**; it does not make `POST` an idempotent method under general HTTP semantics.

**Merely attaching the `Idempotency-Key` header is not enough.** The server must actually store/enforce transaction state and define policies for duplicates, races, crash/recovery, and result retention periods.

## 3. Real-World Problem: Response Lost After Server Commit

Suppose a client creates a payout worth 120,000 VND:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as API Gateway
    participant A as HMAC Verifier
    participant D as Payment Service / DB
    C->>G: POST payout (HMAC-signed request)
    G->>A: Request arrives with exact signed bytes
    A->>A: Verify MAC, timestamp, nonce
    A->>D: Create payout
    D->>D: Commit transaction successfully
    D-->>A: Result payout-123, 201
    A--x C: Response lost due to timeout/network error
    Note over C: Client does not know server committed
```

When the client receives no response, **a timeout does not prove the request failed**. It might not have reached the server, might have been received but not yet processed, or might have created the transaction successfully and merely lost the response.

If the client resends a `POST` with a new nonce/HMAC and the server creates a new payout, the following can happen:

```text
Attempt #1: payout-123 -> debited 120,000 VND
Attempt #2: payout-124 -> debited 120,000 VND again
```

That is the risk of a **duplicate side effect**. To solve it, we need a **logical operation identifier** across attempts and a server-side mechanism to recognize **the same already-processed operation**.

### 3.1. What Does Idempotency-Key Represent?

`Idempotency-Key` is a client-generated token for **one logical business operation**.

Example:

```text
User clicks "Pay" once:
    operationId = K
    attempt 1 (network request) -> K
    attempt 2 (retry)           -> K
    attempt 3 (retry)           -> K

User makes another payment, even with the same amount:
    operationId = K2 (new, different from K)
```

The server uses K to recognize that these attempts belong to **the same operation**, and to distinguish a new operation K2 even when the payload is identical. Keys should have high entropy to reduce guessing/collisions; **do not use the key as a credential or proof of authorization**.

For example, generating 16 random bytes with `SecureRandom` and encoding them as unpadded Base64URL yields a **22-character** token, though real APIs may specify other formats (UUID, allowlisted strings, different lengths). Clients must follow the exact API contract.

### 3.2. Why Comparing Payloads Alone Is Insufficient

Two requests with the same payload `{"amount":120000}` can be:

- A retry of an earlier payment due to a lost response.
- Two **intentional** payment operations with the same recipient and amount.
- Two different users/clients validly creating payouts.

If a server simply "drops the second request whenever the payload matches," it will **wrongly reject valid operations**. Therefore, an **Idempotency-Key** is needed so the client declares the intent "this is the same logical operation," alongside a **request fingerprint** to verify that a key is not reused for a different operation.

## 4. Idempotency, Nonce, and HMAC Protect Different Things

This lesson belongs to **HMAC request authentication**, so the three mechanisms must be placed in their proper layers:

| Layer | Value/primitive | Question answered | What it does not solve |
| --- | --- | --- | --- |
| HMAC authentication | Shared secret + canonical request + MAC | Was the request signed with a registered credential, and were covered fields untampered? | Whether the client is authorized on the resource; whether the request was sent before. |
| Timestamp freshness | Signed epoch seconds | Is the request fresh enough relative to the server clock? | Whether the request was already used within the window. |
| **Nonce replay protection** | Fresh nonce **per signed attempt**, atomic claim | Is the same signed attempt being replayed? | Whether two attempts **with different nonces** belong to the same business operation. |
| **Business idempotency** | **Stable Idempotency-Key** + fingerprint + stored outcome | Do the attempts belong to the same logical operation, and would side effects be duplicated? | Whether the signature/secret is valid; whether the principal is authorized. |
| Authorization | Principal/tenant/action/resource | Does the authenticated credential have permission to execute/read the result? | Does not by itself prevent replay or business duplication. |

### 4.1. Mistake: Using a Nonce as the Idempotency-Key

An HMAC nonce is designed to be **fresh for every attempt**, so:

```text
Attempt 1: nonce = N1
Attempt 2: nonce = N2    (proper retry)
```

If the server treats the nonce as the idempotency key, attempt 2 looks like a **new operation**, potentially causing a double payout. Conversely, if the client tries to **keep the old nonce** to represent the same operation, the replay store will block the already-claimed request, and the old HMAC/timestamp may also expire.

Correct design:

```text
logical operation id = K   (stable across retries)

attempt1 = { K, T1, N1, HMAC1 }
attempt2 = { K, T2, N2, HMAC2 }

nonceStore:
  N1 claimed only once
  N2 claimed only once

idempotencyStore:
  K -> same fingerprint F -> same operation/result
```

The timestamp can **have the same integer second value** if two attempts occur within the same second; the nonce must still be fresh. The HMAC must be **recomputed** over the actual timestamp and nonce of the new attempt.

### 4.2. Why Must Idempotency-Key Be Signed?

If the business handler uses `Idempotency-Key` but that field **is not in the canonical request** and is not protected across the trust boundary, a party can alter or strip the key while **the MAC over the other fields still matches**. Consequence: the server could create a second operation or mistakenly retrieve the state of another operation.

Therefore, in this lesson's HMAC contract:

- Method, raw target, headers affecting semantics, body hash, timestamp, and nonce are all signed.
- **`Idempotency-Key` is also signed**, because it affects whether the server decides to execute the operation.
- The server derives the authenticated principal from the registry, rather than trusting `X-Client-Id` or `X-Tenant` merely because they were sent as text.
- The backend must use **the exact verified effective request**; do not sign tenant A while processing tenant B after a gateway rewrite.

**A valid MAC does not by itself prove that an Idempotency-Key has never been used.** That is the job of the idempotency registry.

### 4.3. Idempotency Differs from "Exactly Once"

At least three scopes must be distinguished:

1. **At-most-once acceptance** of a nonce: a signed attempt is claimed at most once within a consistency domain and replay horizon.
2. **At-most-once business effect** for an operation key: the system strives to ensure funds are not debited twice across attempts of the same operation.
3. **Exactly-once end-to-end**: a broader claim requiring coordination across client, network, multiple services, datastores, and side effects; it cannot be achieved from a single key/value cache alone.

A request might have its nonce recorded, and then the process crashes **before** creating the payout: the old request is rejected, and the operation is incomplete. This shows that "nonce claimed exactly once" **does not mean the business operation occurred once**. The system needs fresh retries, status lookup, or reconciliation to recover.

## 5. Designing Idempotency-Key and Identification Scope

### 5.1. Generate the Key Once per Logical Operation

One way to generate a token in Java 17:

```java
import java.security.SecureRandom;
import java.util.Base64;

SecureRandom rng = new SecureRandom();
byte[] bytes = new byte[16];
rng.nextBytes(bytes);

String idempotencyKey = Base64.getUrlEncoder()
        .withoutPadding().encodeToString(bytes);
// Keep "idempotencyKey" for all retries of the SAME logical operation.
```

Do not generate a new key on every attempt. Do not use millisecond timestamps as keys if there is a risk of collision across concurrent requests, restarts, or instances. A 128-bit CSPRNG token is a practical approach; exact entropy and format depend on the threat model and API contract.

**The key is not a secret:** another party seeing the key must not thereby gain permission to read results or access a tenant. The server still checks HMAC, principal, and authorization on every attempt.

### 5.2. Scope the Key by Principal, Audience, and Business Context

One option:

```text
storeKey = (audience, authenticatedPrincipalId, idempotencyKey)
```

You can add a namespace by **operation type** if the contract specifies keys are unique per operation type; otherwise, reusing a key across routes must be detected and return a conflict. Separating by path/method without a fingerprint check can accidentally allow one key to represent multiple independent side effects.

Do not scope solely by an unauthenticated raw `X-Client-Id`, and do not scope per `keyId` if **key rotation** stays within the same principal: the same operation using the old key and the new key must be recognized as the same operation.

For example, a system with audience `payments-api-prod` and client `payout-worker-prod`:

```text
(payments-api-prod, payout-worker-prod, K) -> payout operation P
(payments-api-prod, another-client, K)    -> different namespace
```

These are **illustrative** labels: use consistent audiences across all real components. If a key is used across multiple tenants of one client, the fingerprint must bind **tenant/resource/action** to prevent cross-tenant leakage or reuse of results.

### 5.3. What Is a Fingerprint?

A *request fingerprint* is a highly stable representation of the **invariant business content** across attempts. For example:

```text
operationInput = [
  version            = "payout-operation-v1",
  audience           = "payments-api-prod",
  authenticatedClientId,
  method             = "POST",
  rawTarget          = "/v1/payouts?tenant=merchant-42",
  contentType        = "application/json",
  bodySha256         = SHA256(exactBodyBytes)
]

fingerprint = SHA256(UTF8(canonicalStableOperationInput))
```

For the same logical operation, these values remain stable. **Do not include nonce, timestamp, signature, or key ID** in the fingerprint: they change on new signed attempts or during key rotation. If there are headers or options affecting **business semantics**—such as currency, settlement mode, beneficiary ID, preconditions, or API version—they must also be included in the fingerprint or strictly bound via body/target/version.

A SHA-256 hash only keeps the fingerprint compact and easy to compare; **it has no secret key and does not replace HMAC**, nor does it automatically guarantee atomic side effects.

### 5.4. When the Same Key Is Sent with Different Content

| Idempotency-Key | Fingerprint | Expected behavior |
| --- | --- | --- |
| New `K1` | `F1` | Register the operation and begin processing. |
| Second `K1` | `F1` | Return the status/result of the **same operation**; do not create another. |
| Third `K1` | `F2` | **Conflict**, e.g. `409`; do not execute as a new operation. |
| New `K2` | `F1` | **Different operation** per client intent; may create a new side effect if authorized. |

Do not automatically treat every identical payload as a duplicate. Do not silently adjust the fingerprint to "match" an existing key. If the client changes the amount while retrying with the old key, the server must reject per contract; changing the amount requires a **new operation** or a dedicated update endpoint.

## 6. Idempotency Registry: State and Results Must Be Stored Consistently

An Idempotency-Key is meaningful only when the **server** implements an **operation-tracking store** that is sufficiently durable and consistent. The mechanism typically stores:

```text
IdempotencyRecord {
    storeKey          = (audience, authenticatedPrincipal, idempotencyKey)
    fingerprint       = hash(stable business request fields)
    status            = IN_PROGRESS | COMPLETED | FAILED_FINAL | RECOVERING
    businessOperation = payout-123 or order-456
    resultStatus      = finalized HTTP status per contract
    resultBody        = representation of allowed stored result
    createdAt
    updatedAt
    expiresAt
}
```

A sample flow:

```mermaid
stateDiagram-v2
    [*] --> NEW: Key absent
    NEW --> IN_PROGRESS: Atomic reserve key + fingerprint
    IN_PROGRESS --> COMPLETED: Business commit + save result
    IN_PROGRESS --> FAILED_FINAL: Terminal business error per contract
    IN_PROGRESS --> RECOVERING: Crash/timeout with unknown commit
    RECOVERING --> COMPLETED: Reconcile finds commit succeeded
    RECOVERING --> IN_PROGRESS: Continue under safe transaction
    COMPLETED --> COMPLETED: Retry same key and fingerprint: stored outcome
    FAILED_FINAL --> FAILED_FINAL: Return finalized error per contract
```

**Important:** This is an **illustrative** state machine. APIs may choose different error handling, states, TTLs, and responses; there must be a clear contract with the client.

### 6.1. Four Cases the Server Must Handle

For the same authenticated principal and Idempotency-Key:

1. **No record yet:** verify the fingerprint and permissions, then **atomically reserve the key** before any side effect is triggered.
2. **Record `COMPLETED`, same fingerprint:** return the finalized result (possibly the prior status/body), **do not commit a second time**.
3. **Record `IN_PROGRESS`, same fingerprint:** do not run a parallel operation; return `202 Accepted`, `409 Conflict` with an "in progress" code, a `Retry-After` hint, or a polling endpoint depending on the contract.
4. **Record exists, different fingerprint:** return an **idempotency conflict** error, typically `409 Conflict`, without executing the replacement request.

Additionally, **`FAILED_FINAL`** and **`RECOVERING`** require dedicated policies. A `400` error due to an invalid business payload may be treated as a terminal result and stored per contract; a `503` due to temporary datastore unavailability generally should not be locked in by default as a permanent business failure. There is no single universal error-caching rule for all services.

### 6.2. Do Not Use Separate `GET` Then `INSERT`

A common anti-pattern:

```text
if (idempotencyCache.get(K) == null) {
    createPayout();               # Can create a transaction
    idempotencyCache.put(K, result);
}
```

When two requests arrive concurrently:

```text
Node A: GET K -> missing
Node B: GET K -> missing
Node A: INSERT payout-123
Node B: INSERT payout-124
Node A: PUT K -> payout-123
Node B: PUT K -> payout-124

=> Two payouts were created; the cache only remembers one result.
```

You must use an **atomic reservation/unique constraint** mechanism or a transaction with sufficiently strong guarantees. Using `synchronized` in Java locks threads only within **a single JVM**, not across multiple pods/nodes. Redis atomic `SET NX` can help claim a key on a primary, but **does not automatically make** the payment side effect, stored result, and Redis update a single cross-system transaction.

### 6.3. Database Transaction Model

An **illustrative schema**, not standalone production-ready SQL:

```sql
CREATE TABLE idempotent_operation (
    audience       VARCHAR(80)  NOT NULL,
    principal_id   VARCHAR(128) NOT NULL,
    operation_key  VARCHAR(128) NOT NULL,
    fingerprint    CHAR(64)     NOT NULL,
    status         VARCHAR(24)  NOT NULL,
    result_ref     VARCHAR(128),
    created_at     TIMESTAMP WITH TIME ZONE NOT NULL,
    expires_at     TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (audience, principal_id, operation_key)
);

-- Within a transaction with clear isolation/locking and unique key:
INSERT INTO idempotent_operation
    (audience, principal_id, operation_key,
     fingerprint, status, created_at, expires_at)
VALUES
    (:audience, :principal, :key,
     :fingerprint, 'IN_PROGRESS', :now, :expiresAt)
ON CONFLICT DO NOTHING;
```

**Do not interpret `ON CONFLICT DO NOTHING` as meaning the operation completed.** It only determines whether the reservation won. If the record already exists, the server must read the fingerprint/status **under the same isolation policy**, and then decide between conflict, in-progress, or returning the stored outcome.

For payments/orders in the **same database**, design the transaction to link the **business effect** with the **idempotency record or a unique business operation ID**. If the payout executes on a third-party system, a local transaction cannot automatically span the external transfer; you need a **transactional outbox, idempotent downstream APIs, a state machine, and reconciliation**.

### 6.4. Crash After Commit but Before Saving the Result

```text
T1: API creates payout and external system has committed.
T2: API crashes before updating idempotency record = COMPLETED.
T3: Client retries with the same K.
```

If the server sees `IN_PROGRESS` and "deletes the key to start over," it can create a second payout. There must be a **business operation reference** and a **reconciliation** mechanism with the committed payout state. When uncertain, it is safer to return `IN_PROGRESS`/`RECOVERING` per contract rather than creating a new effect without proof.

A good design practice is using an independent business operation ID with a **unique constraint**, linked to the Idempotency-Key; on retry, the system checks that operation before issuing a new side-effect command.

### 6.5. Idempotency-Key TTL Differs from Nonce TTL

Suppose the HMAC freshness window is `P=300s`, `F=60s`, and the nonce TTL is, for example, **370 seconds**. The period during which a client needs to retry or reconcile a business operation **can be much longer**: minutes, hours, or days depending on the API.

```text
Nonce TTL:       covers the time during which a signed attempt could still be replayed.
Idempotency TTL: covers the time during which attempts for an operation may arrive
                 + business/audit/retention obligations per contract.
```

Do not use the short nonce TTL as the default idempotency TTL. After an idempotency record expires, the same key may be treated as a **new operation** if the contract allows. The API must **publish its retention/horizon** so clients do not assume keys remain safe indefinitely.

For payment data and irreversible effects, in addition to the idempotency cache, there should be a **business transaction reference/unique constraint** with a lifecycle matching business requirements; expiring the cache must not make old payments "disappear."

### 6.6. Consistency Scope and Multi-Region

If `Region A` and `Region B` both receive a request with key K while using **two independent idempotency stores**, both can create a new operation. Do not solve this with "each region uses a fast cache," weak sticky routing, or eventual replication without explicit conflict resolution.

Depending on requirements, you can use **a single authority** per storeKey, a database with unique constraints and strong consistency, a quorum/linearizable service, or a downstream ledger guaranteeing idempotency by business transaction ID. During partitions/failovers, consider **failing closed / `IN_PROGRESS`** instead of letting two regions commit independently.

Redis `SET NX` is atomic on a single primary, but **asynchronous replication and failover** can lose acknowledged records; if the business requires strong at-most-once across failovers, choose a suitable datastore and architecture. Do not claim "exactly once" merely because a single `SET NX` returns OK.

## 7. HMAC and Idempotency-Key Contract for the Sample API

To be self-contained, this lesson defines a learning protocol versioned **`idempotency-v1`**. This is **not** a default standard applicable to every HMAC API. Client and server must implement **the exact same contract**.

Illustrative request:

```http
POST /v1/payouts?tenant=merchant-42 HTTP/1.1
Host: payments.example.test
Content-Type: application/json
X-Client-Id: payout-worker-prod
X-Key-Id: key-2026-11
Idempotency-Key: <22-character-operation-token>
X-Timestamp: <unix-epoch-seconds>
X-Nonce: <22-character-fresh-nonce>
X-Content-SHA256: <sha256-body-base64url>
X-Signature: <hmac-sha256-base64url>

{"amount":120000,"currency":"VND"}
```

Strings in `<...>` are placeholders. Do not send the **shared secret** in headers. The endpoint is a `POST` with a business side effect, but the example API adds a per-operation **idempotency contract**.

### 7.1. The 12-Line Canonical Request

```text
HMAC-SHA256
idempotency-v1
payments-api-prod
payout-worker-prod
key-2026-11
POST
/v1/payouts?tenant=merchant-42
application/json
<body-sha256-base64url>
<idempotency-key-22-chars>
<timestamp-epoch-seconds>
<nonce-22-chars>
```

| Line | Field | Rule |
| --- | --- | --- |
| 1 | `HMAC-SHA256` | Algorithm label; Java uses `HmacSHA256`. |
| 2 | `idempotency-v1` | Locks the version and canonical contract. |
| 3 | `payments-api-prod` | Trusted audience, verified against the registry. |
| 4 | Client ID | `X-Client-Id`, part of credential lookup and signed. |
| 5 | Key ID | `X-Key-Id`, signed and used to look up the right secret. |
| 6 | Method `POST` | Binds the operation and prevents method substitution. |
| 7 | Raw target | Exact `/v1/payouts?tenant=[A-Za-z0-9_-]{1,64}`. |
| 8 | `application/json` | Signed Content-Type, only one valid value. |
| 9 | Body hash | Unpadded Base64URL of SHA-256 over **exact body bytes**. |
| **10** | **Idempotency-Key** | **Stable across retries of the same logical operation**. |
| 11 | Timestamp | Epoch seconds, taken when signing the attempt. |
| 12 | Nonce | 16 CSPRNG bytes, fresh on **every signed attempt**. |

The text lines are joined by **a single LF (`\n`)**, with no trailing LF. Use **UTF-8** for the canonical string and **SHA-256 over the exact received body bytes**; do not parse JSON and re-serialize it before hashing. There is no special JSON canonicalization in the sample contract.

### 7.2. Formatting and Verification Rules

1. Only `POST /v1/payouts?tenant={id}`; tenant ID uses an ASCII allowlist, rejecting duplicate/unknown/encoded delimiter queries, route rewrites, or method overrides outside the contract.
2. Only `Content-Type: application/json`; Content-Encoding must be absent or `identity`. Critical headers must have **exactly one value** and no CR/LF.
3. Client/key ID: `[A-Za-z0-9_-]{1,64}`. The server looks up the secret by `(clientId, keyId)` in the credential registry, verifying `payments-api-prod`, algorithm/contract, and `ACTIVE/RETIRING/REVOKED` state.
4. Idempotency-Key and nonce: **16 random bytes**, unpadded Base64URL **22 characters**, strict-decoded and re-encoded to reject noncanonical representations.
5. Timestamp: canonical decimal Unix epoch seconds, checked by the server against its clock within the freshness window, e.g., `past=300s` and `future=60s`.
6. Body hash: SHA-256 of the exact body bytes, output as **43-character** Base64URL. If `X-Content-SHA256` is present, the server **recomputes** the digest and compares it against the received value.
7. Signature: raw **32-byte** HMAC-SHA256, unpadded Base64URL **43 characters**. The server strict-decodes it and compares MAC bytes with `MessageDigest.isEqual`.
8. **Nonce claim** occurs after HMAC validation, via a shared store with atomic put-if-absent; TTL covers `P+F+margin` (e.g., **370s**).
9. **Authorization** is based on the authenticated principal and actual tenant/action/resource; never use Idempotency-Key as access control.
10. **Idempotency** is based on storeKey and the stable fingerprint; the server does not execute a double payout when an attempt's nonce, timestamp, or key ID changes.

Both `Idempotency-Key` and nonce are signed, **but they have different lifetimes**. Never let the client send a canonical string instead of the actual request; the verifier must construct the canonical string from method, raw URI, headers, and body at the trust boundary.

### 7.3. Fingerprint Under Version `payout-operation-v1`

This example chooses:

```text
stableOperationText = join(LF, [
  "payout-operation-v1",
  "payments-api-prod",
  authenticatedPrincipal,
  "POST",
  "/v1/payouts?tenant=merchant-42",
  "application/json",
  Base64URL_NoPadding(SHA256(exactBodyBytes))
])

fingerprint = Base64URL_NoPadding(SHA256(UTF8(stableOperationText)))
```

Across all valid retries, **Idempotency-Key and fingerprint remain stable**, whereas `timestamp, nonce, signature` change. If key rotation changes `keyId` while the principal and operation stay the same, the fingerprint does not change.

In a real system, the fingerprint must include **every component permitted to affect the side effect**: schema version, route identity, tenant, currency, beneficiary, processing headers/flags, overwrite conditions, etc. Otherwise, two **semantically different** requests could share a fingerprint and be mistaken for one operation.

### 7.4. Example of a Retry with a Fresh Signature

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant V as HMAC Verifier
    participant N as Shared Nonce Store
    participant I as Idempotency Store
    participant D as Business DB
    C->>V: POST signed attempt 1: K, T1, N1, MAC1
    V->>V: Verify body hash, MAC, and timestamp
    V->>N: Claim N1 (atomic)
    N-->>V: CLAIMED
    V->>I: Reserve K + fingerprint F
    I-->>V: New operation
    V->>D: Commit payout
    D-->>I: COMPLETE + stored result
    V--x C: Response lost
    Note over C: Cannot conclude payout was not created
    C->>C: Backoff, keep K/body/URI, create T2/N2/MAC2
    C->>V: POST signed attempt 2: K, T2, N2, MAC2
    V->>V: Verify attempt 2
    V->>N: Claim N2 (atomic)
    N-->>V: CLAIMED
    V->>I: Lookup K + fingerprint F
    I-->>V: COMPLETED; stored result
    V-->>C: Return stored result; DO NOT create a second payout
```

Behavior table:

| Server observation | Decision |
| --- | --- |
| Signed request replayed **with the same nonce** | **REPLAYED** at the anti-replay layer. |
| Re-signed request with a **new nonce**, same K/F | Proceeds to the idempotency registry; returns **same result** if COMPLETED. |
| Re-signed request with new nonce, same K, changed amount | HMAC may still pass; **fingerprint mismatch → 409**. |
| Same amount/body, but **new K** | Treated as a different logical operation; may create a new payout if authorized. |
| Valid MAC, but unauthorized tenant | **403** at authorization; never use the idempotency cache to bypass permissions. |

### 7.5. Registering Idempotency-Key Is Not the Client's Job

The client **generates and retains** the key, while the **server** is responsible for atomically storing scope/key/fingerprint/result, recovering from crashes, and cleaning up data per contract. If the server does not implement deduplication, the presence of the header does not make requests idempotent. You cannot "guarantee at most one payout" from SDK retry logic alone.

## 8. Java 17: Retry HMAC While Creating Only One Payout

The following **`IdempotencyHmacDemo.java`** example uses only JDK 17+. It simulates **a signer/client and a server** with a pre-provisioned shared secret. The main goal is not to write an HTTP server, but to understand idempotency in an HMAC flow with timestamps and nonces.

The program will:

1. Generate a 32-byte secret, 16-byte nonce, and **one 16-byte Idempotency-Key** using `SecureRandom`.
2. Sign the first request with the chosen method/URI/body and Idempotency-Key.
3. Have the server verify HMAC, timestamp, claim the nonce, create a simulated payout, and store the result.
4. Have the client **drop the first response** on its side, then sign a **second attempt** with a new nonce and a timestamp from `Clock`, while **keeping the key and body unchanged**.
5. Have the server recognize the same operation key/fingerprint and **return the stored result**, keeping the payout counter at 1.
6. Replay the old attempt → rejected as **nonce replay**.
7. Sign a request with a different body while keeping the Idempotency-Key → **409 Conflict**.
8. Create a **new** Idempotency-Key for the same payload → a new logical operation, which can increment the counter.
9. Run two concurrent attempts carrying **the same operation key but different nonces** → two valid MACs, only **one business effect** created in the mock.
10. Test a validly signed client targeting an unauthorized tenant → rejected by **authorization**, no payout created.

**Note:** `MockServer` deliberately uses `ConcurrentHashMap.compute` and `AtomicInteger` to simulate a consistency domain within **a single JVM**. Do not infer that shared memory, a single map, or a Java counter solves double payments across multiple pods/regions, database crashes, or external payment providers.

### 8.1. Complete Java Program

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Base64;
import java.util.Objects;
import java.util.Set;
import java.util.Arrays;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class IdempotencyHmacDemo {
    private static final String VERSION = "hmac-idempotency-v1";
    private static final String AUDIENCE = "payments-api-prod";
    private static final String CLIENT_ID = "payout-worker-prod";
    private static final String KEY_ID = "key-2026-11";
    private static final long PAST_SECONDS = 300;
    private static final long FUTURE_SECONDS = 60;

    private static final Pattern TARGET = Pattern.compile(
            "/v1/payouts\\?tenant=[A-Za-z0-9_-]{1,64}");
    private static final Pattern ID = Pattern.compile(
            "[A-Za-z0-9_-]{1,64}");
    private static final Pattern TIME = Pattern.compile(
            "[1-9][0-9]{0,11}");
    private static final Base64.Encoder B64 =
            Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder DECODER =
            Base64.getUrlDecoder();

    private IdempotencyHmacDemo() {}

    record Operation(
            String clientId, String keyId, String method,
            String rawTarget, String contentType, byte[] body,
            String idempotencyKey) {
        Operation {
            body = Objects.requireNonNull(body, "body").clone();
        }
        @Override public byte[] body() {
            return body.clone(); // Prevent caller from mutating body after signing.
        }
    }

    record SignedAttempt(
            Operation operation, String timestamp, String nonce,
            String bodyHash, String signature) {}

    record Reply(int status, String result, boolean reused) {}
    record Stored(String fingerprint, String result, int status) {}

    static String newToken(SecureRandom random) {
        byte[] bytes = new byte[16];
        random.nextBytes(bytes);
        return B64.encodeToString(bytes);
    }

    static byte[] strictDecode(
            String encoded, int textLength, int rawLength) {
        if (encoded == null || encoded.length() != textLength
                || !encoded.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException("Bad Base64URL syntax");
        }
        byte[] raw = DECODER.decode(encoded);
        if (raw.length != rawLength
                || !B64.encodeToString(raw).equals(encoded)) {
            throw new IllegalArgumentException("Noncanonical Base64URL");
        }
        return raw;
    }

    static void validate(SignedAttempt request) {
        if (request == null || request.operation() == null) {
            throw new IllegalArgumentException("Missing request");
        }
        Operation op = request.operation();
        if (!"POST".equals(op.method())
                || !"application/json".equals(op.contentType())
                || op.rawTarget() == null
                || !TARGET.matcher(op.rawTarget()).matches()) {
            throw new IllegalArgumentException("Bad operation grammar");
        }
        if (op.clientId() == null
                || !ID.matcher(op.clientId()).matches()
                || op.keyId() == null
                || !ID.matcher(op.keyId()).matches()) {
            throw new IllegalArgumentException("Bad client/key ID");
        }
        if (op.body().length == 0 || op.body().length > 1_048_576) {
            throw new IllegalArgumentException("Invalid body size");
        }
        strictDecode(op.idempotencyKey(), 22, 16);
        if (request.timestamp() == null
                || !TIME.matcher(request.timestamp()).matches()) {
            throw new IllegalArgumentException("Bad timestamp syntax");
        }
        strictDecode(request.nonce(), 22, 16);
    }

    static byte[] sha256(byte[] bytes)
            throws GeneralSecurityException {
        return MessageDigest.getInstance("SHA-256").digest(bytes);
    }

    static String hashText(byte[] body)
            throws GeneralSecurityException {
        return B64.encodeToString(sha256(body));
    }

    static String canonical(SignedAttempt request, String bodyHash) {
        validate(request);
        Operation op = request.operation();
        return String.join("\n",
                "HMAC-SHA256", "idempotency-v1", AUDIENCE,
                op.clientId(), op.keyId(), op.method(),
                op.rawTarget(), op.contentType(), bodyHash,
                op.idempotencyKey(), request.timestamp(), request.nonce());
        // 12 lines UTF-8, LF, no trailing LF.
    }

    static byte[] mac(byte[] secret, String canonical)
            throws GeneralSecurityException {
        Mac engine = Mac.getInstance("HmacSHA256");
        engine.init(new SecretKeySpec(secret, "HmacSHA256"));
        return engine.doFinal(
                canonical.getBytes(StandardCharsets.UTF_8));
    }

    static SignedAttempt sign(
            Operation op, byte[] secret, Clock clock, SecureRandom rng)
            throws GeneralSecurityException {
        String time = Long.toString(
                Instant.now(clock).getEpochSecond());
        String nonce = newToken(rng); // NEW for every attempt.
        String bodyHash = hashText(op.body());
        SignedAttempt unsigned = new SignedAttempt(
                op, time, nonce, bodyHash, "");
        String signature = B64.encodeToString(
                mac(secret, canonical(unsigned, bodyHash)));
        return new SignedAttempt(op, time, nonce, bodyHash, signature);
    }

    static boolean checkMac(SignedAttempt request, byte[] secret)
            throws GeneralSecurityException {
        try {
            validate(request);
            byte[] declaredHash =
                    strictDecode(request.bodyHash(), 43, 32);
            byte[] actualHash = sha256(request.operation().body());
            if (!MessageDigest.isEqual(actualHash, declaredHash)) {
                return false;
            }
            byte[] receivedMac =
                    strictDecode(request.signature(), 43, 32);
            byte[] expected = mac(secret, canonical(
                    request, B64.encodeToString(actualHash)));
            return MessageDigest.isEqual(expected, receivedMac);
        } catch (IllegalArgumentException ex) {
            return false;
        }
    }

    static String fingerprint(Operation op, String actualBodyHash)
            throws GeneralSecurityException {
        // Fields STABLE across a logical operation.
        // No timestamp, nonce, MAC, or keyId.
        String stable = String.join("\n",
                "payout-operation-v1", AUDIENCE, op.clientId(),
                op.method(), op.rawTarget(), op.contentType(),
                actualBodyHash);
        return B64.encodeToString(sha256(
                stable.getBytes(StandardCharsets.UTF_8)));
    }

    static final class MockServer {
        private final byte[] activeSecret;
        private final Clock clock;

        // Shared only within 1 JVM. Not a distributed replay store.
        private final Set<String> usedNonces =
                ConcurrentHashMap.newKeySet();
        private final ConcurrentMap<String, Stored> completed =
                new ConcurrentHashMap<>();
        private final AtomicInteger payouts = new AtomicInteger();

        MockServer(byte[] key, Clock clock) {
            this.activeSecret = key.clone();
            this.clock = clock;
        }

        Reply receive(SignedAttempt attempt)
                throws GeneralSecurityException {
            try {
                validate(attempt);
            } catch (IllegalArgumentException ex) {
                return new Reply(400, "invalid-request", false);
            }
            Operation op = attempt.operation();

            // Demo registry: one ACTIVE client/key for fixed audience.
            if (!CLIENT_ID.equals(op.clientId())
                    || !KEY_ID.equals(op.keyId())
                    || !checkMac(attempt, activeSecret)) {
                return new Reply(401, "invalid-authentication", false);
            }

            long t;
            try {
                t = Long.parseLong(attempt.timestamp());
            } catch (NumberFormatException ex) {
                return new Reply(400, "invalid-timestamp", false);
            }
            long now = Instant.now(clock).getEpochSecond();
            if (t < Math.subtractExact(now, PAST_SECONDS)
                    || t > Math.addExact(now, FUTURE_SECONDS)) {
                return new Reply(401, "expired-request", false);
            }

            String replayKey = AUDIENCE + "|" + op.clientId()
                    + "|" + attempt.nonce();
            if (!usedNonces.add(replayKey)) {
                return new Reply(401, "replayed-nonce", false);
            }

            // Mock authorization: client is allowed on merchant-42.
            if (!"/v1/payouts?tenant=merchant-42".equals(op.rawTarget())) {
                return new Reply(403, "forbidden-tenant", false);
            }

            String key = AUDIENCE + "|" + op.clientId()
                    + "|" + op.idempotencyKey();
            String fp = fingerprint(op, hashText(op.body()));

            AtomicBoolean createdNow = new AtomicBoolean(false);
            Stored stored = completed.compute(key, (ignored, previous) -> {
                if (previous != null) {
                    return previous;  // Do not create a second payout.
                }
                createdNow.set(true);
                int sequence = payouts.incrementAndGet();
                return new Stored(fp, "payout-" + sequence, 201);
            });
            if (!stored.fingerprint().equals(fp)) {
                return new Reply(409, "idempotency-conflict", false);
            }
            return new Reply(
                    stored.status(), stored.result(), !createdNow.get());
        }

        int createdCount() {
            return payouts.get();
        }
    }

    public static void main(String[] args) throws Exception {
        long now = 1_700_000_000L; // Fixed test fixture.
        Clock clock = Clock.fixed(
                Instant.ofEpochSecond(now), ZoneOffset.UTC);
        SecureRandom random = new SecureRandom();
        byte[] secret = new byte[32];
        random.nextBytes(secret);

        byte[] originalBody = (
                "{\"amount\":120000,\"currency\":\"VND\"}")
                .getBytes(StandardCharsets.UTF_8);
        Operation op = new Operation(
                CLIENT_ID, KEY_ID, "POST",
                "/v1/payouts?tenant=merchant-42",
                "application/json", originalBody,
                newToken(random)); // Generated only once per operation.

        MockServer server = new MockServer(secret, clock);
        SignedAttempt first = sign(op, secret, clock, random);
        Reply lost = server.receive(first);
        // Intentionally DO NOT pass "lost" to client logic.
        System.out.println("First committed: " + (lost.status() == 201));

        SignedAttempt retry = sign(op, secret, clock, random);
        Reply recovered = server.receive(retry);
        System.out.println("Retry nonce changed: "
                + !first.nonce().equals(retry.nonce()));
        System.out.println("Same logical key: "
                + first.operation().idempotencyKey()
                  .equals(retry.operation().idempotencyKey()));
        System.out.println("Recovered stored result: "
                + recovered.reused());
        System.out.println("Payout count after retry: "
                + server.createdCount());

        Reply replay = server.receive(first);
        System.out.println("Old attempt replay blocked: "
                + (replay.status() == 401));

        Operation changed = new Operation(
                CLIENT_ID, KEY_ID, "POST", op.rawTarget(),
                op.contentType(),
                "{\"amount\":240000,\"currency\":\"VND\"}"
                    .getBytes(StandardCharsets.UTF_8),
                op.idempotencyKey()); // Wrong: same key, different payload!
        Reply conflict = server.receive(
                sign(changed, secret, clock, random));
        System.out.println("Changed payload conflict: "
                + (conflict.status() == 409));
        System.out.println("Payout count after conflict: "
                + server.createdCount());

        // Same body, but new operation ID -> new business operation.
        Operation secondPurchase = new Operation(
                CLIENT_ID, KEY_ID, op.method(), op.rawTarget(),
                op.contentType(), op.body(), newToken(random));
        Reply newPurchase = server.receive(
                sign(secondPurchase, secret, clock, random));
        System.out.println("New logical operation committed: "
                + (newPurchase.status() == 201
                   && !newPurchase.reused()));
        System.out.println("Payout count after new operation: "
                + server.createdCount());

        // Two signed attempts with fresh nonces, same business key.
        Operation concurrentOp = new Operation(
                CLIENT_ID, KEY_ID, op.method(), op.rawTarget(),
                op.contentType(), op.body(), newToken(random));
        SignedAttempt a = sign(concurrentOp, secret, clock, random);
        SignedAttempt b = sign(concurrentOp, secret, clock, random);
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch go = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);
        int before = server.createdCount();
        try {
            Future<Reply> f1 = pool.submit(() -> {
                ready.countDown();
                go.await();
                return server.receive(a);
            });
            Future<Reply> f2 = pool.submit(() -> {
                ready.countDown();
                go.await();
                return server.receive(b);
            });
            ready.await();
            go.countDown();
            Reply r1 = f1.get();
            Reply r2 = f2.get();
            System.out.println("Two attempts authenticated: "
                    + (r1.status() == 201 && r2.status() == 201));
            System.out.println("Concurrent created count: "
                    + (server.createdCount() - before));
        } finally {
            pool.shutdownNow();
        }

        Operation forbiddenOp = new Operation(
                CLIENT_ID, KEY_ID, "POST",
                "/v1/payouts?tenant=merchant-99",
                "application/json", op.body(), newToken(random));
        Reply forbidden = server.receive(
                sign(forbiddenOp, secret, clock, random));
        System.out.println("Other tenant forbidden: "
                + (forbidden.status() == 403));

        Arrays.fill(secret, (byte) 0);
        Arrays.fill(originalBody, (byte) 0);
    }
}
```

Expected output (actual nonce values are random, assertions hold):

```text
First committed: true
Retry nonce changed: true
Same logical key: true
Recovered stored result: true
Payout count after retry: 1
Old attempt replay blocked: true
Changed payload conflict: true
Payout count after conflict: 1
New logical operation committed: true
Payout count after new operation: 2
Two attempts authenticated: true
Concurrent created count: 1
Other tenant forbidden: true
```

### 8.2. Key Points in the Code Explained

**`Operation` is a business snapshot:** the record holds the **unchanged** method, URI, body bytes, and Idempotency-Key. The constructor clones the byte array to reduce mutable-body bugs. In production, large files/streams need immutable snapshots or quota-bounded spooling; do not hash file A and send file B.

**`sign(...)` creates a new signed attempt:** the timestamp is taken from `Clock`, a fresh nonce is generated with `SecureRandom`, and the body hash and MAC are recomputed. The timestamp may fall in the same integer second on fast retries; a fresh nonce is mandatory. Never replay the same `X-Signature`/nonce to "make a retry succeed."

**`checkMac(...)` recomputes the body digest itself**, strict-decodes the Base64URL MAC into **32 bytes**, and compares with `MessageDigest.isEqual`. It does not accept a client-supplied canonical string. The server must also validate the actual HTTP request in a real adapter, rather than assuming all text fields in a Java record are safely parsed.

**`usedNonces` simulates local replay protection:** within a single JVM it rejects nonce reuse. However, it has no TTL, persistence, failover, or multi-node synchronization. Production requires an **atomic claim** in a shared store, a TTL covering the timestamp window, and failing closed when the store is unavailable.

**`completed.compute(...)` simulates atomic deduplication in one map:** the `payouts.incrementAndGet()` side effect is only a counter **in memory within the same JVM**. Do not put an external payment call inside the mapping function and assume an atomic database transaction; across multiple instances, crashes, or network partitions, this architecture **does not guarantee** an at-most-once business effect.

**`recovered.reused()` signals a cached result:** in a real system, in addition to checking the fingerprint, you must check current authorization before returning a stored result containing sensitive data. Stored data must be bound to the proper authenticated principal and audience.

**`Two attempts authenticated`** in the example is shorthand: the server returns `201` for both signed attempts with distinct nonces, but **one result is reused**. This differs from resending **the exact same signed attempt**, which returns `REPLAYED` once the nonce is claimed.

### 8.3. Explicit Limitations of the Demo

The example is not a full HTTP server and **does not** implement:

- HTTP framing and duplicate-header parsing; real Content-Encoding/URI rewrites.
- A credential registry supporting multiple keys and key rotation; a secret manager.
- Timestamp checks against a synchronized multi-node server clock; a nonce store with 370s TTL and distributed atomic claims.
- Durable/idempotent business transactions, in-progress states, crash recovery, outbox, or reconciliation.
- Rate limiting, deadlines, client retry/backoff, idempotency record expiry, audit logging, and privacy controls.
- Complex authorization by tenant, resource object, currency, payout recipient, and permissions changing over time.

These components must be built and tested before real deployment. The demo only illustrates the **meaning of idempotency** and the boundary between HMAC/nonce and business deduplication.

## 9. How to Retry an HTTP Request with HMAC and Idempotency-Key

### 9.1. Client-Side Operation Sequence

A controlled retry policy:

```text
logicalOperation = {
  idempotencyKey = K,  # Generated once
  method, uri, contentType, immutableBody
}

for each allowed attempt:
  if not firstAttempt:
     wait(backoff + jitter, subject to Retry-After/deadline)

  timestamp = clock.nowEpochSeconds()
  nonce = SecureRandom(16 bytes)       # Fresh on every attempt
  canonical = buildFromOperationAndAttempt(...)
  signature = HMAC(secretForActiveKey, canonical)

  response = sendFreshRequest(...)
  if terminal/success -> stop
  if retryable and budget remains -> try next attempt
  else -> stop or reconcile unknown outcome
```

**Sign after waiting:** if you sign before a 5-minute `Retry-After` wait and send afterward, the timestamp may already be outside the freshness window at retry time. HTTP clients/proxies must not automatically replay the raw signed request with an old nonce at a lower layer without the signer's knowledge.

### 9.2. When Is Retrying Allowed?

| Situation | Recommendation per contract |
| --- | --- |
| Timeout before the request leaves the client | May send a new signed attempt within policy limits. |
| Timeout/disconnect after the request was sent | **Unknown outcome**; retry POST only when idempotency/reconciliation guarantees apply. |
| `429 Too Many Requests` | Wait per `Retry-After` and apply rate limiting; re-sign after waiting. |
| `502/503/504` | May retry after backoff if the API supports idempotency. |
| `500` | Do not infer no side effect occurred; requires an explicit contract. |
| `400` due to payload/schema | Do not retry the exact same erroneous request. |
| `401` invalid credential/MAC | Do not retry indefinitely or try random keys; fix credential/clock via a trusted channel. |
| `403` unauthorized | Do not retry as a network error; a new MAC does not grant permission. |
| `409` fingerprint mismatch | **Do not retry** with the same key and altered body; handle the idempotency error. |
| Operation `IN_PROGRESS` | Wait per API policy, poll status, or honor `Retry-After`; do not create a new operation. |
| Redirect `307/308` | If the destination is permitted, re-sign the **actual target URI** and verify audience/credential; do not forward secrets to unknown hosts. |

There is no universal list of statuses **safe to auto-retry** for every API. POSTs that create money, transfer funds, or send notifications with side effects must have a **retry budget, deadline**, and a way to check operation status when the outcome is unknown.

### 9.3. Exponential Backoff, Jitter, and Retry Storms

An example configuration: at most **3 attempts** including the initial request, 200 ms base backoff, 2 s cap, **full jitter**. Before each retry:

```text
retryNumber = 1 or 2
maximumDelay = min(2000ms, 200ms * 2^(retryNumber - 1))
delay = random(0..maximumDelay)
wait(delay)
signNewAttemptWithCurrentTimestampAndFreshNonce()
```

A server's `Retry-After` (delta-seconds or HTTP-date) and the caller's deadline may require waiting longer or **stopping retries**. Jitter reduces the likelihood of many clients retrying in lockstep to cause a **retry storm**; it does not solve business idempotency.

### 9.4. Where Exactly Does Retry Differ from Replay?

```text
Replay:
  Same (method, URI, body, K, timestamp, nonce, signature)
  => nonce store rejects the already-used attempt.

Legitimate retry:
  Same (method, URI, body, K)
  New (timestamp/current time, nonce, signature)
  => HMAC + nonce can pass; idempotency store returns the same operation.

New business action:
  New K, may have the same body
  => Treated as a new operation if authorization/business policy permits.
```

The client must decide **when the user actually requested a new action**. If the UI sends two independent payment events with different Ks when the user only meant to pay once, the backend cannot guess that two Ks represent the same intent; controls are needed at the application/transaction layer.

## 10. Idempotency Across Gateways, Key Rotation, and Authorization

### 10.1. Gateways Must Preserve Operation-Identifying Components

Suppose the client signs:

```text
POST /public/v1/payouts?tenant=merchant-42
Idempotency-Key: K
Body SHA-256: Fbody
```

The gateway forwards to the backend:

```text
POST /internal/v1/payouts?tenant=merchant-42
Idempotency-Key: K
Body SHA-256: Fbody
```

If HMAC is recomputed at the backend **after a path rewrite** while the client signed the raw URI **before rewrite**, the signature will fail. If server idempotency uses the **internal URI** while the gateway/verifier uses the **external URI**, the fingerprint also risks diverging or becoming ambiguous across services.

How to handle this:

- **Verify at the gateway before rewriting** and pass the authenticated principal, effective operation, and verified signed input over a protected internal channel; the backend must be designed to trust only gateway-established metadata.
- Or **verify at the backend using the trusted original raw target** preserved/encapsulated via a tamper-proof mechanism; do not trust an internet-supplied `X-Original-URI`.
- Standardize operation identity in the fingerprint **per a unified contract**, without arbitrarily switching between raw/external/internal paths across versions.
- Use a single **validated representation** across layers or verify with tests that parsers and route transformations are compatible.
- If the gateway adds/removes `Idempotency-Key`, modifies body bytes, or alters Content-Type **after signing**, the MAC must fail or such changes must be forbidden by the trust-boundary contract.

Do not "fix" canonical mismatches by removing Idempotency-Key, URI, or body hash from the signature. That could leave data affecting side effects **unprotected by HMAC**.

### 10.2. Two Approaches to HMAC Verification

```mermaid
flowchart TD
    A["HTTP client sends signed request K/T1/N1"] --> G["Gateway"]
    G --> V{"Where is HMAC verifier?"}
    V -->|Gateway| E["Verify signed bytes at edge"]
    E --> P["Trusted principal + validated operation"]
    P --> B["Backend + idempotency store"]
    V -->|Backend| O["Preserve signed raw URI/header/body through gateway"]
    O --> S["Backend verifies HMAC/nonce"]
    S --> B
    B --> I{"StoreKey K + fingerprint"}
    I -->|New| C["Atomic reserve + execute"]
    I -->|Completed| R["Authorize and return stored result"]
    I -->|Conflict| X["409, do not execute"]
```

Specifically, if a request is verified at the gateway, the backend **must not** accept an `X-Authenticated-Client` header sent directly by an internet client. The edge must strip untrusted internal headers before setting authenticated principal information, and the two tiers must communicate over an authenticated, integrity-protected channel.

### 10.3. Key Rotation Must Not Turn a Retry into a New Operation

Suppose a logical operation K is signed with the old key on the first attempt and the new key on a retry:

```text
Attempt 1:
  clientId=C, keyId=key-old, nonce=N1
  idempotencyKey=K

Attempt 2:
  clientId=C, keyId=key-new, nonce=N2
  idempotencyKey=K
```

Each attempt must be verified using the **exact secret** for `(clientId, keyId)`, with an appropriate key state. However, the idempotency store should be scoped by **authenticated principal/audience/stable operation key**, not solely by key ID, because key rotation would otherwise make the operation look new and risk repeating side effects.

- `ACTIVE` or `RETIRING` keys within a bounded overlap may be valid per policy.
- `REVOKED` keys must be rejected even if the MAC mathematically matches the old secret.
- A new key must have an **independent secret**, not just a renamed key ID.
- If the new key actually belongs to a **different principal** or its scope changed, permissions must be re-evaluated; do not "borrow" an Idempotency-Key to transfer results across different identities.

### 10.4. Do Not Use Stored Results to Bypass Authorization

A severe flaw:

```text
if (idempotencyRecordExists(K)) {
    return storedSensitiveResult; // Wrong: caller not authenticated/authorized.
}
```

Instead, **every attempt** must pass credential/HMAC authentication and replay policy per contract. When record K exists, the backend must:

1. Ensure the caller has the **same principal/audience** or sufficient permissions under the API scope.
2. Verify that the fingerprint of the **actual received operation** matches the stored record.
3. Check **current authorization** before returning sensitive results or continuing processing.
4. Prevent another client from accessing a payout merely by guessing/harvesting an Idempotency-Key.
5. Never treat a valid MAC for `merchant-99` as implying the client has permissions on that tenant.

HMAC is **authentication**; Idempotency-Key represents **operation identity**; authorization decides whether the **principal is permitted to perform the operation or read the result**. These are three independent concepts.

### 10.5. Multi-Region Systems and Downstream Side Effects

A payment system might look like:

```text
HTTP API -> Idempotency Registry -> Orders DB
                                -> Payment Provider
                                -> Event Bus
                                -> Email Sender
```

Even if only one order row is created, the system can still:

- Call the payment provider twice if the external request lacks an idempotency key.
- Publish an event twice if there is no transactional outbox or event-level deduplication.
- Send two emails if the consumer reprocesses an event without being idempotent.
- Create a double charge on retry after a provider timeout even though the local DB recorded one order.

Therefore, idempotency must be evaluated **for every effect that must not repeat**, from ingress to downstream. For a payment provider, follow the **provider's own idempotency contract**, typically using a stable downstream operation key and reconciliation. For event-driven architectures, use **outbox/inbox, unique event IDs, and idempotent consumers** to handle duplicate delivery.

Do not assume "message broker exactly-once" automatically covers an external API call, another database, or a sent email; delivery semantics usually have specific scopes.

## 11. Common Mistakes and How to Prevent Them

| Mistake | Risk | Remedy |
| --- | --- | --- |
| Relying solely on `POST` with HMAC | Every new POST with a new nonce can still create a new charge. | Idempotency-Key + durable business deduplication. |
| Using the nonce as the operation ID | Valid retries have a different nonce, losing the operation link. | Stable key across retries, fresh nonce per attempt. |
| Replaying the old signed request | Nonce is rejected or outside the time window. | Generate fresh timestamp/nonce/MAC close to send time. |
| Generating a new Idempotency-Key on each retry | Server treats each as a distinct operation. | Generate key once per logical operation. |
| Deduplicating by raw payload alone | Two intentional transactions with identical payloads are wrongly merged. | Key expressing client intent + fingerprint. |
| Executing the same key with a different amount | New transaction may overwrite or proceed with wrong result. | Fingerprint mismatch → conflict. |
| Storing keys in per-pod JVM cache | Multiple nodes do not see each other's records. | Shared authoritative idempotency registry. |
| Non-atomic `GET` then `INSERT` | Two concurrent requests both see missing. | Unique constraint / atomic reservation. |
| Caching key after external payout commits | Crash leaves a window causing double payout. | Transactional state machine, stable business ref, and reconciliation. |
| Setting idempotency TTL equal to nonce TTL | Key expires too early; late retries create new transactions. | Retention matching retry horizon and business obligations. |
| Scoping key by `keyId` | Rotation can execute the operation a second time. | Scope by authenticated principal and audience. |
| Not signing `Idempotency-Key` | Header affecting business behavior can be altered outside the MAC. | Bind the key into the canonical request. |
| Fingerprint omitting tenant/beneficiary/flags | Two semantically different operations are treated as one. | Versioned fingerprint covering all business factors. |
| Returning cached result before authenticate/authorize | Data leakage across principals/tenants. | Authenticate every attempt and verify current permissions. |
| Proxy rewrites path/body before verifier | MAC/fingerprint no longer reflect the same operation. | Choose trust boundary, align canonical/operation identity. |
| Infinite retries on `429/503` | Causes retry storms and overloads failing services. | Backoff, jitter, Retry-After, max attempts, and deadlines. |
| Treating Redis primary ACK as strong across failovers | Records may be lost during async replication. | Pick consistency/durability matching the threat model. |
| Assuming "exactly once" in one component suffices | Downstream side effects can still be sent twice. | End-to-end idempotency per system and scope. |

### 11.1. Do Not Overuse "Return Cached Response"

A cached response uncoupled from transactions can return stale or wrong results. For a `COMPLETED` operation, the API must publish whether it returns the **exact original status/body**, the latest representation, or an operation reference to poll. For sensitive data, replaying stored results must also obey **authorization and data retention policies**.

For an `IN_PROGRESS` operation, do not return a `201` "success" before a definite commit. If the outcome is unknown, represent the unknown state honestly and preserve the ability to reconcile.

### 11.2. Responsibilities of the API Provider and Client SDK

The **API provider** must implement uniqueness/fingerprint/result storage, atomicity, and the error contract. The **client SDK** is responsible for generating the key for the operation, keeping it unchanged across retries, creating fresh signed attempts, respecting backoff, and never reusing keys across audiences.

If only the client sends an Idempotency-Key while the server ignores it, **there is no protection against double side effects**. If only the server enforces an idempotency policy while the SDK generates a new key on every retry, the goal is likewise defeated.

## 12. Idempotency + HMAC Testing Matrix

The test suite should observe **the HTTP request, authentication result, nonce claim, operation key/fingerprint, business commit state, and response**—not just `2xx` status codes.

| Case | Input/condition | Expected result |
| --- | --- | --- |
| First POST | New K, new F, valid MAC/nonce | Creates the operation once, stores outcome. |
| Response lost after commit | Retry old K/F, new timestamp/nonce/MAC | Returns stored result, **does not re-commit**. |
| Exact request replay | Unchanged timestamp/nonce/MAC, already claimed | Replay blocked at the nonce store. |
| Retry within the same second | Same timestamp, new nonce | New HMAC attempt, can be valid; K/F unchanged. |
| Same K, different payload | Different amount, valid new HMAC | **Fingerprint conflict**, typically `409`. |
| Same payload, new K | Client intentionally creates a new operation | May create a new side effect if policy/authorization permits. |
| Missing Idempotency-Key | POST endpoint requiring key | Rejected per contract; never silently executed unprotected. |
| Malformed key token | Header too long/too short/noncanonical | Rejected by schema before business execution. |
| Duplicate Idempotency-Key header | Two values, one possibly signed | Rejected; never pick first/last. |
| Key header altered after signing | K changed, old MAC kept | HMAC fails, operation not executed. |
| URI altered after signing | Different tenant, path, or query | HMAC fails or grammar rejects. |
| Client signs different body than sent | SHA-256 mismatch | Authentication fails. |
| Same K/F currently `IN_PROGRESS` | Two requests with different nonces arrive close together | Only one reservation/processing; other waits or gets in-progress. |
| Two nodes concurrently same K/F | Both HMAC/nonce valid | Single business commit within consistency domain. |
| Crash after business commit | Idempotency result not yet recorded | Recover/reconcile; no double payout. |
| Crash after reserve, before commit | Record stuck in `IN_PROGRESS` | Lease/recovery; do not blindly delete key and double-run. |
| Key rotation A → B | Same principal, K/F, fresh nonce/MAC | Does not create a new operation merely because key ID changed. |
| Key A is `REVOKED` | MAC mathematically matches secret A | Authentication rejected even if stored result exists. |
| Client loses permission after first attempt | Retry same K/F | Current authz governs reading results/actions. |
| Different client uses colliding K | Different principal with valid credential | Cannot read the prior client's cached result. |
| Different tenant same key | Same clientId, different tenant | Fingerprint mismatch or namespace policy rejects. |
| Gateway rewrites URI | Signed target differs from effective target | MAC fails or verified at proper trust boundary; no bypass. |
| Redis/DB timeout | Reservation outcome unknown | Fail closed or in-progress/recovery; do not arbitrarily start new operation. |
| Multi-region active-active | Same K arrives at two regions | No double commit via global authority/strong business uniqueness. |
| Nonce store unavailable | HMAC may be valid | Fail closed for authentication; no bypass. |
| Retry after Idempotency-Key expires | K expired per contract | Behavior must be documented; use business references to avoid unintended duplicates. |
| Outbox/consumer redelivery | One event delivered multiple times | Idempotent downstream effect, no duplicate charges/emails. |

### 12.1. Cross-Language Test Vectors

Alongside integration tests, publish fixed test vectors using **dummy secrets**:

- Client ID, key ID, audience, `idempotency-v1` contract, method, raw request-target, and Content-Type.
- Exact UTF-8 body bytes, raw hex/Base64URL body SHA-256.
- Same 16-byte Idempotency-Key K, **two timestamps and nonces** for attempts 1 and 2.
- **12-line UTF-8** canonical request, LF with no trailing LF; optionally canonical bytes in hex.
- Expected raw HMAC-SHA256 MAC bytes and Base64URL signature for **each attempt**.
- Stable fingerprint based on `payout-operation-v1`, proving F stays constant when timestamp/nonce/key ID change for the same principal/operation.
- Conflict test cases where body or tenant changes while K stays fixed; invalid formats, revoked keys, nonce replays, and authz denials.

Never put production secrets, PAN/card details, bank accounts, or sensitive payloads in documentation or test vectors.

## 13. Step-by-Step Lab Exercise

Build a mock API **`POST /v1/payouts?tenant={tenantId}`** with idempotency and HMAC-SHA256:

1. **Define the logical operation:** a single payout; specify what constitutes "the same operation" and which business fields must not change on retry.
2. **Provision credentials:** use `SecureRandom` to generate a 32-byte shared secret, register client ID/key ID and audience in a test registry; never send the secret over HTTP.
3. **Generate Idempotency-Key:** once as 16 CSPRNG bytes / Base64URL, retained across all retries of the same operation; generate a fresh nonce per attempt.
4. **Write the canonical signer:** 12-line `idempotency-v1` with algorithm/version/audience/client/key/method/raw URI/Content-Type/body hash/operation key/timestamp/nonce. Body SHA-256 and HMAC-SHA256 via JCA.
5. **Write the HTTP verifier:** reject duplicate headers/bad framing, verify credential/key status, timestamp window `P=300,F=60`, strict-decode signature, compare MAC using `MessageDigest.isEqual`.
6. **Add the nonce store:** atomic claim by audience/authenticated principal/nonce; TTL covering `P+F+margin` (e.g., 370s), failing closed if the claim cannot be confirmed.
7. **Add the idempotency registry:** unique `(audience, principal, K)`; versioned fingerprint covering tenant, method, raw URI, Content-Type, body digest, and other business fields.
8. **Implement `IN_PROGRESS`/`COMPLETED`/`RECOVERING` states:** same K/F never runs two operations; different F returns conflict. Design durable reservation/transactions and recovery.
9. **Simulate lost response:** server commits the payout, client drops the 201; re-sign with fresh nonce/MAC and same K; verify only one payout exists and the old result is returned.
10. **Test concurrency:** send two signed attempts with the same K/F and different nonces to two real server processes; verify one business commit when both contend.
11. **Test error cases:** alter amount, body hash, tenant, key ID, duplicate Idempotency-Key, old nonce, and revoked key; distinguish invalid HMAC, replay, fingerprint conflict, and authz denied.
12. **Key rotation and proxy:** rotate keys during retry while keeping principal/K; test gateway path/query/body rewrites to verify the contract/trust boundary.
13. **Downstream:** simulate provider timeout after commit and event redelivery; add business references/outbox/inbox and reconciliation to prevent repeated cross-service side effects.
14. **Measure and observe:** track idempotency hit/miss/conflict/in-progress, nonce claims, latency, races, stored-result retention, and recovery rate; do not log secrets.

**Self-assessment questions:**

- Why are `PUT` and `DELETE` considered idempotent by HTTP yet able to return different responses for two identical requests?
- Can a `POST` be made idempotent at the API layer even though POST itself is not guaranteed idempotent by the HTTP standard?
- Why does a timeout after sending a POST not prove that the server did not create the payout?
- Why can the same body with a new Idempotency-Key be treated as a **different** valid operation?
- Why must an HMAC retry generate a fresh nonce and signature while **keeping the Idempotency-Key**?
- Why must Idempotency-Key be protected by the MAC if the handler uses it to skip side effects?
- Should the fingerprint include timestamp, nonce, signature, or key ID? Why?
- How can two nodes both observe a missing key and both commit? How do unique constraints/transactions help?
- If the server crashes after committing a payout but before updating the idempotency record, why must you not delete the key and re-run?
- How can key rotation cause a double payout if the idempotency store is scoped by key ID?
- Does a valid MAC plus an existing cached result prove the current client is authorized to view the payout details?
- What else must be checked when a payment provider or event consumer might reprocess a request?

## 14. References

- **RFC 9110 — HTTP Semantics:** safe/idempotent methods, GET/PUT/DELETE/POST, conditional requests, status codes, and retries.
- **RFC 6585 — Additional HTTP Status Codes:** `429 Too Many Requests`.
- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication:** MAC using a shared secret.
- **RFC 4648 — The Base16, Base32, and Base64 Data Encodings:** unpadded Base64URL for nonce, Idempotency-Key, body digest, and signature.
- **Java SE API — `java.security.SecureRandom`, `java.security.MessageDigest`, `javax.crypto.Mac`, `javax.crypto.spec.SecretKeySpec`:** token generation, body SHA-256, and HMAC-SHA256.
- **Java SE API — `java.time.Clock`, `java.util.concurrent.ConcurrentHashMap`, `java.util.concurrent.atomic.AtomicInteger`:** simulating time, concurrency, and idempotency within a single JVM.
- **PostgreSQL documentation — Unique Constraints, Transaction Isolation, INSERT ON CONFLICT:** patterns for protecting duplicate operations via unique keys and transactions.
- **API documentation of the provider being integrated:** each system has its own Idempotency-Key format/retention, in-progress states, conflict rules, and stored-result rules. Do not impose this lesson's `idempotency-v1` as a mandatory standard for all APIs.

**Conclusion:** **Idempotency** is the ability to **repeat an operation without duplicating its intended effect**. For HTTP APIs with HMAC, timestamps and nonces prevent a **signed attempt** from being replayed, while an Idempotency-Key, fingerprint, and atomic result storage protect **the same logical business operation** across multiple signed attempts. Only when combined with byte-exact canonical requests, key rotation, proxy/gateway trust boundaries, authorization, transactions, and recovery does a system have the foundation to handle retries safely without duplicating transactions when responses are lost.
