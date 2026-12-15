# Idempotency Key

## 1. Why Can a Valid HMAC Request Still Create a Transaction Twice?

An HTTP request authentication system using **HMAC with a shared secret** can prove that the client properly signed the **canonical request** (HTTP method, URI, selected headers, body or body hash), while using a timestamp and nonce to block **replay**. However, it still has to solve another problem: the client does not know the business outcome after a network error.

Example:

```text
Client                 Gateway          Payment service           Database
  |                      |                     |                      |
  |---- POST /payouts -->|-------------------->|---- INSERT payout -->|
  |                      |                     |<----- COMMIT --------|
  |                      |<---- HTTP 201 -------|                      |
  |<-- network timeout --X                     |                      |
  |                                            |                      |
  |-- Retry same intent, fresh nonce, new HMAC->|                     |
  |                                            |                      |
```

The first request **already created the payout**, yet the client did not receive the response. To retry safely, the client **must not resend the exact same request with the old nonce** (because that is a replay). The client generates a new timestamp/nonce and re-signs a valid request. If the server checks only HMAC and nonce, **the new request** will be authenticated and can create a **second payout**.

An **idempotency key** is a stable identifier for the **same business intent** across attempts. The server records the processing outcome for this intent and does not execute the side effect a second time.

The **Idempotency key** lesson belongs to the *Idempotency* chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module scope covers HMAC over canonical HTTP requests, timestamp/nonce anti-replay, key rotation, proxy/gateway testing, and distinguishing authentication from authorization. This lesson explains how **idempotency coordinates with those layers without replacing them**.

After this lesson, you will be able to:

- Distinguish a **nonce** (single use of an authentication message) from an **idempotency key** (single execution of a business intent).
- Design where to generate, when to send, and how to scope idempotency keys, including **verified principal**, operation, and environment.
- Include `X-Idempotency-Key` in the **HMAC-protected canonical request**.
- Build an **operation fingerprint** that stays stable while timestamp, nonce, key ID, and signature change across retries.
- Handle same key + same payload, same key + different payload, two concurrent requests, `PENDING` results, and lost responses.
- Persist state/results using **atomic reservation and transactions**, with recovery workflows when calling external providers.
- Test Java 17, golden HMAC vectors, concurrency, gateways, key rotation, replay, and authorization.

**Practical definition:** idempotency does not mean "every HTTP POST automatically runs only once." It is a **server contract applied to a specific operation and key scope within a defined retention period**.

## 2. How Do Nonce, Idempotency Key, and Business ID Differ?

Suppose a client creates payout `po-701`; the initial request contains:

```http
POST /v1/payouts?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-42
X-Key-Id: key-2026-b
X-Timestamp: 1790000015
X-Nonce: EBESExQVFhcYGRobHB0eHw
X-Idempotency-Key: pay-2026-701
X-Signature: <43-char-HMAC-Base64url>

{"payoutId":"po-701","amount":175000,"destination":"acc-9"}
```

| Field | Requirement when retrying same intent | Role |
| --- | --- | --- |
| `X-Timestamp` | **Regenerate** per client clock | Limits stale requests |
| `X-Nonce` | **Regenerate** as unpredictable value | Protects authentication against replay |
| `X-Signature` | **Recompute** over new canonical request | HMAC binds timestamp/nonce/key and payload |
| `X-Key-Id` | Keep or switch to new key on rotation | Selects credential to verify |
| `X-Idempotency-Key` | **Keep unchanged** | Identifies the same business operation across attempts |
| `payoutId` in body | Usually kept unchanged for same intent | Business identifier; may have an additional unique constraint |
| Body/amount/destination | **Keep intent and fingerprint unchanged** | Must not reuse one key to change transaction content |

Comparison table:

| Mechanism | Risk prevented | Reused on retry? | Storage scope |
| --- | --- | --- | --- |
| **HMAC** | Forging or altering a signed request | Must **re-sign** when timestamp/nonce change | Credential + bytes |
| **Timestamp** | Requests too old or too far in the future | Usually changes | Server time window |
| **Nonce** | Replaying the exact same authentication value | **No**, old nonces are rejected | Verified principal + nonce |
| **Idempotency key** | Re-executing the same business intent | **Yes**, kept unchanged | Principal + operation + key |
| **Business unique ID** | Two business records with the same identifier | Domain-dependent | Database/business rules |
| **Authorization** | Authenticated caller acting beyond permissions | Checked on every request | Principal + action + resource |

**Do not conflate them:**

- A valid HMAC request **is not enough** to be processed: the key must still be valid, timestamp fresh, nonce unused, and permissions sufficient.
- A request with a valid idempotency key **does not imply authentication**. Any caller can invent a string that looks like an ID.
- A `409` response due to key reuse with the wrong payload **is not** a nonce replay error.
- A unique business ID does not by itself store the **returned response** or the state of a timed-out request; it is an additional layer and does not necessarily replace an idempotency record.

### 2.1. Should the Client or Server Generate the Idempotency Key?

In many APIs, the client generates a value **stable for one business intent** before the first send, and persists it in a durable client job/outbox. The server may issue keys or request tokens in another protocol, but should not auto-generate a new key **on every request arriving at the server** if the goal is recognizing retries of the same intent.

A client can use a UUID v4 or 16+ random bytes from a CSPRNG. The lab contract here uses the string `pay-2026-701` for readability; **this is a test fixture**, not a recommendation to create predictable IDs in production.

An idempotency key does not have to be secret, though it should have good entropy/uniqueness to avoid accidental reuse. **Never use this key as an access token**, and do not embed sensitive account/user data into the key.

### 2.2. Where Should Idempotency Be Applied?

Operations with side effects are obvious candidates: creating payments, payouts, transfers, placing orders, issuing tickets, creating billable resources. For `GET` with no side effects under HTTP semantics, an idempotency key is usually unnecessary. `PUT`/`DELETE` are idempotent under HTTP semantics, though some designs still need protection for secondary **events/notifications/side effects**.

Avoid applying a blanket "every POST caches a key" mechanism without understanding the domain: the scope, fingerprint, response/recovery, and retention of a payout differ completely from sending an email or generating a temporary report.

## 3. What Must an Idempotency Key Contract Decide?

### 3.1. Singleton Header and Schema

The illustrative contract uses `X-Idempotency-Key`, a custom application header. An API may also use `Idempotency-Key` per its convention; **choose one official name and grammar** per protocol version, without arbitrary fallbacks.

```text
X-Idempotency-Key: pay-2026-701
Allowed schema (lab): [A-Za-z0-9._-]{8,64}
Required: exactly one occurrence
Max length: 64 ASCII characters
Value case-sensitive: Pay-2026-701 != pay-2026-701
No spaces, comma, slash, CR/LF, Unicode, wildcard or zero byte
```

At ingress, you must:

1. Check **HTTP field names case-insensitively**: `X-Idempotency-Key` and `x-idempotency-key` are the same field.
2. Reject **duplicate occurrences**, even with identical values, before a gateway/framework merges them or picks first/last.
3. Let the HTTP parser handle syntactic OWS; have the application layer validate the semantic value against the grammar. Do not silently `trim()` or lowercase invalid input afterward to "make it valid."
4. Reject oversized values, control characters, CR/LF, obs-fold, and header injection; enforce limits on total header/request size.
5. Do not accept the idempotency key from query/cookie/`X-Original-Idempotency-Key` when the official header is missing.
6. Include the key in **HMAC signed headers** so proxies and attackers cannot change the business intent identifier while keeping the old signature valid.

**Warning:** Java's `request.getHeader("X-Idempotency-Key")` typically returns only one value. That **does not prove** the wire request had exactly one occurrence. You must inspect occurrences at the HTTP adapter/ingress before occurrence data is lost.

### 3.2. Key Scope Must Not Be Arbitrary

One choice for a payout API:

```text
Idempotency scope key =
  (environment, verifiedPrincipalId, operation, idempotencyKey)

Example:
  ("prod", "merchant-42", "POST /v1/payouts", "pay-2026-701")
```

Within that scope, the record holds the **intent fingerprint** and state. Consequences:

- Client `merchant-73` using the same key string has a **separate namespace** and never sees `merchant-42`'s response or payout.
- The same client using key A or B during rotation remains in the **same namespace**. **Exclude key ID from the idempotency scope** if retries must not duplicate after rotation.
- Different operations can use the same key if the contract scopes per operation. If the product chooses keys unique **across the entire client**, document and test that policy.
- Do not build the scope from caller-declared `X-Client-Id` **before HMAC**. Obtain the verified principal from the trusted credential after authentication.
- The operation must be a server-normalized route/command identifier, not a self-declared path string prone to aliases.

**Never use a global `(idempotencyKey)` scope alone** if multiple tenants might guess or collide on keys, as that can enable cross-tenant denial-of-service or return responses containing another tenant's data.

### 3.3. TTL and Retention Are a Business Contract

Nonces typically only need retention until the end of the request acceptance window, such as a few minutes. Idempotency records must survive across **the entire window during which the client can retry and the business needs to prevent re-execution**—hours, days, or longer depending on the domain.

The **24-hour** example for payouts in a lab environment is an **illustrative decision**, not a universal standard. Determine:

- Retry limits of client SDKs and job workers.
- Potential delays in receiving late responses, timeouts, and network partitions.
- Third-party processor/PSP response or reconciliation windows.
- Business retention/regulatory requirements; whether business ID mappings must persist longer than idempotency record expiry.
- When a key may be reused **after expiration**; API documentation must state whether that becomes a new request or a handled conflict.

TTL **must not** be as short as the nonce TTL if a request can be retried minutes or hours later. Conversely, retaining all responses/errors and bodies forever increases storage cost and security risk; apply retention policies and data minimization.

## 4. Intent Fingerprint: Does the Same Key Truly Mean the Same Intent?

### 4.1. Why Is a Fingerprint Needed?

A caller sends:

```text
First request:
  X-Idempotency-Key: pay-2026-701
  amount: 175000
  destination: acc-9

Second request:
  X-Idempotency-Key: pay-2026-701
  amount: 999000
  destination: acc-777
```

If the server simply looks up the key and returns the **old response** without checking the payload, the client may fail to notice it sent mismatched data; worse, an implementation might execute the **new intent** under the old key. The contract requires that the same key only be reused for the **same business intent**.

The server computes a **stable fingerprint from the business components** of the request:

```text
fingerprint = SHA256(
    UTF8(stableOperationCanonicalization(request))
)
```

In the lab, operation canonicalization has 6 lines:

```text
POST
/v1/payments
currency=VND
authority:api.example.test
content-type:application/json
body-sha256:37ce56a869e62e4a0652f197890101d3493fbb7fbea61d4b42862fad6e6679b8
```

Joined by LF, **no trailing LF**, UTF-8. SHA-256 of the operation input:

```text
stable operation input = 163 UTF-8 bytes
operation fingerprint SHA-256 hex:
794c56d2ee7bf4c4c718c7b3564e40bb682cf22ecd2ec61ae1b854c0088c31e0
```

The operation fingerprint is computed **after authentication verifies the request**; it is not a MAC and does not prove the principal. It is a **representation of the verified intent** to compare against the existing idempotency record.

### 4.2. Which Fields Must Be Excluded from the Operation Fingerprint?

So that a retry with a valid new HMAC still counts as the **same intent**, the operation fingerprint **excludes**:

- `X-Timestamp`: differs on retry.
- `X-Nonce`: must differ on retry.
- `X-Signature`: changes with the new canonical request.
- `X-Key-Id`: may change during key rotation for the same verified principal.
- `X-Idempotency-Key`: already part of the **lookup scope**; no need to repeat it in the fingerprint.

Conversely, the fingerprint must cover every field that can alter **business effects**: method/operation, resource, amount, currency, destination, business-controlling headers, body, normalized content, or equivalent robust fields.

For example, if an `X-Account-Id` header determines the debit account but is absent from the fingerprint, a caller could reuse a key for another account undetected. That header **must also be HMAC-protected** or come from a trusted security context.

### 4.3. Exact Bytes or JSON Semantic Equivalence?

The lab uses **SHA-256 of the exact body bytes**, since that is also the body representation signed by HMAC. Two JSON documents with the same object but differing whitespace/key order will yield **different fingerprints**:

```json
{"amount":175000,"destination":"acc-9"}
```

and:

```json
{ "destination": "acc-9", "amount": 175000 }
```

If a product wants to treat those two requests as the same intent, it must define **canonical JSON/business projection** explicitly: which fields matter, how duplicate JSON keys are handled, number precision, defaults, Unicode, timezones, and serialization. Do not let client/gateway/server use different JSON parsers and guess "equivalence."

**V1 decision:** exact body bytes must stay unchanged when retrying the same idempotency key. This is a strict policy, easy to test and free of ambiguity. Client SDKs should retain the original body bytes / signed business fields for retries, updating only authn timestamp/nonce/signature.

### 4.4. Fingerprints Must Also Be Checked Under the Same Authorization

Even if two requests have the exact same fingerprint hash, the server must never return a cached response to an **unauthenticated/unauthorized** caller. Mandatory order:

1. Verify HMAC + key state + timestamp + nonce (authn/freshness).
2. Verify the principal is authorized to execute/view the operation and resource **at the current time**.
3. Scope by trusted principal and look up the idempotency record.
4. Compare fingerprints; if different, reject conflict; if identical, replay result or return in-progress response.

If permissions were revoked since the first attempt, the idempotency cache **must not become a bypass around authorization** to retrieve an old response containing sensitive data.

## 5. Idempotency Store Decision Table

Once the request has been authenticated and authorized, perform atomic reservation/lookup:

| Record in scope | Fingerprint | State | Result under V1 contract |
| --- | --- | --- | --- |
| Absent | — | — | **Reserve** `PENDING` record; only one owner may execute business logic |
| Exists | **Different** | Any still valid | `409 Idempotency conflict`; do not alter record / do not run business logic |
| Exists | **Same** | `PENDING` | Do not start business logic twice; `202 Accepted` + `Retry-After` or `409 in progress` per policy |
| Exists | **Same** | `COMPLETED` | Return **stored result** (valid HTTP status/body) after authz |
| Exists | **Same** | `FAILED_FINAL` | Return terminal error result cached per policy; do not re-execute |
| Record past retention | — | Expired | May be treated as new intent **only per API contract**; still need business unique constraints |
| Store unavailable | — | Unknown | **Fail-closed**; do not run unprotected side effects |

**Same key + different fingerprint** must be a conflict even while the record is `PENDING`. If an implementation allowed the second request to overwrite the fingerprint, it could alter an already-reserved transaction.

### 5.1. State Machine

```mermaid
stateDiagram-v2
    [*] --> ABSENT
    ABSENT --> PENDING: Atomic reserve(key, fingerprint)
    PENDING --> COMPLETED: Commit business and result
    PENDING --> FAILED_FINAL: Terminal error per business policy
    PENDING --> RECOVERY: Owner died / timed out
    RECOVERY --> PENDING: Reclaim with fencing + reconcile
    RECOVERY --> COMPLETED: Discovered side effect committed
    COMPLETED --> [*]: Retention expiration per policy
    FAILED_FINAL --> [*]: Retention expiration per policy
```

In this state machine, `RECOVERY` does not mean "re-run the side effect immediately." You must first determine whether the prior transaction **committed or not**. When an external provider is involved, reconcile or call the provider with a **stable provider-side idempotency key** before deciding to retry.

### 5.2. Response Replay Should Have Deterministic Behavior

Example contract:

- First success: `201 Created` with body containing `payoutId` and payout status.
- Retry after `COMPLETED`: return **201 and the same stored result body**; may add `Idempotency-Replayed: true` if published by the API, without leaking data outside the principal.
- Retry while `PENDING`: `202 Accepted` with `Retry-After`, plus a safe identifier so the client knows what to poll; or `409` with an "in progress" code. **Pick one approach** for the endpoint.
- Same key / different fingerprint: `409 Conflict` with an error message that leaks no secrets/resources of other tenants.
- Invalid HTTP syntax or invalid HMAC: reject at authn **before looking up the idempotency store**.

Some systems cache error responses too; others cache only successes and deterministic final failures. **Do not arbitrarily cache every `500`**: a transient DB/provider failure could become locked in as a "permanent" error for that key. Policy must specify which errors count as `FAILED_FINAL` and how recovery from `PENDING` works.

## 6. Atomic Reservation and Transactions: Guaranteeing No Double Execution

### 6.1. Why `get-if-absent then put` Is Not Enough

Wrong pseudocode:

```text
if store.get(scopeKey) == null:
    executePayout()
    store.put(scopeKey, SUCCESS)
else:
    return storedResponse
```

Two threads/replicas can both see the key absent and both create a payout. A `ConcurrentHashMap` inside **one JVM** does not protect other gateways, and an eventually consistent cache does not guarantee at-most-one across regions.

Instead, **reserve atomically before the side effect**, binding an immutable fingerprint and owner/fencing token. Every concurrent request must observe **the same reservation/record**, without launching additional business executions.

### 6.2. Preventing Races with Database Transactions

One approach using a relational database:

```sql
-- Illustrative schema, adjust for your actual database and transaction isolation.
CREATE TABLE idempotency_requests (
    environment         VARCHAR(32)  NOT NULL,
    principal_id        VARCHAR(128) NOT NULL,
    operation           VARCHAR(128) NOT NULL,
    idempotency_key     VARCHAR(64)  NOT NULL,
    intent_fingerprint  CHAR(64)     NOT NULL,
    state               VARCHAR(20)  NOT NULL,
    response_status     INTEGER,
    response_body       TEXT,
    expires_at          TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (environment, principal_id, operation, idempotency_key)
);
```

Transaction pseudocode for a **side effect in the same database**:

```text
BEGIN TRANSACTION

1. INSERT idempotency row as PENDING if absent
   (unique constraint prevents two concurrent rows)
2. SELECT row FOR UPDATE
3. If fingerprint differs => ROLLBACK, return 409
4. If COMPLETED => load stored result, COMMIT, return result
5. If another owner still processing => return in-progress per contract
6. As reserved owner:
     create payout / update ledger rows in SAME transaction
     update idempotency row = COMPLETED + safe response data
7. COMMIT atomically

Send HTTP response AFTER COMMIT.
```

Depending on the database, `INSERT ... ON CONFLICT DO NOTHING` and `SELECT ... FOR UPDATE` have different lock-waiting and serialization-handling semantics. Test at your real isolation level. If the business write and idempotency record **commit in the same transaction**, a network failure after commit still lets retries read back the result without creating another payout.

**Do not execute business logic before the reservation is secured.** Do not hold a database lock open across a network API call if an outbox/saga pattern can be used instead.

### 6.3. Calling an Out-of-DB Provider Makes "Exactly Once" Harder

If the service calls an external payment provider:

```text
Reserve PENDING in DB → Call provider to create payment → Process crashes
```

The DB may still show `PENDING` even though the provider **already** created the payment. If recovery only checks the DB and calls the provider again with **a new identifier**, a second payment can be created.

Production designs should combine:

- A stable **provider idempotency identifier** per business intent if the third party supports it.
- A **transactional outbox** / job record ensuring the outbound command is persisted atomically with local state.
- **Reconciliation** via provider reference/transaction ID to determine the side effect before retrying.
- Unique constraints on business references and **fencing/leases** on worker takeovers so stale owners cannot commit.
- A state machine with an uncertain state (`IN_PROGRESS`/`UNKNOWN`) rather than arbitrarily marking `FAILED`.

**Never claim "exactly-once end-to-end"** merely because an idempotency table exists. Actual guarantees depend on transaction boundaries, provider semantics, and failure recovery. A safe phrasing is: **at-most-once effect within the controlled scope and published retention**, with state recovery upon distributed failures.

### 6.4. Do Not Delete `PENDING` Just Because a TTL Expired While a Worker Is Still Running

Suppose worker A reserved the key and the provider is responding slowly; `PENDING` expires and worker B re-reserves the same key. Both may execute the side effect.

You need a lease with an **owner/fencing token**, suitable heartbeats/expiry, recovery reconciliation, and transactions protecting business writes. When ownership transfers, the token changes and any completion command from the old owner must be rejected. **However, DB-level fencing cannot revoke a side effect already sent to a provider**; provider idempotency or reconciliation remains mandatory.

Idempotency retention is not the same as a worker lease; retain result records longer than worker lifecycles and never let cleanup jobs delete state while a side effect remains undetermined.

## 7. HMAC Contract Integrating the Idempotency Key

For byte-level testing, this lesson defines the **`HTTP-HMAC-IDEMPOTENCY-V1`** contract. This is an **illustrative** contract, not a mandatory HTTP/JCA standard.

### 7.1. Signed Components and Encoding Rules

Request fixture:

```http
POST /v1/payouts?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-42
X-Key-Id: key-2026-b
X-Timestamp: 1790000015
X-Nonce: EBESExQVFhcYGRobHB0eHw
X-Idempotency-Key: pay-2026-701
X-Signature: 9AGBxt6AF0ZgxxnsDNO2vQPYWsiwbzIobZ9KxXxPEqM

{"payoutId":"po-701","amount":175000,"destination":"acc-9"}
```

The protocol specifies:

1. Method `POST`, raw path `/v1/payouts`, raw query `currency=VND`, external authority `api.example.test` taken at the trusted authentication boundary.
2. Headers `content-type`, `x-client-id`, `x-key-id`, `x-timestamp`, `x-nonce`, `x-idempotency-key` **are all in the HMAC input** in fixed order, lowercase ASCII names.
3. Every signed header and `X-Signature` appears in exactly one occurrence, with no CR/LF, duplicates, or parser disagreement. `X-Idempotency-Key` matches `[A-Za-z0-9._-]{8,64}`.
4. Body SHA-256 is computed over the **exact UTF-8 bytes** of the fixture, with no trailing LF, before any JSON re-serialization. Content coding `identity`, content type `application/json`.
5. Canonical request consists of 12 lines joined by `\n` (LF), **no trailing LF**, UTF-8 encoded.
6. Raw HMAC-SHA256 tag is **32 bytes**, encoded as unpadded Base64url **43 ASCII characters**. `X-Signature` is the output and is not part of the canonical input.
7. Timestamp is epoch seconds; nonce is raw 16 bytes encoded as 22-character Base64url. Server checks freshness and atomically claims the nonce after HMAC passes.
8. Secret is selected from the trusted credential store by `(environment,clientId,keyId)`. Never treat self-declared client ID / key ID / idempotency key as a verified principal.
9. Idempotency fingerprint is computed from **stable operation input**, excluding timestamp/nonce/key ID/signature; idempotency key is used in the scope.
10. After HMAC, freshness, and nonce claim, the service **authorizes** the principal against scope/resource before reading/returning a cached business result or reserving a transaction.

### 7.2. Exact 12-Line Canonical Request

```text
HTTP-HMAC-IDEMPOTENCY-V1
POST
/v1/payouts
currency=VND
authority:api.example.test
content-type:application/json
x-client-id:merchant-42
x-key-id:key-2026-b
x-timestamp:1790000015
x-nonce:EBESExQVFhcYGRobHB0eHw
x-idempotency-key:pay-2026-701
37ce56a869e62e4a0652f197890101d3493fbb7fbea61d4b42862fad6e6679b8
```

Total **12 lines, 305 UTF-8 bytes**, LF only, no trailing LF. The final line is lowercase hex SHA-256 of the exact body:

```json
{"payoutId":"po-701","amount":175000,"destination":"acc-9"}
```

### 7.3. Golden Vector: Verifying Both MAC and Business Fingerprint

**Public** test key, strictly never use for signing in production:

```text
Test secret hex (32 bytes: 00..1f):
000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f

Nonce raw hex:
101112131415161718191a1b1c1d1e1f
Nonce Base64url no padding:
EBESExQVFhcYGRobHB0eHw

Exact body byte count: 59
SHA-256(body) hex:
37ce56a869e62e4a0652f197890101d3493fbb7fbea61d4b42862fad6e6679b8

Canonical HMAC input: 12 lines, 305 UTF-8 bytes
Raw HMAC-SHA256 tag (hex, 32 bytes):
f40181c6de80174660c719ec0cd3b6bd03d85ac8b06f32286d9f4ac57c4f12a3

Expected Base64url signature (43 chars, no padding):
9AGBxt6AF0ZgxxnsDNO2vQPYWsiwbzIobZ9KxXxPEqM

Stable operation input: 6 lines, 163 UTF-8 bytes
Operation fingerprint SHA-256 hex:
794c56d2ee7bf4c4c718c7b3564e40bb682cf22ecd2ec61ae1b854c0088c31e0
```

These values were computed **independently** with SHA-256/HMAC-SHA256 primitives. Do not rely solely on `sign() == verify()` inside the same class: both sides could omit `X-Idempotency-Key` from the signed input and a roundtrip test would still pass.

The **fixed test timestamp** `1790000015` will not necessarily be within the live freshness window at runtime. Golden tests verify exact input bytes and MAC output. Integration tests for authentication/retry must use `Clock.fixed` or fresh timestamps/nonces and re-sign.

### 7.4. Why Must the Key Be Signed While the Fingerprint Excludes It?

This difference is **intentional**:

- **HMAC input** includes the idempotency key to protect it from tampering; it also includes timestamp/nonce/key ID to bind the authentication message.
- **Idempotency scope** includes the idempotency key and verified principal/operation to identify the business intent.
- **Operation fingerprint** compares the **stable business content**, which must not change when the client retries with a fresh timestamp, nonce, signature, or rotates to a new secret/key ID.

These three structures answer **three different questions**: *Who signed and what was signed?*, *which intent is this?*, and *was the intent's content altered?*.

## 8. Java 17: Sign Request, Verify Nonce, and Generate Stable Fingerprint

The Java 17 example below can be placed in `IdempotencyHmacV1.java` in a standalone lab. It contains:

- `SignedRequest` for data already normalized by the HTTP adapter. **The adapter must catch duplicate headers, HTTP framing issues, raw URI, and trust boundaries** before constructing the record.
- `canonicalBytes` and `signForTest` to verify HMAC input and Base64url signature.
- `verify` checking credential, raw HMAC tag, freshness, and nonce; only then producing `VerifiedIntent`.
- `operationFingerprint` **intentionally excluding** timestamp, nonce, key ID, idempotency key, and HMAC tag.

This class **does not perform authorization itself** and **does not execute payouts**. The caller must authorize the principal before passing `VerifiedIntent` to the idempotency coordinator.

### 8.1. Class IdempotencyHmacV1

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Optional;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class IdempotencyHmacV1 {
    private static final String VERSION = "HTTP-HMAC-IDEMPOTENCY-V1";
    private static final String HMAC_ALGORITHM = "HmacSHA256";
    private static final long PAST_SECONDS = 300L;
    private static final long FUTURE_SECONDS = 30L;
    private static final long NONCE_MARGIN_SECONDS = 60L;

    public static final String OPERATION = "POST /v1/payouts";

    public record SignedRequest(
        String method, String rawPath, String rawQuery,
        String trustedAuthority, String contentType,
        String clientId, String keyId,
        String timestamp, String nonce,
        String idempotencyKey, byte[] exactBodyBytes
    ) {
        // Prevent caller from mutating byte[] after verification.
        public SignedRequest {
            if (exactBodyBytes == null) {
                throw new IllegalArgumentException("Missing body");
            }
            exactBodyBytes = exactBodyBytes.clone();
        }
        @Override
        public byte[] exactBodyBytes() {
            return exactBodyBytes.clone();
        }
    }

    public record Credential(
        String ownerClientId, String keyId,
        String algorithm, boolean active,
        long notBeforeEpoch, long expiresAtEpoch,
        byte[] secret
    ) {}

    public record VerifiedIntent(
        String verifiedClientId,
        String operation,
        String idempotencyKey,
        String fingerprintHex
    ) {}

    public interface CredentialStore {
        // Implementation must scope by deployment environment.
        Optional<Credential> find(
            String environment, String clientId, String keyId);
    }

    public interface NonceStore {
        // Atomic insert-if-absent on shared replay store.
        // Connection errors / unknown claim outcomes must fail-closed.
        boolean claim(
            String environment, String verifiedClientId,
            byte[] rawNonce, long expiresAtEpoch);
    }

    private IdempotencyHmacV1() {}

    private static void validate(SignedRequest r) {
        if (r == null
                || r.exactBodyBytes().length > 1_048_576
                || !"POST".equals(r.method())
                || !"/v1/payouts".equals(r.rawPath())
                || !"currency=VND".equals(r.rawQuery())
                || !"api.example.test".equals(r.trustedAuthority())
                || !"application/json".equals(r.contentType())
                || r.clientId() == null
                || !r.clientId().matches("[A-Za-z0-9._-]{1,64}")
                || r.keyId() == null
                || !r.keyId().matches("[A-Za-z0-9._-]{1,64}")
                || r.idempotencyKey() == null
                || !r.idempotencyKey().matches("[A-Za-z0-9._-]{8,64}")
                || r.timestamp() == null
                || !r.timestamp().matches("[1-9][0-9]{0,18}")) {
            throw new IllegalArgumentException("Invalid signed input");
        }
        try {
            Long.parseLong(r.timestamp());
        } catch (NumberFormatException invalid) {
            throw new IllegalArgumentException("Timestamp overflow", invalid);
        }
        strictDecode(
            r.nonce(), 22, 16, "nonce");
    }

    private static byte[] strictDecode(
            String encoded, int encodedLength,
            int rawLength, String field) {
        if (encoded == null
                || encoded.length() != encodedLength
                || !encoded.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException(
                "Malformed " + field + " encoding");
        }
        final byte[] raw;
        try {
            raw = Base64.getUrlDecoder().decode(encoded);
        } catch (IllegalArgumentException invalid) {
            throw new IllegalArgumentException(
                "Invalid Base64url " + field, invalid);
        }
        if (raw.length != rawLength
                || !Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(raw).equals(encoded)) {
            throw new IllegalArgumentException(
                "Noncanonical " + field);
        }
        return raw;
    }

    private static String sha256Hex(byte[] bytes)
            throws GeneralSecurityException {
        return HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(bytes));
    }

    private static String bodySha256(SignedRequest r)
            throws GeneralSecurityException {
        return sha256Hex(r.exactBodyBytes());
    }

    public static byte[] canonicalBytes(SignedRequest r)
            throws GeneralSecurityException {
        validate(r);
        String canonical = String.join("\n",
            VERSION,
            r.method(),
            r.rawPath(),
            r.rawQuery(),
            "authority:" + r.trustedAuthority(),
            "content-type:" + r.contentType(),
            "x-client-id:" + r.clientId(),
            "x-key-id:" + r.keyId(),
            "x-timestamp:" + r.timestamp(),
            "x-nonce:" + r.nonce(),
            "x-idempotency-key:" + r.idempotencyKey(),
            bodySha256(r)
        );
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    public static String operationFingerprint(SignedRequest r)
            throws GeneralSecurityException {
        validate(r);
        // Only fields determining business intent.
        // Principal/operation/key belong to the idempotency scope.
        String operation = String.join("\n",
            r.method(),
            r.rawPath(),
            r.rawQuery(),
            "authority:" + r.trustedAuthority(),
            "content-type:" + r.contentType(),
            "body-sha256:" + bodySha256(r)
        );
        return sha256Hex(
            operation.getBytes(StandardCharsets.UTF_8));
    }

    private static byte[] hmac(byte[] secret, byte[] input)
            throws GeneralSecurityException {
        if (secret == null || secret.length < 32) {
            throw new IllegalStateException(
                "HMAC credential secret missing or weak");
        }
        Mac mac = Mac.getInstance(HMAC_ALGORITHM);
        mac.init(new SecretKeySpec(secret, HMAC_ALGORITHM));
        return mac.doFinal(input);
    }

    public static String signForTest(
            SignedRequest r, byte[] sharedSecret)
            throws GeneralSecurityException {
        byte[] tag = hmac(sharedSecret, canonicalBytes(r));
        return Base64.getUrlEncoder().withoutPadding()
            .encodeToString(tag);
    }

    public static Optional<VerifiedIntent> verify(
            SignedRequest r, String signatureText,
            String environment, CredentialStore credentials,
            NonceStore replayNonces, Clock trustedServerClock
    ) throws GeneralSecurityException {
        // HTTP adapter already rejected duplicates/CRLF/oversized wire fields.
        byte[] input = canonicalBytes(r);
        byte[] supplied = strictDecode(
            signatureText, 43, 32, "signature");

        // clientId and keyId are untrusted: lookup selectors only.
        Optional<Credential> found = credentials.find(
            environment, r.clientId(), r.keyId());
        if (found.isEmpty()) return Optional.empty();

        Credential c = found.get();
        long now = trustedServerClock.instant().getEpochSecond();
        if (!c.active()
                || !r.clientId().equals(c.ownerClientId())
                || !r.keyId().equals(c.keyId())
                || !HMAC_ALGORITHM.equals(c.algorithm())
                || now < c.notBeforeEpoch()
                || now >= c.expiresAtEpoch()) {
            return Optional.empty();
        }

        byte[] expected = hmac(c.secret(), input);
        if (!MessageDigest.isEqual(expected, supplied)) {
            return Optional.empty();
        }

        long ts = Long.parseLong(r.timestamp());
        final long oldest, newest, expiresAt;
        try {
            oldest = Math.subtractExact(now, PAST_SECONDS);
            newest = Math.addExact(now, FUTURE_SECONDS);
            expiresAt = Math.addExact(
                ts, PAST_SECONDS + NONCE_MARGIN_SECONDS);
        } catch (ArithmeticException overflow) {
            throw new IllegalStateException(
                "Cannot evaluate trusted freshness window", overflow);
        }
        if (ts < oldest || ts > newest) return Optional.empty();

        // Replay key relies only on authenticated owner, not keyId.
        byte[] rawNonce = strictDecode(
            r.nonce(), 22, 16, "nonce");
        if (!replayNonces.claim(
                environment, c.ownerClientId(), rawNonce, expiresAt)) {
            return Optional.empty();
        }

        return Optional.of(new VerifiedIntent(
            c.ownerClientId(),
            OPERATION,
            r.idempotencyKey(),
            operationFingerprint(r)
        ));
    }
}
```

### 8.2. Security Boundaries of the Illustrative Class

- `SignedRequest` holds components **already parsed properly by the HTTP adapter**. If ingress drops duplicate `X-Idempotency-Key` information, this class cannot detect it on its own.
- The example accepts only one endpoint and one external authority; production needs clear method/URI/query, signed headers/body, content coding, and host/tenant trust canonicalization.
- `CredentialStore.find` must scope by environment + client + key ID, verifying owner, algorithm, key state, and rotation/revocation. Do not try all secrets until a signature matches.
- Raw HMAC tag is 32 bytes; compared via `MessageDigest.isEqual`. That does not automatically make all HTTP code paths constant-time.
- The nonce is claimed **after MAC and timestamp**, scoped by verified client, excluding key ID from the namespace across key rotation. Exceptions from KMS/JCA/nonce store must fail closed.
- `VerifiedIntent` is not an authorization token that can be passed from the client. It is the verifier's internal output, and **authorization** is still required before reading the idempotency record.
- `Credential.secret` is a byte array in the lab; production requires properly designed lifecycle, zeroization, caching, and a secret manager.

### 8.3. Why Is the Fingerprint Generated After Checking HMAC?

The server can compute the fingerprint from the parsed body before MAC verification because it is an unkeyed hash, but it **must not treat it as an authenticated intent** or look up/return a cached response solely based on the fingerprint and caller header IDs. The example returns `VerifiedIntent` **only after** the HMAC, timestamp, and nonce are valid, reducing the risk of confusing a pre-authentication data path with a business action.

If the body contains sensitive data with a small value space (for example, an amount or PIN), a SHA-256 fingerprint can leak structure if exposed externally. Store fingerprints in access-controlled storage or telemetry; never treat them as safe to emit into public logs.

## 9. Java 17: Atomic Idempotency Reservation Model in One JVM

The following code illustrates the `begin/complete` contract. It uses `ConcurrentHashMap.compute` to guarantee **one owner per scope key within the same JVM**, but it does **not** guarantee transactions with a business database or an external provider. Do not use this class as a production idempotency store for a multi-replica environment.

### 9.1. Class InMemoryIdempotencyStoreV1

```java
import java.util.Objects;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

public final class InMemoryIdempotencyStoreV1 {
    public enum State { PENDING, COMPLETED, FAILED_FINAL }
    public enum Kind { OWNER, IN_PROGRESS, REPLAY_FINAL, CONFLICT }

    // keyId is EXCLUDED from Scope so key rotation stays idempotent.
    public record Scope(
        String environment,
        String verifiedClientId,
        String operation,
        String idempotencyKey
    ) {}

    private record Entry(
        String fingerprintHex,
        State state,
        String ownerToken,
        int httpStatus,
        String responseBody,
        long expiresAtEpoch
    ) {}

    public record Decision(
        Kind kind,
        int httpStatus,
        String responseBody,
        String ownerToken
    ) {}

    private final ConcurrentHashMap<Scope, Entry> records =
        new ConcurrentHashMap<>();

    // Run ONLY after authn and authorization have succeeded.
    // expiry is the retention deadline of the business idempotency record.
    public Decision begin(
            Scope scope, String fingerprint,
            long trustedNow, long expiry) {
        Objects.requireNonNull(scope, "scope");
        if (fingerprint == null
                || !fingerprint.matches("[0-9a-f]{64}")
                || expiry <= trustedNow) {
            throw new IllegalArgumentException(
                "Invalid fingerprint or expiry");
        }

        AtomicReference<Decision> decision = new AtomicReference<>();
        records.compute(scope, (key, old) -> {
            if (old != null) {
                if (old.state() == State.PENDING) {
                    // Do not auto-delete/steal a pending entry on TTL expiry:
                    // external side effects must be reconciled first.
                    if (!old.fingerprintHex().equals(fingerprint)) {
                        decision.set(new Decision(
                            Kind.CONFLICT, 409, null, null));
                        return old;
                    }
                    decision.set(new Decision(
                        Kind.IN_PROGRESS, 202, null, null));
                    return old;
                }
                if (old.expiresAtEpoch() > trustedNow) {
                    // Only a final record still within retention enforces
                    // fingerprint comparison / blocks reuse for other intents.
                    if (!old.fingerprintHex().equals(fingerprint)) {
                        decision.set(new Decision(
                            Kind.CONFLICT, 409, null, null));
                        return old;
                    }
                    decision.set(new Decision(
                        Kind.REPLAY_FINAL,
                        old.httpStatus(),
                        old.responseBody(),
                        null));
                    return old;
                }
                // Only an expired final record can become a new intent
                // per API policy.
                // Business UNIQUE constraints remain an extra defense layer.
            }

            String owner = UUID.randomUUID().toString();
            Entry fresh = new Entry(
                fingerprint, State.PENDING, owner, 0, null, expiry);
            decision.set(new Decision(
                Kind.OWNER, 0, null, owner));
            return fresh;
        });
        return decision.get();
    }

    public boolean complete(
            Scope scope, String ownerToken,
            String fingerprint, int httpStatus,
            String responseBody, boolean finalFailure) {
        AtomicBoolean updated = new AtomicBoolean(false);
        records.compute(scope, (key, old) -> {
            if (old == null || old.state() != State.PENDING
                    || !Objects.equals(
                        old.ownerToken(), ownerToken)
                    || !old.fingerprintHex().equals(fingerprint)) {
                return old;
            }

            updated.set(true);
            return new Entry(
                old.fingerprintHex(),
                finalFailure ? State.FAILED_FINAL : State.COMPLETED,
                old.ownerToken(),
                httpStatus, responseBody,
                old.expiresAtEpoch()
            );
        });
        return updated.get();
    }
}
```

**Important note on expired records:** `begin` above treats `PENDING` as non-replaceable even after TTL, because a worker or provider may still be processing. Recovering from pending requires a **separate process** with lease/fencing tokens, provider reconciliation, and atomic state transitions. For an expired `COMPLETED` record, V1 permits treating the key as a new intent **only if** the product explicitly chose that policy; business uniqueness constraints must still prevent duplicate transactions.

### 9.2. Purpose of the Owner Token

`ownerToken` is generated when a new reservation succeeds. Only the owner holding the matching token and matching fingerprint may call `complete`. This reduces the risk of a non-reserving retry overwriting the original owner's result.

In distributed production, the token must be tied to **reliable lease/fencing semantics and transactions**, typically not just an arbitrary UUID. When a lease transfers ownership, the old owner must be blocked from committing; however, if the old owner already dispatched an external side effect, internal fencing **is not enough** to undo it. External idempotency and reconciliation are required.

### 9.3. Why Must the Record Store the Response?

A request might commit a payout and then lose the HTTP response. When retrying with a **new nonce, new HMAC, same idempotency key + fingerprint**, the server reads `COMPLETED` and returns the stored result. If it stored only a boolean `processed=true`, the client might not know the `payoutId`, status, or required metadata and would have to query a separate flow.

Responses must be **redacted/minimized** per authorization; you can store the business result reference and reconstruct the response rather than storing a raw HTTP response containing sensitive headers. When permissions change, **re-authorize** before returning stored data.

**Do not store signatures, nonces, raw secrets, or full sensitive requests in the idempotency record** without a controlled justification. They are unnecessary for identifying the same business intent.

## 10. Java 17: Golden Vector, Retry, Conflict, and Concurrency Checks

The test harness below combines the `IdempotencyHmacV1` verifier and the simulated store. It verifies:

1. Golden canonical 305 bytes, Base64url signature, and fixed operation fingerprint.
2. Initial request authenticating with nonce N1, reserving `OWNER`, writing `COMPLETED` response.
3. Retry with different **timestamp T2, nonce N2, HMAC S2**, yet **same idempotency key + fingerprint** → authentication succeeds, idempotency returns `REPLAY_FINAL` without re-running business logic.
4. Same key with different business content → `CONFLICT`.
5. Multiple threads concurrently reserving **the same scope** → exactly one `OWNER`.

For true end-to-end testing over HTTP, you still need to test the database, provider, outbox, and gateway. Data inside this class is for lab use only.

### 10.1. Class IdempotencyChecksV1

```java
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Base64;
import java.util.HexFormat;
import java.util.List;
import java.util.Optional;
import java.util.Set;
import java.util.ArrayList;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class IdempotencyChecksV1 {
    private static final Clock TEST_CLOCK = Clock.fixed(
        Instant.ofEpochSecond(1790000000L), ZoneOffset.UTC);

    private static final String GOLDEN_SIGNATURE =
        "9AGBxt6AF0ZgxxnsDNO2vQPYWsiwbzIobZ9KxXxPEqM";

    private static final String GOLDEN_FINGERPRINT =
        "794c56d2ee7bf4c4c718c7b3564e40bb682cf22ecd2ec61ae1b854c0088c31e0";

    private static byte[] testSecret() {
        return HexFormat.of().parseHex(
            "000102030405060708090a0b0c0d0e0f"
          + "101112131415161718191a1b1c1d1e1f");
    }

    private static String nonce(int firstByte) {
        byte[] bytes = new byte[16];
        for (int i = 0; i < 16; i++) {
            bytes[i] = (byte) (firstByte + i);
        }
        return Base64.getUrlEncoder().withoutPadding()
            .encodeToString(bytes);
    }

    private static IdempotencyHmacV1.SignedRequest request(
            String timestamp, String nonce, String body) {
        return new IdempotencyHmacV1.SignedRequest(
            "POST", "/v1/payouts", "currency=VND",
            "api.example.test", "application/json",
            "merchant-42", "key-2026-b",
            timestamp, nonce, "pay-2026-701",
            body.getBytes(StandardCharsets.UTF_8)
        );
    }

    private static IdempotencyHmacV1.CredentialStore credentials() {
        return (env, client, keyId) ->
            "test".equals(env)
            && "merchant-42".equals(client)
            && "key-2026-b".equals(keyId)
            ? Optional.of(new IdempotencyHmacV1.Credential(
                "merchant-42", "key-2026-b",
                "HmacSHA256", true,
                1789990000L, 1790100000L, testSecret()
            ))
            : Optional.empty();
    }

    private static IdempotencyHmacV1.NonceStore nonces() {
        // Test double inside one JVM, NO TTL/persistence.
        Set<String> used = ConcurrentHashMap.newKeySet();
        return (env, client, raw, expiresAt) ->
            used.add(env + "|" + client + "|"
                + HexFormat.of().formatHex(raw));
    }

    private static InMemoryIdempotencyStoreV1.Scope scope(
            IdempotencyHmacV1.VerifiedIntent intent) {
        return new InMemoryIdempotencyStoreV1.Scope(
            "test", intent.verifiedClientId(),
            intent.operation(), intent.idempotencyKey());
    }

    public static void main(String[] args) throws Exception {
        String body = "{"
            + "\"payoutId\":\"po-701\","
            + "\"amount\":175000,"
            + "\"destination\":\"acc-9\"}";
        var initial = request(
            "1790000015", nonce(16), body);

        if (IdempotencyHmacV1.canonicalBytes(initial).length != 305
                || !GOLDEN_SIGNATURE.equals(
                    IdempotencyHmacV1.signForTest(
                        initial, testSecret()))
                || !GOLDEN_FINGERPRINT.equals(
                    IdempotencyHmacV1.operationFingerprint(initial))) {
            throw new AssertionError("Golden HMAC/fingerprint mismatch");
        }

        var replayNonces = nonces();
        var first = IdempotencyHmacV1.verify(
            initial, GOLDEN_SIGNATURE, "test",
            credentials(), replayNonces, TEST_CLOCK);
        if (first.isEmpty()) {
            throw new AssertionError("Valid first request rejected");
        }

        // Production must AUTHORIZE verified principal before begin().
        var store = new InMemoryIdempotencyStoreV1();
        var key = scope(first.get());
        long now = 1790000000L;
        long businessRetention = now + 86_400L; // Lab: 24h
        var reserved = store.begin(
            key, first.get().fingerprintHex(), now, businessRetention);
        if (reserved.kind()
                != InMemoryIdempotencyStoreV1.Kind.OWNER) {
            throw new AssertionError("First request should own reservation");
        }

        // Lab simulates business transaction + persisted response.
        // Production must commit business and record consistently.
        if (!store.complete(
                key, reserved.ownerToken(),
                first.get().fingerprintHex(),
                201, "{\"payoutId\":\"po-701\",\"status\":\"created\"}",
                false)) {
            throw new AssertionError("Completion failed");
        }

        // Real retry: same body and idempotency key, fresh nonce/time.
        var retry = request(
            "1790000016", nonce(32), body);
        String retryTag =
            IdempotencyHmacV1.signForTest(retry, testSecret());
        if (retryTag.equals(GOLDEN_SIGNATURE)) {
            throw new AssertionError("Retry must be re-signed");
        }
        var second = IdempotencyHmacV1.verify(
            retry, retryTag, "test",
            credentials(), replayNonces, TEST_CLOCK);
        if (second.isEmpty()
                || !second.get().fingerprintHex()
                    .equals(first.get().fingerprintHex())) {
            throw new AssertionError("Legitimate retry should authenticate");
        }
        var replay = store.begin(
            scope(second.get()), second.get().fingerprintHex(),
            now, businessRetention);
        if (replay.kind()
                != InMemoryIdempotencyStoreV1.Kind.REPLAY_FINAL
                || replay.httpStatus() != 201) {
            throw new AssertionError(
                "Retry must return persisted final result");
        }

        // Same key but different body: new MAC valid,
        // different fingerprint -> conflict, no business processing.
        var altered = request(
            "1790000017", nonce(48),
            "{\"payoutId\":\"po-701\",\"amount\":999000,"
          + "\"destination\":\"acc-777\"}");
        String alteredTag =
            IdempotencyHmacV1.signForTest(altered, testSecret());
        var changed = IdempotencyHmacV1.verify(
            altered, alteredTag, "test",
            credentials(), replayNonces, TEST_CLOCK);
        if (changed.isEmpty()) {
            throw new AssertionError("Changed request MAC unexpectedly bad");
        }
        var conflict = store.begin(
            scope(changed.get()), changed.get().fingerprintHex(),
            now, businessRetention);
        if (conflict.kind()
                != InMemoryIdempotencyStoreV1.Kind.CONFLICT) {
            throw new AssertionError("Key reused with different intent");
        }

        // Concurrency test proves per-JVM atomic reserve only.
        var concurrent = new InMemoryIdempotencyStoreV1();
        ExecutorService workers = Executors.newFixedThreadPool(8);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<InMemoryIdempotencyStoreV1.Kind>> futures =
            new ArrayList<>();
        try {
            for (int i = 0; i < 32; i++) {
                futures.add(workers.submit(() -> {
                    start.await();
                    return concurrent.begin(
                        key, GOLDEN_FINGERPRINT, now,
                        businessRetention).kind();
                }));
            }
            start.countDown();

            int owners = 0;
            for (var f : futures) {
                if (f.get() == InMemoryIdempotencyStoreV1.Kind.OWNER) {
                    owners++;
                }
            }
            if (owners != 1) {
                throw new AssertionError(
                    "Expected exactly one reservation owner: " + owners);
            }
        } finally {
            workers.shutdownNow();
        }
        System.out.println("Golden, retry, conflict, atomic reserve OK");
    }
}
```

### 10.2. What the Test Harness Does Not Prove

- It uses an in-memory store in a single process, **without durability, network partitions, transaction rollbacks, or provider side effects**.
- The test nonce store uses only a `Set`, without automatic TTL expiration. Production testing requires shared atomic nonce state with expiry matching timestamps.
- The test calls `begin` once `VerifiedIntent` is obtained, while authorization is **assumed**; production must authorize before reading cached responses.
- `store.complete` and "business execution" are not inside **the same transaction** in the test. Never take this decoupled flow into production payouts and claim exactly-once.
- Test data uses a publicly known secret and fixed nonces; it does not prove real-world CSPRNG or key protection.
- Key rotation in production must be tested with two distinct secrets/IDs sharing the **same verified principal**, verifying that operation fingerprint and scope stay unchanged.

## 11. End-to-End API Flow: Every Retry Is Authenticated Anew

```mermaid
flowchart TD
    A["HTTP request over TLS"] --> B{"Parser/headers/duplicates valid?"}
    B -- "No" --> X["Reject"]
    B -- "Yes" --> C["Lookup credential by client + key ID"]
    C --> D{"Credential ACTIVE and raw HMAC tag matches?"}
    D -- "No" --> X
    D -- "Yes" --> E{"Timestamp still valid?"}
    E -- "No" --> X
    E -- "Yes" --> F{"Atomic claim of fresh nonce succeeded?"}
    F -- "No" --> X
    F -- "Yes" --> G["Verified principal from credential"]
    G --> H{"Authorization on action/resource valid?"}
    H -- "No" --> Y["403 / policy deny"]
    H -- "Yes" --> I["Compute stable operation fingerprint"]
    I --> J["Atomic idempotency begin(scope,key,fingerprint)"]
    J --> K{"Decision"}
    K -- "CONFLICT" --> L["409: key used with different intent"]
    K -- "IN_PROGRESS" --> M["202 + Retry-After; do not re-run"]
    K -- "REPLAY_FINAL" --> N["Return authorized persisted result"]
    K -- "OWNER" --> O["Business transaction/outbox"]
    O --> P["Commit side effect + idempotency result"]
    P --> Q["Send HTTP response; may be lost on network"]
```

**Ordering matters:** even for `REPLAY_FINAL`, the retry request must still carry a **valid HMAC, fresh timestamp/nonce**, and pass **authorization**. Never allow callers to send just an idempotency key to retrieve old payment results.

### 11.1. Retrying from an SDK

```text
Before the first request:
  businessIntentId = stable (persisted durably by client)
  idempotencyKey = stable (random/UUIDv4, bound to intent)
  body/method/operation = fixed business intent

Each HTTP attempt:
  nonce = SecureRandom 16 bytes, unpadded Base64url
  timestamp = current UTC epoch seconds
  keyId = current ACTIVE credential ID
  canonicalBytes = canonicalize(method, URI, signed headers,
                                timestamp, nonce, idempotencyKey, body)
  signature = Base64url(HMAC-SHA256(secret, canonicalBytes))
  send HTTPS request

On timeout/uncertain network outcome:
  retry with NEW nonce/timestamp/signature
  SAME idempotencyKey + business intent/fingerprint
```

If the client rotates key IDs, it must sign with the new secret while keeping the **verified principal** and business intent. The server must not scope idempotency by the old key ID if safe retries across two key versions are expected.

### 11.2. Every Retry Uses a Different Nonce

Do not retry by having the HTTP client "replay exact request bytes," because the HMAC remains valid while the nonce store will reject it. An SDK should keep the business request object immutable and **regenerate the authentication headers** on each attempt.

When retrying after a nonce or timestamp error, never try to patch the HMAC signature in isolation. Rebuild the canonical request and **re-sign everything** with the current credential's secret.

### 11.3. Stopping Retries and Polling Status When Needed

If `PENDING` persists or a provider outcome is unclear, the client should have a status lookup API using the **business reference** or idempotency result reference after authn/authz. Enforce bounded exponential backoff, contract-defined `Retry-After`, and rate limits.

Do not retry indefinitely with an idempotency key past its retention window; clients must understand the validity horizon and intent state. Especially with money, **never generate a new key simply because the server returned `500`** without verifying whether the prior transaction committed.

## 12. Gateway, Proxy, and Security Boundaries

### 12.1. Changes That Must Be Tested

| Layer | Scenario | Risk and expected behavior |
| --- | --- | --- |
| HTTP/1.1 → HTTP/2/3 | Header `X-Idempotency-Key` lowercased | Read as same semantic field name; keep **value case-sensitive** |
| Duplicate headers | `X-Idempotency-Key: k1` and `x-idempotency-key: k2` | Reject at ingress before coalescing |
| Proxy rewrite | `/public/v1/payouts` → `/v1/payouts` | Verify at right boundary or use trusted original representation |
| Query parser | Replaces `currency=VND` with different URL-decoded/canonical query | HMAC/fingerprint must share the same contract |
| Body middleware | Parses and re-serializes JSON with different whitespace/numbers | Exact-body fingerprint may conflict; lock down byte extraction point |
| Gateway modifies idempotency key | Value changed while keeping old signature | HMAC mismatch; do not "rescue" via fallbacks |
| Direct backend access | Bypasses gateway HMAC/nonce | Block at network layer or enforce equivalent verification |
| Caller sends `X-Verified-Client` | Spoofs principal to read another tenant's cached response | Strip/distrust; backend accepts only verified security context |
| Gateway retry | Auto-retries non-idempotent POST before knowing outcome | Gateway must preserve key/intent and re-sign per contract if trusted signer |
| Cache/CDN | Caches `201` without user/key scoping | Never leak responses via shared cache; apply `Cache-Control` policy |
| Multi-region | Two regions reserve same key in local caches | Risk of double execution; use consistent coordination/ownership |
| Key rotation | Retry uses new key ID | Scope idempotency by verified client, not key ID |
| Revocation | Old key revoked | Retries signed by revoked key must be rejected even if cached final result exists |
| External provider | Calls provider twice after crash | Stable provider idempotency ID / outbox / reconciliation |

**Never treat a cached idempotency result as an authentication mechanism.** If the gateway verifies and forwards the principal, the gateway–backend link must be authenticated (mTLS or trusted signed assertions/security context). Never trust an internet-supplied `X-Verified-Client: merchant-42` header.

### 12.2. Sign the Exact Request Executed

If HMAC signs body A while middleware transforms it into body B before execution, the idempotency fingerprint might be computed over a different representation. Ensure:

- Canonical HMAC input and operation fingerprint are derived **from the same trusted request semantics**.
- Headers/query/body fields that can affect business effects are **HMAC-protected** and **covered by the fingerprint**.
- The backend never infers method/path/resource from a caller-supplied `X-Original-URI` header.
- Idempotency records are bound to the verified principal and exact operation/tenant to protect cached responses.

## 13. Idempotency Key Test Matrix

Tests must assert three things independently: **authentication pass/fail**, **idempotency decision**, and **business side-effect count**. An endpoint returning `200` while debiting funds twice is still broken.

### 13.1. Headers, HMAC, and Fingerprint

| Test | Scenario | Expectation |
| --- | --- | --- |
| H01 | Golden request V1 | 12 lines, 305 UTF-8 bytes |
| H02 | Exact JSON body fixture | SHA-256 `37ce56a8...6679b8` |
| H03 | Test key `00..1f` | Raw HMAC `f40181c6...4f12a3` |
| H04 | Encode full tag | `9AGBxt6AF0ZgxxnsDNO2vQPYWsiwbzIobZ9KxXxPEqM` |
| H05 | Stable intent input fixture | 6 lines, 163 bytes; fingerprint `794c56d2...8c31e0` |
| H06 | Alter `X-Idempotency-Key`, keep tag | HMAC mismatch |
| H07 | Change nonce/timestamp and re-sign, keep body/intent | Different HMAC, **identical** operation fingerprint |
| H08 | New key ID after rotation, same client/intent | Different HMAC, identical scope and fingerprint |
| H09 | Missing `X-Idempotency-Key` | Rejected per contract |
| H10 | Duplicate idempotency header differing in case | Rejected before coalescing |
| H11 | Key with whitespace/CRLF/Unicode or >64 chars | Rejected for format, cache untouched |
| H12 | Key value case changed | Not auto-lowercased; signature/lookup use exact value |
| H13 | Invalid Base64url/no-padding signature | Rejected before idempotency store |
| H14 | Bad MAC, bad timestamp, or repeated nonce | Does not start an idempotency reservation |
| H15 | Body differs by one byte while keeping old signature | HMAC rejected |
| H16 | Different body, properly re-signed with same key | Fingerprint conflict `409` |

### 13.2. State Transitions and Concurrency

| Test | Setup | Expectation |
| --- | --- | --- |
| S01 | No record, valid authn/authz request | One `OWNER` reserves `PENDING` |
| S02 | `PENDING` exists, same fingerprint | `IN_PROGRESS`; no extra business execution |
| S03 | `PENDING` exists, different fingerprint | `409 CONFLICT` |
| S04 | `COMPLETED` exists, same fingerprint | Returns persisted status/body, no side effect |
| S05 | `COMPLETED` exists, different fingerprint | `409 CONFLICT` |
| S06 | `FAILED_FINAL` exists, same fingerprint | Returns cached final error per policy |
| S07 | 32 threads same scope/key/fingerprint | Exactly one reservation owner |
| S08 | 100 requests across multiple JVMs/gateways | At most one business owner/side effect |
| S09 | Store uses non-atomic check-then-insert | Negative test catches double execution |
| S10 | Unique constraint under race | One insert succeeds; losers handle conflict/record |
| S11 | Response lost after DB commit | Retry returns stored result |
| S12 | Crash before DB commit | Transaction rolls back; safe retry/recovery |
| S13 | Crash after provider success, before completion record | Reconcile; do not call provider again with a new key |
| S14 | `PENDING` past lease while worker still running | Do not auto-delete/re-run; use fencing/reconciliation |
| S15 | Stale worker calls `complete` after takeover | Token/version check rejects |
| S16 | Expired retention on final record | May allow reuse per policy; business uniqueness still protects |
| S17 | Idempotency DB/KV unavailable | Fail-closed, no side effect executed |
| S18 | Timeout on reserve, write outcome unknown | Do not assume "key wasn't written"; reconcile |
| S19 | Retry business result belonging to another tenant | Prevent cross-tenant cache leak |
| S20 | Reuse same key on same client for different operation | Separated by V1 operation namespace |

### 13.3. Retry, Security, Gateway, and Key Rotation

| Test | Scenario | Expectation |
| --- | --- | --- |
| I01 | Replay exact old request with old nonce | Replay rejected before idempotency |
| I02 | Retry with fresh nonce/timestamp/HMAC, same key/body | Authn passes; result replayed |
| I03 | Client generates new key for retry of same intent | Deduplication not guaranteed; SDK must keep old key |
| I04 | Request with revoked key while record is `COMPLETED` | Authn rejects; cached result not exposed |
| I05 | Authenticated principal lost permission to view payout | Authz rejects before cached response |
| I06 | Another client guesses the same key | Separate scope; cannot read another tenant's payout |
| I07 | Key rotation between attempts | Stable principal scope; no double payout |
| I08 | Gateway rewrites URI/query/body after signing | HMAC mismatch or proper verification/trusted representation |
| I09 | `X-Idempotency-Key` headers merged | Reject duplicates at ingress |
| I10 | HTTP/2 changes header name casing | Value and intent unaltered |
| I11 | Direct backend access bypassing HMAC gateway | Blocked or equivalently verified |
| I12 | Gateway auto-retries POST without preserving key | Test catches double processing |
| I13 | Idempotency response passes through shared HTTP cache | No tenant leak; proper cache policy |
| I14 | Retry with semantically same JSON but different whitespace | V1 conflict (exact-byte policy) |
| I15 | Retry same key/body with altered amount/destination | `409`, no side effect |
| I16 | Same business ID with **different idempotency key** | Business uniqueness/ledger must catch it |
| I17 | Authn passed, `403` authorization | Nonce still consumed; no business reservation |
| I18 | Provider processes two outbox messages for same intent | Provider key / unique reference prevents double charge |
| I19 | Network partition / multi-region concurrent reserve | At most one owner per consistency contract |
| I20 | Logs containing raw secret, signature, or sensitive response | Redaction/policy check catches it |

### 13.4. Property-Based and Fault Injection Checks

- For every retry of the same business intent, changing `timestamp`, `nonce`, and `keyId` (still same verified principal) **must not change the operation fingerprint**, while changing signed fields changes the HMAC tag (barring negligible collision probability).
- For the same scope/key within retention, a different fingerprint **never** yields ownership or returns another intent's response.
- For the same scope/key/fingerprint and a completed record, **no extra business side effect runs** at any concurrency level.
- For unauthenticated/unauthorized requests, idempotency storage never returns sensitive responses.
- For any concurrent reservation, the number of owners never exceeds **1**. Do not assert "every request succeeds," because concurrent contenders will receive `PENDING` or replay.
- On storage errors / unknown write outcomes, the service never fails open; on external provider timeouts, recovery never issues a new transaction without reconciling first.
- On every retry response, the signed fresh nonce must pass HMAC/freshness; never reuse an old nonce to "fetch a cached result."

## 14. Real-World Scenarios and Analysis

### A. Payment Committed, Response Lost

Client sees a timeout creating a payout. Server committed and saved the `COMPLETED` idempotency record. Client retries with a fresh nonce and fresh HMAC, keeping key/payload.

**Analysis:** HMAC/replay checks pass for the new attempt; idempotency scope + fingerprint match, so the persisted result is returned **without debiting again**. This is the primary benefit of an idempotency key.

### B. Reusing the Old Nonce Because an Idempotency Key Exists

The SDK assumes "since we have an idempotency key, resending the exact request is safe." It resends the same HMAC, timestamp, and nonce.

**Analysis:** Anti-replay must reject, because a nonce is single-use. You must generate a fresh timestamp/nonce and re-sign. The idempotency key **stays unchanged** because the business intent did not change.

### C. Same Idempotency Key, New Amount

Client initially sends `amount=175000`; next, keeps the key, changes to `amount=999000`, and re-signs a valid HMAC.

**Analysis:** Authn may pass, yet the stable operation fingerprint differs. The service must return **409 conflict**, neither executing the new amount nor overwriting the old record.

### D. Two Gateways Both Create a Payout

Two concurrent requests with the same key and fingerprint hit Gateway A and Gateway B. Each instance uses a local `ConcurrentHashMap` and both see the key absent.

**Analysis:** Local test passes do not guarantee distributed atomic reservation. You need unique constraints / conditional puts in a shared store and transactions protecting side effects. Across regions, design explicit ownership/sharding or sufficiently strong consistency.

### E. Worker Crashes After Calling the Payment Provider

Worker reserves `PENDING`, provider creates the payout, worker crashes before writing `COMPLETED`. Another worker takes over and calls the provider again with a different key.

**Analysis:** Can create duplicate payouts. Recovery must check the provider reference and use a **stable provider idempotency identifier**, transactional outbox/reconciliation, and fencing. An idempotency row alone does not resolve uncertain external outcomes.

### F. Key Rotation Turns a Retry into a New Transaction

Initial request used `key-2026-a`, retry used `key-2026-b`, both belonging to `merchant-42`. The store scopes idempotency by `(clientId,keyId,idempotencyKey)` and creates two records.

**Analysis:** When policy defines one intent across the client, **key ID must not be in the idempotency scope**. It serves secret verification, while the business namespace uses verified principal + operation + key.

### G. User Lost Permission Despite a Cached Success

A principal previously had permission to create payouts, and the scope was later revoked. The client sends a valid retry with the same idempotency key and an HMAC from a still-active key.

**Analysis:** Before returning a cached response, apply **current authorization and result-read policies**. Idempotency must not bypass permissions or leak old data.

### H. Clients Use the Same Key Across Two Tenants

Two merchants both generate `pay-2026-701`. The store uses a global idempotency key alone; tenant B's request collides with tenant A's key.

**Analysis:** Wrong namespace. Scope must include environment and **verified principal/tenant** to avoid cross-tenant collisions/DoS and cached response leakage.

### I. Idempotency TTL Equals Nonce TTL

Nonce records last a few minutes; idempotency records are also purged after a few minutes. A client retries an hour later even though the first payout succeeded, and creates a new payout.

**Analysis:** The two TTLs serve different goals. Idempotency retention must fit the retry/business horizon, backed by unique business references even after expiration. Never default idempotency TTL to the nonce TTL.

### J. Semantically Identical JSON Produces a Different Fingerprint

The client retries with the same amount/destination, but serialization changed JSON property order. New HMAC is valid, nonce is fresh, idempotency key is kept.

**Analysis:** V1 uses **exact body bytes**, so the fingerprint differs and returns conflict. To accept semantic equivalence, design a versioned business projection / canonical JSON contract, verify duplicate keys/number precision, and ensure cross-SDK compatibility.

## 15. Idempotency Key Design and Acceptance Checklist

- [ ] API clearly publishes which operations require an idempotency key, header name, schema, scope, and retention.
- [ ] Client creates a stable key **per business intent** with sufficient uniqueness/entropy, persisted across network retries and process restarts.
- [ ] `X-Idempotency-Key` has exact cardinality of one, valid ASCII/schema value, unaltered by gateway/header coalescing.
- [ ] Key is included in **canonical HMAC signed headers**; altering the key without re-signing causes an HMAC mismatch.
- [ ] Client **rotates timestamp, nonce, and HMAC** on every attempt; never reuses old nonces just because the idempotency key stays fixed.
- [ ] Credential lookup uses environment/client/key ID, checks owner/algorithm/active/revocation; never trusts self-declared IDs as principals.
- [ ] Server establishes verified principal only after HMAC/freshness/atomic nonce claim; never fails open on storage errors.
- [ ] **Action/resource authorization** runs before idempotency cache lookup and before returning persisted results.
- [ ] Idempotency scope uses **environment + verified principal + operation + key**; never conflated with rotating key IDs.
- [ ] Stable operation fingerprint covers **all business effects**, excluding attempt nonce/timestamp/signature/key ID.
- [ ] Exact body byte policy or explicit semantic canonicalization is chosen, versioned, and tested against JSON ambiguities.
- [ ] `PENDING` is atomically reserved via shared store / unique constraint; only one owner executes side effects.
- [ ] Same key / different fingerprint = **409 conflict**; same key / pending does not re-run; completed returns stored result.
- [ ] Business write and idempotency completion share a **database transaction** when possible; responses are sent after commit.
- [ ] With external providers: outbox, stable provider idempotency reference, fencing, and reconciliation on unknown outcomes.
- [ ] Never auto-delete/take over `PENDING` before worker reconciliation; never unconditionally cache transient errors as final failures.
- [ ] Retention matches retry/business horizon; idempotency TTL **differs** from nonce TTL, with an explicit post-expiration policy.
- [ ] Business uniqueness / idempotent domain commands continue protecting when clients send different keys or retention expires.
- [ ] Tested with 2–100 concurrent requests across replicas/regions, failovers, network partitions, lost responses, and provider timeouts.
- [ ] Tested golden canonical/HMAC/fingerprint vectors, re-signing with fresh nonces, conflicts on changed amount/destination, and key rotation.
- [ ] Gateway/proxy/HTTP2/3, direct-backend bypass prevention, and principal propagation preserve exact requests/tenants.
- [ ] Never log shared secrets, full signatures, or sensitive cached responses; metrics/redaction/rate limiting enforced per policy.
- [ ] Never claim end-to-end exactly-once solely from an idempotency table; publish guarantee boundaries and recovery procedures.
- [ ] Release only when **authentication, authorization, idempotency decisions, and business side effects** are all verified together.

**Conclusion:** An *idempotency key* identifies **one stable business intent across multiple HTTP attempts**. On retry, the client must re-sign with a **fresh nonce, timestamp, and HMAC** while keeping the **idempotency key and business content** unchanged. The server authenticates/authorizes every attempt, compares the operation fingerprint inside the verified principal's namespace, and atomically reserves or returns the stored result. Combining transactions, outbox/reconciliation, key rotation, and anti-replay allows the system to avoid duplicate transaction execution within published boundaries.
