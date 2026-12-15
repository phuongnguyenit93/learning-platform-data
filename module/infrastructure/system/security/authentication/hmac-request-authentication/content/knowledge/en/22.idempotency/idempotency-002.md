# Request Identifiers in Idempotency and HMAC HTTP Request Authentication

> **Chapter:** Idempotency  
> **Topic:** Request identifier  
> **Module:** `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` — Designing HTTP request authentication using HMAC with a shared secret and a canonical request protecting method, URI, headers, or raw body per contract; preventing replay with timestamp/nonce, managing key rotation, testing proxies/gateways, and distinguishing authentication from authorization.

## 1. What Is a Request Identifier, and Which Identifiers Must Be Distinguished?

In HTTP, a **request identifier** can refer to a code for correlating logs, an identifier distinguishing individual HTTP requests, or an identifier used to recognize **the same business operation** when a client retries. Without clearly defining each identifier's scope, an idempotency mechanism may either wrongly block valid requests or allow duplicate charges/orders.

Example: a client sends a request to create a payment, but loses connectivity before receiving the response.

~~~text
Attempt 1:
  POST /v1/payments
  X-Request-Id: request-A
  X-Idempotency-Key: payment-123
  X-Nonce: nonce-A
  X-Timestamp: t1
  X-Signature: HMAC(K, canonical-request-A)

Server created the payment, but the response was lost.

Attempt 2 (valid retry):
  POST /v1/payments
  X-Request-Id: request-B
  X-Idempotency-Key: payment-123
  X-Nonce: nonce-B
  X-Timestamp: t2
  X-Signature: HMAC(K, canonical-request-B)
~~~

Attempt 2 is **a new HTTP attempt**, yet **the same business operation**. The client must not replay request A verbatim because nonce A has already been consumed by the server and the anti-replay mechanism must reject it. Instead, it generates a fresh timestamp/nonce, **re-signs the HMAC**, and **keeps the idempotency identifier unchanged** so the server knows this is a retry of the same intent.

In this lesson's illustrative contract:

- **`X-Request-Id`:** identifier for **each individual HTTP attempt** for correlation, tracing, and logs; **changes on retry**.
- **`X-Idempotency-Key`:** identifier for **one logical business operation**; **kept unchanged when retrying the exact same operation**.
- **`X-Nonce`:** single-use CSPRNG value **for each authenticated request**, always replaced on re-signing.
- **`X-Timestamp`:** Unix epoch seconds timestamp of the **current attempt being sent**, signed and checked for freshness.
- **`X-Signature`:** HMAC-SHA-256 recomputed over the canonical request of the **current attempt**.

This is an **illustrative convention for the lesson**, not a mandatory naming or semantic rule for all HTTP APIs. Many systems use `X-Request-Id` solely for correlation; **never assume sending `X-Request-Id` causes the server to automatically deduplicate business operations**. Another API might choose the request ID itself as the idempotency key; in that case, it must specify that the ID remains stable **per logical operation** rather than per attempt.

### 1.1. A Comparison Table to Avoid Confusion

| Identifier | When generated? | Retrying same operation | Purpose | Should it be HMAC-signed? |
|---|---|---|---|---|
| **Attempt request ID** | Every HTTP transmission | **Changes** | Correlation/tracing | **Yes** if trusted for auditing/tracing or preventing metadata tampering |
| **Idempotency identifier** | When a logical operation begins | **Kept** | Coalesce retries onto one business outcome | **Must be protected** if it affects processing |
| **Nonce** | Every request needing authentication | **Changes** | Block replay of a signed request | **Yes**, as a signed field |
| **Timestamp** | When signing an attempt | **Refreshed** | Bound request age | **Yes** |
| **Key ID** | From an active credential | May change on rotation | Select the right shared secret | **Yes**, and verify ownership |
| **Server-generated operation ID** | When server creates resource | Retained across lifecycle | Identify resource/business transaction | May appear in response; does not replace idempotency key |

**Key principle:** *An HTTP retry is not necessarily a new action, and a new action does not share the same request ID.*

### 1.2. Learning Objectives

After this lesson, learners can:

1. Distinguish request attempt ID, idempotency key, nonce, timestamp, signature, and server resource ID.
2. Specify clearly that an idempotency identifier is stable **within a logical operation** while per-attempt identifiers change across HTTP attempts.
3. Include attempt ID and idempotency key in the canonical request so HMAC binds behavior-affecting metadata accurately.
4. Design the idempotency lookup key based on **audience, authenticated client ID, and idempotency key**, rather than IP or key ID.
5. Detect **reuse of an idempotency key for a different payload/target** using an operation fingerprint.
6. Organize atomic reservation and states `IN_PROGRESS`, `COMPLETED`, `CONFLICT`, and `IN_DOUBT`.
7. Design retries with fresh timestamp/nonce/HMAC, keeping the idempotency key, avoiding races and duplicate side effects.
8. Write a Java 17 example with tests for concurrency, key rotation, replay, authentication, and authorization.
9. Explain why an in-memory idempotency cache **does not guarantee exactly-once** and when database transactions/outbox are required.
10. Test gateways/proxies, timeouts, multi-region setups, TTLs, and secure response caching.

## 2. Idempotency Is Not the Same as Anti-Replay Nonces

HTTP request authentication and business idempotency protect **two distinct layers**:

~~~mermaid
flowchart TD
    A["Client creates logical operation and idempotency key I"] --> B["Attempt 1: nonce N1, timestamp T1, requestId R1"]
    B --> C["Sign HMAC and send"]
    C --> D["Server: verify MAC and reserve N1"]
    D --> E["Create payment, store operation result for I"]
    E --> F["Response lost on network"]
    F --> G["Client retries I with nonce N2, timestamp T2, requestId R2"]
    G --> H["Sign new HMAC"]
    H --> J["Server: verify MAC and reserve N2"]
    J --> K["Idempotency store finds I already completed"]
    K --> L["Return recorded result; DO NOT create a second payment"]
~~~

If the client **resends the exact same request** with the old nonce N1 and old signature, the receiver must reject it at **anti-replay**, rather than silently treating it as a new HTTP attempt. If the client **re-signs with nonce N2**, anti-replay passes for the new request, and the **idempotency layer** must prevent duplicate side effects.

| Case | HMAC | Nonce | Idempotency | Desired outcome |
|---|---|---|---|---|
| First request, valid | Valid | Fresh | Operation key absent | Execute once and record result |
| Exact copy of first request | Still valid | **Already used** | Old key exists | Reject replay at anti-replay |
| Retry with fresh nonce, same key/body | Valid with new MAC | Fresh | Operation `COMPLETED` | Return recorded result, do not re-execute |
| Retry with fresh nonce, same key, different body | Valid with new MAC | Fresh | **Different fingerprint** | Reject `CONFLICT`, do not execute |
| New action reusing old key | HMAC may be valid | Fresh | Key already exists | Conflict; client must supply a new key for a new intent |
| Two concurrent attempts with same key/body | Each MAC valid | Two fresh nonces | No result yet or running | Only one executes business logic; other gets `IN_PROGRESS` or result |

**Do not choose between nonces and idempotency.** For state-changing POSTs, you typically need **both**: nonces to block replay of a signed request, and idempotency keys to coalesce **fresh attempts carrying the same intent**.

## 3. A Good Request Identifier Must Have Clear Scope and Lifecycle

### 3.1. Generating IDs with a Suitable Random Source

The client can generate **128 CSPRNG bits** and encode them as unpadded Base64URL:

~~~java
SecureRandom secureRandom = new SecureRandom();
byte[] random = new byte[16];
secureRandom.nextBytes(random);
String id = Base64.getUrlEncoder()
        .withoutPadding().encodeToString(random);
// 16 bytes -> 22 unpadded Base64URL characters.
~~~

Use the same generation style for `X-Request-Id` and `X-Idempotency-Key`, **but create and retain them with different lifecycles**:

~~~text
Start "create payment" operation:
  I = newSecureRandomIdentifier()       // Created ONCE only.

Attempt 1:
  R1 = newSecureRandomIdentifier()      // Every transmission.
  N1 = newSecureRandomNonce()
  T1 = server-compatible Unix seconds

Attempt 2 (retry):
  R2 = newSecureRandomIdentifier()      // R2 != R1.
  N2 = newSecureRandomNonce()           // N2 != N1.
  T2 = time at re-signing.
  Keep I unchanged.
~~~

Do not use the current timestamp as an **idempotency key**: two transactions in the same millisecond can accidentally collide; likewise do not use a RAM-only counter if multiple instances generate IDs independently without coordination. UUID v4 or UUID v7 can be used when the API supports that syntax, provided **the format is standardized** and UUID v7 is not assumed to carry 128 bits of pure entropy.

### 3.2. What Can a Request Identifier Be?

| ID Type | Uniqueness scope | Stability | Suitable for idempotency? |
|---|---|---|---|
| Trace/span ID | Per trace/span | May change on retry/span split | Only if specified by contract; not by default |
| HTTP attempt ID | Per HTTP transmission | **Unstable** across retries | **No** as a logical operation key |
| Logical operation ID | One create/modify resource intent | **Stable** across retries | **Yes** |
| Resource ID | Server-created resource | After creation | Useful for PUT/lookup, not always available before POST |
| HMAC signature | Depends on timestamp/nonce/body/key | Changes per attempt | **No** |
| Timestamp | Multiple requests can share a second | Not distinct | **No** |
| Nonce | Per signed request | Changes per attempt | **No** |

Request identifiers used for **correlation** carry no intrinsic security value. Do not put PII (card numbers, emails, phone numbers), secrets, or access tokens into headers just to distinguish requests. IDs can appear in logs and monitoring channels; **they are not credentials**.

### 3.3. Uniqueness Depends on Namespace

An idempotency key could collide by coincidence between two clients. The scope chosen in this lesson:

~~~text
IdempotencyScope = (
    audience,                 // orders-api-production
    authenticatedClientId,    // merchant-a
    idempotencyKey            // stable value per operation
)
~~~

The same `idempotencyKey = I` from merchant A and merchant B can point to two separate operations **if both clients authenticate with their own keys**. Do not use an unverified `X-Client-Id` to form the scope. To prevent cross-tenant poisoning, take `authenticatedClientId` from the **trusted key/principal record after HMAC verification**.

**Exclude `keyId` from the scope** if retries must still recognize the same operation when the client rotates from an old `VERIFY_ONLY` key to a new `ACTIVE` key. Key ID is a credential selector, not a business principal.

### 3.4. Why Not Scope Idempotency by URL or Timestamp?

If you include the timestamp or request attempt ID in the store key, **every retry creates a new scope**, and deduplication never happens:

~~~text
WRONG:
 (client, idempotencyKey, nonce)
 (client, idempotencyKey, timestamp)
 (client, idempotencyKey, requestId)
~~~

If you put the endpoint/method in the **scope** without an explicit contract, the same idempotency key could be reused to create two operations across two endpoints. In this lesson's contract, **scoping is by client/audience**, while method, raw target, Content-Type, and body go into the **intent-checking fingerprint**; reusing a key for a different request produces `CONFLICT`.

Another API may formally scope keys per endpoint, but must document why, and splitting scopes must not accidentally allow the same logical operation to execute twice.

## 4. Building an Operation Fingerprint to Detect Improper Key Reuse

An idempotency store cannot merely check `key seen` and return any old response. If a client accidentally uses the same key `I` to send:

~~~http
POST /v1/payments?mode=commit
X-Idempotency-Key: I

{"amount":150000,"currency":"VND"}
~~~

and later sends:

~~~http
POST /v1/payments?mode=commit
X-Idempotency-Key: I

{"amount":900000,"currency":"VND"}
~~~

then **returning the first transaction's result to the second call** would cause dangerous confusion. The server must verify that **the same key truly corresponds to the same operation**, by storing an **operation fingerprint**.

### 4.1. Illustrative Contract Fingerprint

In this lesson:

~~~text
businessRequestFingerprint = SHA-256(
    "idempotency-fingerprint-v1" + LF
    + method + LF
    + rawTarget + LF
    + canonicalContentType + LF
    + SHA-256(rawRequestBodyBytes).lowercaseHex
)
~~~

Fields are joined with LF, no trailing LF, UTF-8 encoded. Method/target/Content-Type/body bytes must be interpreted identically by the verifier and business handler. The example target only accepts `/v1/payments?mode=commit`. Any change to raw body bytes (even JSON whitespace) **produces a new fingerprint** under this lesson's contract. An API wishing to treat two JSON serializations as equivalent must define **canonical JSON** and explicit parser semantics; do not parse/re-serialize the body arbitrarily and assume equivalence.

**Exclude** the following fields from the fingerprint:

- Timestamp (`X-Timestamp`): retries are created at a new time.
- Nonce (`X-Nonce`): retries must use a fresh nonce.
- Attempt request ID (`X-Request-Id`): must differ per attempt.
- Key ID (`X-Key-Id`): client may rotate keys.
- HMAC signature (`X-Signature`): changes with all of the above.

The idempotency key is **already in the scope**, so it does not need to be repeated in the fingerprint. Audience/client are also in the scope; you may add a domain separator and other business fields to the fingerprint if needed.

### 4.2. Lookup Outcomes by Scope and Fingerprint

| Condition | Outcome |
|---|---|
| No record in scope | **Reserve** and execute one operation |
| Record in scope, **different** fingerprint | **`CONFLICT`**; do not execute operation |
| Record in scope, same fingerprint, processing | **`IN_PROGRESS`**; do not run duplicate |
| Record in scope, same fingerprint, completed | **`REPLAYED_RESULT`**; return stored result |
| Record in scope, outcome unknown due to crash/timeout | **`IN_DOUBT`**; do not automatically re-run if it could create a duplicate |
| Key past retention | May no longer deduplicate | Needs a TTL contract and domain constraints to prevent late duplicates |

The fingerprint here is not a keyed MAC replacing HMAC. It is an **intent identifier** computed over an HMAC-verified message to prevent key reuse with a different payload.

### 4.3. When to Compare Raw Payload vs. Semantics?

There are three common designs:

1. **Exact bytes fingerprint:** simple, deterministic, suited when retrying clients can resend the **exact same raw body**.
2. **Canonical media fingerprint:** parse JSON and canonically serialize per an **explicit specification**, useful when two SDKs serialize the same semantic operation differently. Must handle duplicate keys, numbers, Unicode, content encoding, and parser mismatches.
3. **Domain fingerprint:** extract transaction ID, resource, amount, currency, and schema-validated business parameters, then serialize canonically. Must avoid omitting any field that alters side effects.

This lesson uses option 1 to minimize ambiguity. For production systems handling canonical JSON or domain semantics, version the fingerprint and test cross-language implementations independently.

## 5. Binding Request Identifiers into the Canonical HMAC Request

If the server relies on `X-Idempotency-Key` to decide whether to create a resource or return a cached result, an attacker must not be able to swap the key while keeping the signature valid. Likewise, if `X-Request-Id` is used for formal auditing, bind it into the signed data.

The illustrative contract `hmac-idempotency-v1` has **12 lines**:

| Line | Value | Rule |
|---|---|---|
| 1 | Version | `hmac-idempotency-v1` |
| 2 | Audience | Literal `payments-api-production` |
| 3 | Method | `POST` from the actual request |
| 4 | Raw target | `/v1/payments?mode=commit` at the trust boundary |
| 5 | Content-Type | `application/json`, lowercase/trimmed per contract |
| 6 | Client ID | `X-Client-Id`, signed and verified for key ownership |
| 7 | Key ID | `X-Key-Id`, signed and used for record lookup |
| 8 | Timestamp | `X-Timestamp` canonical Unix epoch seconds |
| 9 | Nonce | `X-Nonce`, 16 bytes unpadded Base64URL |
| 10 | Request ID | `X-Request-Id`, identifies the **attempt** |
| 11 | Idempotency key | `X-Idempotency-Key`, identifies the **logical operation** |
| 12 | Body digest | Lowercase hex SHA-256 of the exact raw body bytes |

Lines are joined with **LF** (`\n`), **no trailing LF**, and UTF-8 encoded. HMAC-SHA-256 uses the secret of the exact `(clientId, keyId, audience)`; the full 32-byte tag is encoded as unpadded Base64URL (43 characters) in `X-Signature`. The signature itself is excluded from canonical text to avoid self-reference.

### 5.1. Example of Two Attempts

**First attempt:**

~~~http
POST /v1/payments?mode=commit HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-17
X-Key-Id: key-old
X-Timestamp: 1795824000
X-Nonce: b75sZVQmhTBcfnX-bNbGqw
X-Request-Id: 4Zxnz10vMUWn4FxeNCPrcA
X-Idempotency-Key: kUaB3zx0jj3OjQKffqnoBQ
X-Signature: <43-char-base64url-tag>

{"orderId":"o-123","amount":150000}
~~~

Canonical text:

~~~text
hmac-idempotency-v1
payments-api-production
POST
/v1/payments?mode=commit
application/json
merchant-17
key-old
1795824000
b75sZVQmhTBcfnX-bNbGqw
4Zxnz10vMUWn4FxeNCPrcA
kUaB3zx0jj3OjQKffqnoBQ
<sha256-hex-of-raw-body>
~~~

The final digest line and header signature are **placeholders**; they must be computed from the real raw bytes. The Unix timestamp here only illustrates syntax and is not guaranteed to fall within the time window at any arbitrary runtime.

**Valid retry of the same operation:**

~~~text
X-Client-Id:       merchant-17           (unchanged)
X-Key-Id:          key-new               (may change due to rotation)
X-Timestamp:       t2                    (fresh, in seconds)
X-Nonce:           N2                    (fresh)
X-Request-Id:      R2                    (fresh)
X-Idempotency-Key: kUaB3zx0jj3OjQKffqnoBQ (KEPT unchanged)
Body:              same raw body bytes
Signature:         fresh HMAC over the retry canonical request
~~~

The first attempt's nonce and signature **must not be reused**. The idempotency key remains unchanged; scope and fingerprint are unchanged. Thus, the server can return the stored result without creating a second payment.

### 5.2. Accept Only One Occurrence of Each Signed Header

HTTP field names are case-insensitive. With these headers:

~~~http
X-Idempotency-Key: value-A
x-idempotency-key: value-B
~~~

these are **two occurrences of the same name**. This lesson's contract requires **rejecting**, not picking first/last, not comma-joining, and not arbitrarily trimming/converting characters before signing. Likewise, enforce uniqueness on `X-Nonce`, `X-Timestamp`, `X-Key-Id`, `X-Client-Id`, `X-Request-Id`, and `X-Signature`.

The illustrative request identifiers use **22-character unpadded Base64URL of 16 CSPRNG bytes** for both attempt ID and idempotency key. The contract disallows padding, plus signs, slashes, whitespace, Unicode, or percent-encoding in the header value. Clients from other APIs using UUIDs or arbitrary keys need an **explicit contract**, never silent conversion.

### 5.3. Audience and Authenticated Client Must Be Trusted

The server looks up the key record from a trusted store by `(clientId, keyId, audience)` and confirms owner and key state. After HMAC passes, use the **authenticated client ID from that record** to build the idempotency scope.

Do not rely on IP, an unverified `Host`, or an `X-Verified-Client` header self-asserted by an internet client. With key rotation, key ID must be signed, **but excluded from the idempotency scope** under this contract so retries under a new key still coalesce onto the same operation.

## 6. Idempotency States and Races Between Retries

A good idempotency service must handle **concurrent requests**, not just retries arriving after the first request finishes.

~~~mermaid
stateDiagram-v2
    [*] --> ABSENT
    ABSENT --> IN_PROGRESS: Atomic reserve(key, fingerprint)
    IN_PROGRESS --> COMPLETED: Business committed + result recorded
    IN_PROGRESS --> IN_DOUBT: Crash/timeout; outcome undetermined
    COMPLETED --> COMPLETED: Retry same fingerprint -> return saved result
    IN_PROGRESS --> IN_PROGRESS: Retry same fingerprint -> no duplicate execution
    IN_DOUBT --> IN_DOUBT: Retry -> reconcile before rerun
    COMPLETED --> [*]: Retention expired per policy
~~~

### 6.1. Atomic Reservation Is Mandatory

An incorrect flow:

~~~text
Request A: GET idempotencyKey -> absent
Request B: GET idempotencyKey -> absent
Request A: create payment #1
Request B: create payment #2
A, B: SET idempotencyKey -> result
~~~

Even with an idempotency key, **two side effects still happen** because check-then-act is non-atomic.

A safer flow:

~~~text
Request A:
    atomic INSERT scope+fingerprint, state=IN_PROGRESS -> wins
    execute business operation, record result

Request B:
    atomic INSERT scope+fingerprint -> key already exists
    compare fingerprint
    same fingerprint + IN_PROGRESS -> do not re-execute
    same fingerprint + COMPLETED   -> return saved result
    different fingerprint          -> CONFLICT
~~~

The insert-if-absent mechanism must work across **all verifier/backend nodes** that might handle the same authenticated client. A `ConcurrentHashMap.putIfAbsent` only guarantees atomicity **within one JVM**; production needs database unique constraints, transactions, or a reservation service with appropriate consistency.

### 6.2. Illustrative HTTP Response Statuses

| Operation condition | Illustrative response | Notes |
|---|---|---|
| First completion | `201 Created` and result body | Persist result before letting retries observe it |
| Retry same fingerprint, completed | `201 Created` + stored result; may include `Idempotency-Replayed: true` | Do not create a new operation |
| Same key, different fingerprint | `409 Conflict` | Do not return old result for a different request |
| Same key/body, operation still processing | `202 Accepted` with `Retry-After`, or `409` per contract | Do not re-run business logic |
| Unknown outcome due to failure before saving result | `202`/`503` per API with status needing reconciliation | Do not automatically spawn a duplicate |
| Invalid HMAC/timestamp/nonce | `401 Unauthorized` or appropriate auth error | Do not create an idempotency record |
| Authenticated, lacks resource permission | `403 Forbidden` | Never expose another tenant's private response to the caller |

The statuses/headers above are an **illustrative policy**, not a mandatory standard for every idempotency API. If the server stores responses for retries, it must explicitly specify handling for **4xx/5xx errors**, response headers, body, and API versions; never blindly cache all `500`s when it is unknown whether a side effect occurred.

### 6.3. Do Not Promise "Exactly Once" Merely Because of an Idempotency Key

The hardest part is the **boundary between saving the result and executing the side effect**:

~~~text
1. Store state=IN_PROGRESS
2. Debit/credit money in database
3. Server crashes before storing state=COMPLETED
4. Retry arrives with the same idempotency key
~~~

If the store merely sees `IN_PROGRESS` and "automatically retries" without checking the domain transaction, it can double-charge. In production:

- For side effects in the **same database**, write the business row and the idempotency record/result in the **same transaction**, combined with unique constraints, avoiding a crash window between the two writes.
- For outbound messages/events, consider a **transactional outbox** or command log committed together, with deduplicating/idempotent consumers.
- For PSPs/banks/external APIs, pass a **stable downstream idempotency identifier** if supported by the partner, and implement reconciliation when the outcome is unknown.
- When cross-system atomicity cannot be guaranteed, use `IN_DOUBT` + query/tracing/reconciliation; **never make absolute exactly-once claims**.

### 6.4. A New Request Can Have Identical Content Without Being the Same Operation

If a user genuinely wants to pay the same amount twice with the same body, **two distinct idempotency keys must be issued**. Idempotency is not a mechanism where "identical JSON is processed only once"; it is a promise **within the published client/key/retention scope** that the same ID for the same intent will not produce extra side effects.

## 7. Idempotency Record Lifetime Differs from Nonce TTL

Nonces prevent replay of a request within the timestamp window; for example:

~~~text
X-Timestamp: Unix epoch seconds
freshness window: ±300 seconds
nonce retention: >= 600 seconds + operational margin
example nonce TTL: 660 seconds
~~~

An idempotency key aims to **cover the window during which a client may retry a logical operation**. For example, an API may choose **24 hours** retention, though no single duration fits all businesses.

| Data | Required lifetime | Upon expiration |
|---|---|---|
| Nonce record | Covers the full timestamp acceptance interval | Replay is no longer caught via nonce; timestamp must already be invalid |
| Idempotency record/result | Covers retry policy/latency/reconciliation of operation | Late retries may create a new operation if no business uniqueness exists |
| Resource/business transaction | Per domain and archival regulations | Must never be deleted just because the idempotency TTL expired |
| HTTP attempt request ID | Per logging/tracing policy | Affects correlation only |
| Key record | Per rotation/revocation policy | Must obey key state, independent of idempotency retention |

**Do not reuse a 660-second nonce TTL for idempotency just because both are "dedup keys."** A response lost on the network minutes after transaction creation can cause a delayed client retry. Retention, storage, privacy, and cost must be documented openly.

### 7.1. Do Not Silently Reset Retention on Duplicates

Suppose an idempotency record expires 24 hours after the first attempt. If every retry extends the TTL by another 24 hours, a client could unintentionally keep the record alive forever, inflating storage. If it does not extend, the client must understand the deduplication guarantee window. **Pick one policy and document it**—for instance, retention measured from the **first accepted attempt**, rather than implicitly inferred from Redis TTL.

### 7.2. Sensitive Data in Cached Responses

An operation result can contain account numbers, emails, amounts, transaction IDs, and private info. The idempotency store must:

- Scope by principal/audience and bind key ownership.
- Check authorization **on every attempt** before returning a stored result, so recently revoked permissions do not allow reading old responses.
- Apply encryption at rest, access controls, and proper retention/deletion policies.
- Restrict logging of raw responses, request bodies, and shared secrets.
- Record only necessary headers and avoid blindly replaying contextual headers (such as stale trace IDs or inappropriate `Set-Cookie` headers).

You may store the **operation ID + status** and reconstruct the representation under current permissions instead of caching the entire raw response; what matters is **not re-executing the side effect** and never returning unauthorized data.


## 8. Java 17: Request Identifier, HMAC, and Per-Client Idempotency

The source below is a **standalone Java 17** program using JCA, `Clock.fixed`, `SecureRandom`, `ConcurrentHashMap`, and `CountDownLatch`. It demonstrates:

1. Generating `X-Request-Id`, `X-Idempotency-Key`, and nonce as 16 CSPRNG bytes in unpadded 22-char Base64URL.
2. Building a **12-line** canonical request and signing with HMAC-SHA-256.
3. Checking client/key ownership and key states (`ACTIVE`, `VERIFY_ONLY`, `REVOKED`), ±300s timestamp window, 32-byte Base64URL tag, and `MessageDigest.isEqual`.
4. Atomically reserving the nonce under `(audience, authenticated client, nonce)` **after a valid MAC**.
5. Checking authorization from server-sourced resource owner information **before creating an idempotency record**.
6. Creating scope `(audience, authenticated client, idempotency key)`, computing fingerprint from method/target/Content-Type/body without key ID, timestamp, nonce, or request ID.
7. Using `putIfAbsent` so one attempt executes business logic; others receive `IN_PROGRESS` or `REPLAYED` when the fingerprint matches.
8. When business logic throws an uncertain-outcome exception, keeping `IN_DOUBT` instead of automatically re-processing.
9. Testing same-client retry across key rotation, two clients sharing an idempotency key, payload conflict, forged MAC, nonce replay, and **12 concurrent threads**.

This is a **single-JVM learning model**. `ConcurrentHashMap` is not durable and not shared across replicas; the code cannot guarantee exactly-once across process crashes. Production needs transactions/outbox or equivalents as discussed in section 6.

### 8.1. Source Code `RequestIdentifierHmacDemo.java`

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class RequestIdentifierHmacDemo {
    private static final String VERSION = "hmac-idempotency-v1";
    private static final String AUDIENCE = "payments-api-production";
    private static final String ALGORITHM = "HmacSHA256";
    private static final long WINDOW_SECONDS = 300L;
    private static final long NONCE_TTL_SECONDS = 660L;

    private RequestIdentifierHmacDemo() {}

    public record Request(
            String method, String rawTarget, String contentType,
            String clientId, String keyId, String timestamp,
            String nonce, String requestId,
            String idempotencyKey, byte[] body) {
        public Request {
            if (body == null) {
                throw new IllegalArgumentException("Missing body");
            }
            body = body.clone();
        }
        @Override
        public byte[] body() {
            return body.clone();
        }
    }

    public enum KeyState { ACTIVE, VERIFY_ONLY, REVOKED }

    // Key record looked up by the server from a trusted store, not from the body.
    public record KeyRecord(
            String clientId, String keyId, String audience,
            KeyState state, long verifyOnlyUntilSeconds,
            byte[] secret) {
        public KeyRecord {
            if (secret == null || secret.length != 32) {
                throw new IllegalArgumentException(
                        "Demo requires 32-byte secret");
            }
            secret = secret.clone();
        }
        @Override
        public byte[] secret() {
            return secret.clone();
        }
    }

    public record NonceScope(
            String audience, String authenticatedClient,
            String nonce) {}

    public record OperationScope(
            String audience, String authenticatedClient,
            String idempotencyKey) {}

    public record Result(int status, String paymentId) {}

    public enum Decision {
        CREATED, REPLAYED, IN_PROGRESS, CONFLICT, IN_DOUBT,
        AUTHN_REJECTED, REPLAY_REJECTED, AUTHZ_DENIED
    }

    public record Outcome(Decision decision, Result result) {}

    private static final class OperationEntry {
        final String fingerprint;
        volatile Result completed;
        volatile boolean inDoubt;

        OperationEntry(String fingerprint) {
            this.fingerprint = fingerprint;
        }
    }

    // DEMO ONLY: local, in-memory, no persistence/TTL.
    public static final class IdempotencyStore {
        private final ConcurrentHashMap<OperationScope, OperationEntry>
                records = new ConcurrentHashMap<>();

        public Outcome runOnce(
                OperationScope scope, String fingerprint,
                Supplier<Result> businessAction) {
            OperationEntry proposal = new OperationEntry(fingerprint);
            OperationEntry existing =
                    records.putIfAbsent(scope, proposal);
            if (existing != null) {
                if (!existing.fingerprint.equals(fingerprint)) {
                    return new Outcome(Decision.CONFLICT, null);
                }
                if (existing.inDoubt) {
                    return new Outcome(Decision.IN_DOUBT, null);
                }
                if (existing.completed != null) {
                    return new Outcome(
                            Decision.REPLAYED, existing.completed);
                }
                return new Outcome(Decision.IN_PROGRESS, null);
            }
            try {
                // Only the request winning putIfAbsent runs the side effect.
                Result result = businessAction.get();
                proposal.completed = result; // volatile publish.
                return new Outcome(Decision.CREATED, result);
            } catch (RuntimeException uncertainOutcome) {
                // DO NOT remove entry and auto-retry: side effect may have occurred.
                proposal.inDoubt = true;
                return new Outcome(Decision.IN_DOUBT, null);
            }
        }
    }

    // Only safe within one JVM; production needs a shared atomic store.
    public static final class NonceStore {
        private final ConcurrentHashMap<NonceScope, Long> used =
                new ConcurrentHashMap<>();

        public boolean reserve(NonceScope scope, long now, long ttl) {
            final boolean[] first = {false};
            used.compute(scope, (key, expiration) -> {
                if (expiration != null && expiration > now) {
                    return expiration;
                }
                first[0] = true;
                return Math.addExact(now, ttl);
            });
            return first[0];
        }
    }

    public static String randomIdentifier(SecureRandom random) {
        byte[] bytes = new byte[16];
        random.nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(bytes);
    }

    // Nonce, request ID, and idempotency ID all use 16-byte random format.
    private static String canonicalIdentifier(String value) {
        if (value == null
                || !value.matches("[A-Za-z0-9_-]{22}")) {
            throw new IllegalArgumentException("Invalid identifier");
        }
        final byte[] bytes;
        try {
            bytes = Base64.getUrlDecoder().decode(value);
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("Invalid ID encoding", ex);
        }
        if (bytes.length != 16
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(bytes).equals(value)) {
            throw new IllegalArgumentException(
                    "Non-canonical identifier");
        }
        return value;
    }

    private static String ascii(String value, int max) {
        if (value == null || value.isEmpty()
                || value.length() > max
                || value.chars().anyMatch(c -> c < 0x21 || c > 0x7E)) {
            throw new IllegalArgumentException("Bad signed field");
        }
        return value;
    }

    private static String canonicalType(String contentType) {
        if (contentType == null || contentType.length() > 128
                || contentType.chars().anyMatch(
                        c -> (c < 0x20 && c != '\t') || c > 0x7E)) {
            throw new IllegalArgumentException("Bad Content-Type");
        }
        String type = contentType.trim().toLowerCase(Locale.ROOT);
        if (!"application/json".equals(type)) {
            throw new IllegalArgumentException("Only JSON supported");
        }
        return type;
    }

    private static long parseSeconds(String value) {
        if (value == null
                || !value.matches("[1-9][0-9]{0,18}")) {
            throw new IllegalArgumentException("Not epoch seconds");
        }
        try {
            return Long.parseLong(value);
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException("Time overflow", ex);
        }
    }

    private static boolean inTimeWindow(String value, long now) {
        try {
            long delta = Math.subtractExact(parseSeconds(value), now);
            return delta >= -WINDOW_SECONDS
                    && delta <= WINDOW_SECONDS;
        } catch (IllegalArgumentException | ArithmeticException ex) {
            return false;
        }
    }

    private static String sha256Hex(byte[] body)
            throws GeneralSecurityException {
        return HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));
    }

    public static byte[] canonicalBytes(Request r)
            throws GeneralSecurityException {
        if (r == null || !"POST".equals(r.method())) {
            throw new IllegalArgumentException("Only POST supported");
        }
        String target = ascii(r.rawTarget(), 2048);
        if (!"/v1/payments?mode=commit".equals(target)) {
            throw new IllegalArgumentException("Bad target");
        }
        String client = ascii(r.clientId(), 64);
        String keyId = ascii(r.keyId(), 64);
        if (!client.matches("[A-Za-z0-9_-]+")
                || !keyId.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException("Bad client/key ID");
        }
        String timestamp = ascii(r.timestamp(), 19);
        parseSeconds(timestamp);
        String nonce = canonicalIdentifier(r.nonce());
        String requestId = canonicalIdentifier(r.requestId());
        String idempotencyKey =
                canonicalIdentifier(r.idempotencyKey());

        byte[] rawBody = r.body();
        if (rawBody.length > 64 * 1024) {
            throw new IllegalArgumentException("Body too large");
        }
        String bodyHash = sha256Hex(rawBody);
        String canonical = String.join("\n",
                VERSION, AUDIENCE, r.method(), target,
                canonicalType(r.contentType()),
                client, keyId, timestamp, nonce,
                requestId, idempotencyKey, bodyHash);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmac(byte[] secret, byte[] input)
            throws GeneralSecurityException {
        if (secret == null || secret.length != 32) {
            throw new IllegalArgumentException("Bad HMAC secret");
        }
        Mac engine = Mac.getInstance(ALGORITHM);
        engine.init(new SecretKeySpec(secret, ALGORITHM));
        return engine.doFinal(input);
    }

    public static String sign(Request request, byte[] secret)
            throws GeneralSecurityException {
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(hmac(secret, canonicalBytes(request)));
    }

    public static byte[] decodeTagStrict(String signature) {
        if (signature == null
                || !signature.matches("[A-Za-z0-9_-]{43}")) {
            throw new IllegalArgumentException("Bad signature format");
        }
        final byte[] bytes;
        try {
            bytes = Base64.getUrlDecoder().decode(signature);
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("Bad Base64URL", ex);
        }
        if (bytes.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(bytes).equals(signature)) {
            throw new IllegalArgumentException(
                    "Non-canonical/truncated HMAC tag");
        }
        return bytes;
    }

    private static boolean keyCanVerify(
            Request request, KeyRecord key, long now) {
        if (request.clientId() == null || request.keyId() == null
                || !request.clientId().equals(key.clientId())
                || !request.keyId().equals(key.keyId())
                || !AUDIENCE.equals(key.audience())) {
            return false;
        }
        if (key.state() == KeyState.REVOKED) return false;
        return key.state() == KeyState.ACTIVE
                || (key.state() == KeyState.VERIFY_ONLY
                    && now <= key.verifyOnlyUntilSeconds());
    }

    private static boolean verifyMac(
            Request request, String signature, byte[] secret)
            throws GeneralSecurityException {
        final byte[] received;
        final byte[] expected;
        try {
            received = decodeTagStrict(signature);
            expected = hmac(secret, canonicalBytes(request));
        } catch (IllegalArgumentException invalid) {
            return false;
        }
        return MessageDigest.isEqual(expected, received);
    }

    // Business intent only; attempt-specific fields excluded from hash.
    public static String operationFingerprint(Request r)
            throws GeneralSecurityException {
        String bodyHash = sha256Hex(r.body());
        String text = String.join("\n",
                "idempotency-fingerprint-v1",
                r.method(), r.rawTarget(),
                canonicalType(r.contentType()), bodyHash);
        return sha256Hex(text.getBytes(StandardCharsets.UTF_8));
    }

    // HTTP adapter already rejected duplicate headers and extracted raw target/body.
    // resourceOwnerFromServer is the trusted owner from DB/domain layer,
    // NOT a header self-set by the HTTP client.
    public static Outcome handle(
            Request r, String signature, KeyRecord key,
            Clock clock, NonceStore nonceStore,
            IdempotencyStore idempotencyStore,
            String resourceOwnerFromServer,
            Supplier<Result> businessAction)
            throws GeneralSecurityException {
        if (r == null || key == null || clock == null
                || nonceStore == null || idempotencyStore == null) {
            return new Outcome(Decision.AUTHN_REJECTED, null);
        }
        long now = clock.instant().getEpochSecond();
        if (!inTimeWindow(r.timestamp(), now)
                || !keyCanVerify(r, key, now)
                || !verifyMac(r, signature, key.secret())) {
            return new Outcome(Decision.AUTHN_REJECTED, null);
        }

        // An attempt with an old nonce cannot pass anti-replay.
        NonceScope nonceScope = new NonceScope(
                key.audience(), key.clientId(), r.nonce());
        if (!nonceStore.reserve(
                nonceScope, now, NONCE_TTL_SECONDS)) {
            return new Outcome(Decision.REPLAY_REJECTED, null);
        }

        // Per-attempt authorization BEFORE idempotency lookup/result.
        if (!key.clientId().equals(resourceOwnerFromServer)) {
            return new Outcome(Decision.AUTHZ_DENIED, null);
        }

        OperationScope operationScope = new OperationScope(
                key.audience(), key.clientId(), r.idempotencyKey());
        return idempotencyStore.runOnce(
                operationScope, operationFingerprint(r), businessAction);
    }

    private static Request request(
            String client, String keyId, String time, String nonce,
            String requestId, String idempotencyKey, byte[] body) {
        return new Request(
                "POST", "/v1/payments?mode=commit",
                "application/json", client, keyId, time, nonce,
                requestId, idempotencyKey, body);
    }

    private static void require(boolean condition, String label) {
        if (!condition) throw new AssertionError(label);
    }

    private static void concurrencyTest(
            KeyRecord key, Clock clock, SecureRandom random)
            throws Exception {
        final int attempts = 12;
        byte[] body = "{\"amount\":150000}"
                .getBytes(StandardCharsets.UTF_8);
        String idempotencyKey = randomIdentifier(random);
        NonceStore nonceStore = new NonceStore();
        IdempotencyStore operationStore = new IdempotencyStore();
        AtomicInteger sideEffects = new AtomicInteger();
        ExecutorService executor =
                Executors.newFixedThreadPool(attempts);
        CountDownLatch ready = new CountDownLatch(attempts);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<Outcome>> results = new ArrayList<>();

        try {
            for (int i = 0; i < attempts; i++) {
                Request r = request(
                        key.clientId(), key.keyId(),
                        Long.toString(clock.instant().getEpochSecond()),
                        randomIdentifier(random), randomIdentifier(random),
                        idempotencyKey, body);
                String signature = sign(r, key.secret());
                results.add(executor.submit(() -> {
                    ready.countDown();
                    start.await();
                    return handle(r, signature, key, clock,
                            nonceStore, operationStore, key.clientId(),
                            () -> new Result(
                                    201, "payment-"
                                    + sideEffects.incrementAndGet()));
                }));
            }
            require(ready.await(10, TimeUnit.SECONDS),
                    "Threads must be ready");
            start.countDown();
            int created = 0;
            int reused = 0;
            for (Future<Outcome> future : results) {
                Decision kind = future.get().decision();
                if (kind == Decision.CREATED) created++;
                if (kind == Decision.REPLAYED
                        || kind == Decision.IN_PROGRESS) reused++;
            }
            require(created == 1, "Exactly one business execution");
            require(reused == attempts - 1,
                    "Every other attempt deduplicated");
            require(sideEffects.get() == 1,
                    "Business side effect must occur once");
        } finally {
            start.countDown();
            executor.shutdownNow();
        }
    }

    public static void main(String[] args) throws Exception {
        SecureRandom random = new SecureRandom();
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-28T00:00:00Z"),
                ZoneOffset.UTC);
        String time = Long.toString(
                clock.instant().getEpochSecond());

        byte[] oldSecret = new byte[32];
        byte[] newSecret = new byte[32];
        byte[] otherSecret = new byte[32];
        random.nextBytes(oldSecret);
        random.nextBytes(newSecret);
        random.nextBytes(otherSecret);

        KeyRecord oldKey = new KeyRecord(
                "merchant-a", "key-old", AUDIENCE,
                KeyState.VERIFY_ONLY,
                clock.instant().getEpochSecond() + 120L,
                oldSecret);
        KeyRecord newKey = new KeyRecord(
                "merchant-a", "key-new", AUDIENCE,
                KeyState.ACTIVE, 0L, newSecret);
        KeyRecord otherClientKey = new KeyRecord(
                "merchant-b", "key-b", AUDIENCE,
                KeyState.ACTIVE, 0L, otherSecret);

        byte[] body = "{\"amount\":150000}"
                .getBytes(StandardCharsets.UTF_8);
        byte[] changedBody = "{\"amount\":900000}"
                .getBytes(StandardCharsets.UTF_8);
        String operationId = randomIdentifier(random);
        AtomicInteger sideEffects = new AtomicInteger();
        NonceStore nonces = new NonceStore();
        IdempotencyStore operations = new IdempotencyStore();
        Supplier<Result> business = () ->
                new Result(201, "payment-"
                        + sideEffects.incrementAndGet());

        // First attempt: logical operation is created.
        Request first = request("merchant-a", "key-old", time,
                randomIdentifier(random), randomIdentifier(random),
                operationId, body);
        String firstSignature = sign(first, oldSecret);
        Outcome initial = handle(
                first, firstSignature, oldKey, clock, nonces,
                operations, "merchant-a", business);
        require(initial.decision() == Decision.CREATED,
                "First attempt creates payment");

        // Exact HTTP replay: same nonce is rejected by anti-replay.
        require(handle(first, firstSignature, oldKey,
                clock, nonces, operations, "merchant-a", business)
                .decision() == Decision.REPLAY_REJECTED,
                "Exact replay blocked by nonce");

        // Same logical operation but fresh attempt, new key during rotation.
        Request retry = request("merchant-a", "key-new", time,
                randomIdentifier(random), randomIdentifier(random),
                operationId, body);
        String retrySignature = sign(retry, newSecret);
        Outcome retried = handle(retry, retrySignature,
                newKey, clock, nonces, operations,
                "merchant-a", business);
        require(retried.decision() == Decision.REPLAYED,
                "New signed attempt returns old operation result");
        require(retried.result().equals(initial.result()),
                "Identical response for the logical operation");
        require(sideEffects.get() == 1,
                "Retry must not repeat the side effect");

        // Same idempotency ID but different intent: conflict.
        Request differentIntent = request(
                "merchant-a", "key-new", time,
                randomIdentifier(random), randomIdentifier(random),
                operationId, changedBody);
        require(handle(differentIntent, sign(differentIntent, newSecret),
                newKey, clock, nonces, operations,
                "merchant-a", business)
                .decision() == Decision.CONFLICT,
                "Same key with changed payload rejected");
        require(sideEffects.get() == 1, "Conflict did not write");

        // Same idempotency key from ANOTHER authenticated client:
        // independent namespace; no cross-tenant poisoning.
        Request clientB = request("merchant-b", "key-b", time,
                randomIdentifier(random), randomIdentifier(random),
                operationId, body);
        require(handle(clientB, sign(clientB, otherSecret),
                otherClientKey, clock, nonces, operations,
                "merchant-b", business)
                .decision() == Decision.CREATED,
                "Other client gets separate namespace");
        require(sideEffects.get() == 2, "Client B created own operation");

        // False HMAC must not reserve nonce OR idempotency key.
        String freshOperation = randomIdentifier(random);
        Request protectedRequest = request(
                "merchant-a", "key-new", time,
                randomIdentifier(random), randomIdentifier(random),
                freshOperation, body);
        String goodSignature = sign(protectedRequest, newSecret);
        byte[] changedTag = decodeTagStrict(goodSignature);
        changedTag[0] ^= 1;
        String forged = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(changedTag);
        require(handle(protectedRequest, forged, newKey, clock,
                nonces, operations, "merchant-a", business)
                .decision() == Decision.AUTHN_REJECTED,
                "Forged MAC rejected before either store");
        require(handle(protectedRequest, goodSignature, newKey,
                clock, nonces, operations, "merchant-a", business)
                .decision() == Decision.CREATED,
                "Real request not poisoned by forged signature");
        require(sideEffects.get() == 3, "Protected operation executed once");

        // Valid MAC but forbidden resource: no idempotency result stored.
        Request unauthorized = request(
                "merchant-a", "key-new", time,
                randomIdentifier(random), randomIdentifier(random),
                randomIdentifier(random), body);
        require(handle(unauthorized, sign(unauthorized, newSecret),
                newKey, clock, nonces, operations,
                "merchant-b", business)
                .decision() == Decision.AUTHZ_DENIED,
                "Authenticated does not imply authorized");

        // A new request ID is signed, not included in fingerprint.
        Request attemptIdTampered = request(
                retry.clientId(), retry.keyId(), retry.timestamp(),
                retry.nonce(), randomIdentifier(random),
                retry.idempotencyKey(), retry.body());
        require(!verifyMac(
                attemptIdTampered, retrySignature, newSecret),
                "Attempt ID must be cryptographically bound");
        require(operationFingerprint(first).equals(
                operationFingerprint(retry)),
                "Different nonce/requestId/keyId cannot change intent");

        // A fully signed request with a new timestamp but same
        // idempotency key also maps to the same operation.
        Request timeChanged = request(
                retry.clientId(), retry.keyId(),
                Long.toString(clock.instant().getEpochSecond() + 1),
                randomIdentifier(random), randomIdentifier(random),
                retry.idempotencyKey(), retry.body());
        require(handle(timeChanged, sign(timeChanged, newSecret),
                newKey, clock, nonces, operations,
                "merchant-a", business)
                .decision() == Decision.REPLAYED,
                "Timestamp is per-attempt, not operation identity");

        // Key is revoked even if its secret can compute the same MAC.
        KeyRecord revoked = new KeyRecord(
                "merchant-a", "key-new", AUDIENCE,
                KeyState.REVOKED, 0L, newSecret);
        Request withRevokedKey = request(
                "merchant-a", "key-new", time,
                randomIdentifier(random), randomIdentifier(random),
                randomIdentifier(random), body);
        require(handle(withRevokedKey, sign(withRevokedKey, newSecret),
                revoked, clock, nonces, operations,
                "merchant-a", business)
                .decision() == Decision.AUTHN_REJECTED,
                "Revoked key cannot authenticate");

        concurrencyTest(newKey, clock, random);
        System.out.println("PASS request identifier/idempotency HMAC tests");
    }
}
~~~

### 8.2. Compile and Run

Save the Java block as `RequestIdentifierHmacDemo.java`. Use JDK 17 or newer:

~~~bash
javac RequestIdentifierHmacDemo.java
java RequestIdentifierHmacDemo
~~~

Expected output:

~~~text
PASS request identifier/idempotency HMAC tests
~~~

### 8.3. What Do the Tests Prove?

| Test | Observation |
|---|---|
| Merchant A first attempt with old key | Creates exactly one payment and records operation result |
| Exact attempt replay | Nonce store rejects, **not** treated as a fresh retry |
| Merchant A retry via new key | New HMAC valid; idempotency store returns old result |
| Keep idempotency key, change body | **`CONFLICT`**, does not create a second payment |
| Merchant B uses the same idempotency key | Creates a separate operation because authenticated client differs |
| Attacker sends forged MAC with nonce/idempotency key | No reservation, no poisoning |
| Real request arrives after forged MAC | Can still create the operation |
| Authenticated client lacks resource permission | **`AUTHZ_DENIED`**, no idempotency result created |
| Request ID altered after signing | HMAC no longer matches |
| Retry with fresh timestamp, fresh nonce, fresh request ID | Still recognized as the same logical operation |
| `REVOKED` key | Rejected even if the MAC computed with that secret matches |
| 12 attempts for same operation, each with distinct nonce | **Exactly one** side effect; remaining requests in-progress/replayed |

### 8.4. Production Implementation Limits and Responsibilities

- `IdempotencyStore` and `NonceStore` here live solely in the RAM of **one process**; restarts lose state, and multi-replica deployments do not share atomicity. Production must use a durable store/transaction with unique constraints and policy-compliant TTLs.
- `OperationEntry.completed` is an in-RAM `volatile Result`; it **cannot** commit atomically with a DB money-writing transaction. When the business action throws an exception, the demo keeps `IN_DOUBT`; resolving the outcome requires a reconciliation system rather than blind auto-retries.
- The code uses pre-constructed sample key records. A real application must look up `(clientId,keyId,audience)` and check state and deadlines from a server-controlled key store, protecting secrets and rotation.
- `resourceOwnerFromServer` illustrates authorization; in a real system, retrieve the owner from the resource DB/domain rather than from an HTTP client. Action/tenant policy checks may be more complex than string equality on owner.
- The HTTP adapter must preserve raw method/target/headers/body per the signing contract and reject duplicate signed headers. This code receives adapter-validated fields and does not by itself solve HTTP request smuggling, proxy rewrites, or decoded body transformations.
- The fingerprint compares **raw body bytes**, without JSON canonicalization. Two semantically equivalent JSON texts with differing whitespace will `CONFLICT` under this lesson's contract.
- The demo does not cache/serialize response headers, nor does it implement cleanup, expiry, rate limiting, tracing, error statuses, or encryption at rest. Those layers must be added per the production threat model.
- `MessageDigest.isEqual` is used only to compare HMAC tags; the entire HTTP pipeline must not be assumed constant-time.
- These tests do not replace **independent golden HMAC fixtures** and RFC 4231 vectors; signing and verifying with the same helper can share canonicalization bugs.


## 9. Mandatory Test Cases for Request Identifiers

A complete test suite must verify **two separate layers**: HTTP attempt authentication/anti-replay and business idempotency. Testing `requestId.equals(...)` alone is insufficient.

### 9.1. Matrix of IDs, Nonce, Timestamp, and Business Result

| Scenario | Request ID | Idempotency key | Nonce | HMAC | Result |
|---|---|---|---|---|---|
| First payment creation | R1 | I1 | N1 | Valid | `CREATED`, one side effect |
| Exact request resend | R1 | I1 | N1 | Still valid | **Replay rejected** |
| Retry same intent | R2 | I1 | N2 | Re-signed valid | `REPLAYED`, still one side effect |
| Retry using new key ID | R3 | I1 | N3 | Valid with new secret | `REPLAYED` if same principal |
| Retry same key, different payload | R4 | I1 | N4 | Valid | **`CONFLICT`** |
| New transaction, same body | R5 | I2 | N5 | Valid | New `CREATED` |
| Client B uses same I1 | RB1 | I1 | NB1 | Valid with B's secret | Separate `CREATED` for B |
| New attempt forgetting to change nonce | R6 | I1 | N1 | Re-signed HMAC | **Replay rejected** under nonce scope |
| Idempotency key altered after signing | R1 | I2 | N1 | Old tag kept | **MAC fail** |
| Request ID altered after signing | R2 | I1 | N2 | Old tag kept | **MAC fail** per contract |
| Fresh timestamp, same body | R7 | I1 | N7 | Valid new HMAC | `REPLAYED` if within retention |
| Client A lacks resource permission | R8 | I3 | N8 | Valid | **Authorization deny**, no result created |
| Revoked key | R9 | I4 | N9 | Old MAC computable | **Authentication reject** |
| Operation in progress | R10 | I5 | N10 | Valid | `IN_PROGRESS`, no duplicate write |
| Side effect outcome unknown | R11 | I5 | N11 | Valid | `IN_DOUBT`, no blind rerun |

The table uses R1, I1, N1 notation for readability; in real requests, they must have canonical representations matching the contract and use suitable generators. Every attempt after the first must undergo independent **freshness and authorization checks**, even when the operation has already completed.

### 9.2. Negative Tests on Header Formatting

| Header/input | Expectation |
|---|---|
| Missing `X-Idempotency-Key` when required by endpoint | Reject |
| Two `X-Idempotency-Key` headers | Reject; do not take first/last |
| `X-Idempotency-Key: A,B` | Reject; comma-lists invalid |
| Idempotency key coincidentally equal to a valid nonce | Must not error solely on coincidental match; **roles differ** |
| Idempotency key containing `/`, `+`, `=` | Reject, because example uses unpadded Base64URL |
| Key containing percent escapes `%2F` in header | Reject; do not auto URL-decode |
| Key containing spaces, newline, NUL | Reject |
| 22 chars in right alphabet but non-canonical pad bits | Reject via decode/encode round-trip |
| ID too short/too long | Reject |
| Invalid Base64URL length or truncated MAC signature | Reject |
| `X-Timestamp` in milliseconds when contract expects seconds | Fails freshness, even if tag is valid over that string |
| Duplicate `X-Request-Id` | Reject per signed-header policy |
| Missing nonce or reused nonce | Authentication reject |
| Different JSON/body raw bytes | Operation fingerprint changes and HMAC must be re-signed |

**Do not infer from format alone that an ID is truly random.** The server can verify byte length/canonical encoding and recorded uniqueness, while entropy must be guaranteed by the client library/generator.

### 9.3. Unit Tests for Fingerprint

For requests sharing `(audience, authenticatedClient, idempotencyKey)`:

~~~text
Request A:
  POST /v1/payments?mode=commit
  Content-Type: application/json
  body: {"amount":150000}
  timestamp=t1, nonce=n1, requestId=r1, keyId=k1

Request B:
  POST /v1/payments?mode=commit
  Content-Type: application/json
  body: {"amount":150000}
  timestamp=t2, nonce=n2, requestId=r2, keyId=k2

Request C:
  POST /v1/payments?mode=commit
  Content-Type: application/json
  body: {"amount":900000}
  timestamp=t3, nonce=n3, requestId=r3, keyId=k2
~~~

Per contract:

~~~text
fingerprint(A) == fingerprint(B)
fingerprint(A) != fingerprint(C)   (with overwhelming probability)
~~~

A, B, and C can all carry **their own valid HMACs**, since the real sender has the secret. Thus **a valid MAC does not eliminate the need to compare fingerprints**. HMAC answers "Was this request properly signed?"; fingerprint answers "Does this request carry the same intent as the prior operation key?".

If the server needs to check **different methods**, **different raw targets**, or different Content-Types, use a real route grammar/dispatcher rather than just two requests like the Java example. Any component affecting side effects must be signed and included in the fingerprint per contract.

### 9.4. Unit Tests for the State Machine

| Stored state | Incoming fingerprint | Expectation |
|---|---|---|
| Absent | F1 | Atomic reserve; only one winner |
| `IN_PROGRESS` | F1 | Do not re-execute; return in-progress |
| `IN_PROGRESS` | F2 | `CONFLICT` |
| `COMPLETED` | F1 | Return old result, do not call business logic |
| `COMPLETED` | F2 | `CONFLICT` |
| `IN_DOUBT` | F1 | Do not auto-rerun; reconciliation |
| `IN_DOUBT` | F2 | `CONFLICT` |
| Expired | F1 | Retention policy / business uniqueness decides; risk of duplicate |
| Authorization denied | F1 | Never return cached result without permission and do not create a new operation |

Verify the ordering **authorization before using a saved response**: a response containing financial data must never be returned to a principal that lost permission just because it guessed or knows the idempotency key.

### 9.5. Concurrency and Crash Fault Injection

Run at least the following scenarios:

1. **12–100 concurrent HTTP attempts**, each with its own request ID/nonce/HMAC but the same client/idempotency key/body; result at most **one** side effect.
2. Two different backend instances processing the same idempotency scope; database unique constraint / atomic reservation must elect one winner.
3. Retry arriving right as the winner commits but before the response is sent; retry must retrieve the committed result.
4. Process crash **before** business transaction: policy may allow operation to continue after recovery.
5. Process crash **after side effect commits but before idempotency result commits**: system must not automatically create a second transaction. This is the single most critical case motivating shared transactions/outbox.
6. Network timeout to PSP when PSP may have debited funds: mark `IN_DOUBT` and query/reconcile via downstream operation ID.
7. Idempotency store failover losing a newly created record; test durability and recovery.
8. Idempotency record TTL expires and a retry arrives afterward; clarify API guarantees and business uniqueness.
9. Client A sends idempotency key I and Client B sends I concurrently; namespaces must not collide.
10. During credential rotation: requests with old `VERIFY_ONLY` key and new `ACTIVE` key sharing the same idempotency key must coalesce per client, not create two operations.
11. Nonce store unavailable: if anti-replay is mandatory, **fail closed**, do not bypass to serve retries.
12. Concurrent duplicate **with different body**: one operation is created, the others get `CONFLICT`, rather than charging the later request.

### 9.6. Golden Fixtures and Cross-Language Testing

Golden fixtures should contain **independently computed** expected values:

~~~text
contractVersion=hmac-idempotency-v1
audience=payments-api-production
method=POST
rawTarget=/v1/payments?mode=commit
contentType=application/json
clientId=merchant-test
keyId=test-k1
timestamp=<canonical-Unix-epoch-seconds>
nonce=<canonical-22-char-Base64URL>
requestId=<canonical-22-char-Base64URL>
idempotencyKey=<canonical-22-char-Base64URL>
rawBodyBase64=<exact-raw-bytes>
secretHex=<test-only-32-byte-key>
expectedCanonicalRequest=<12-lines-LF-no-final-newline>
expectedHmacHex=<64-lowercase-hex>
expectedSignatureBase64Url=<43-chars-no-padding>
expectedBusinessFingerprint=<SHA256-of-versioned-method-target-type-body-hash>
~~~

Java, Go, Node.js, and Python SDKs must produce **the exact same canonical bytes, HMAC, Base64URL, and fingerprint** on the same fixture. Use **RFC 4231** test vectors to verify HMAC-SHA-256 independently; signing and verifying solely with the same helper lets matching bugs mask one another.

## 10. Gateways/Proxies and HTTP Request Identifiers

A gateway may add an `X-Request-Id` for tracing, but must not silently replace `X-Idempotency-Key` or signed metadata.

~~~mermaid
sequenceDiagram
    participant C as Client SDK
    participant G as API Gateway
    participant V as HMAC Verifier
    participant N as Nonce Store
    participant I as Idempotency Store
    participant B as Business/DB
    C->>C: Logical key I, attempt ID R1, nonce N1
    C->>G: POST + signed R1/I/N1
    G->>V: Preserved signed fields and raw content
    V->>V: Validate key state/time/HMAC
    V->>N: Reserve nonce N1 per authenticated client
    N-->>V: OK
    V->>V: Authorization
    V->>I: Atomic reserve I + fingerprint
    I-->>V: CREATED / REPLAYED / CONFLICT / IN_PROGRESS
    V->>B: Only winner runs side effect
    B-->>V: Committed result
    V-->>C: Response (may be lost on network)
    C->>C: Retry same I, create new R2/N2/timestamp/MAC
    C->>G: POST + signed R2/I/N2
    G->>V: Preserved signed fields
    V->>I: Lookup same client/I/fingerprint
    I-->>V: REPLAYED result
    V-->>C: Return old result, no duplicate write
~~~

### 10.1. Transformations to Test

| Gateway/framework behavior | Risk | Mitigation |
|---|---|---|
| Gateway generates a new `X-Request-Id` on a signed request | MAC fails if the field is in the canonical request | Client creates and signs it, or use a **separate proxy-only trace ID** without altering signed fields |
| Gateway strips or generates `X-Idempotency-Key` | Loss of business identity, risk of duplicates | Reject missing key; never generate a key on behalf of the client |
| Auto-retrying a POST while keeping old nonce/signature | Anti-replay must reject | Never auto-replay silently; SDK builds fresh attempt and re-signs |
| Proxy alters JSON whitespace/body | Raw-body fingerprint and MAC change | Verify before rewrite; preserve raw bytes per contract |
| Proxy reorders or decodes query params | Method/target semantics diverge | Fix canonical target; integration test |
| Two `X-Idempotency-Key` headers merged | First/last parser discrepancies | Reject duplicates at the edge |
| Proxy replaces `X-Key-Id` during rotation | Wrong lookup or HMAC mismatch | Only client selects credential, signed key ID |
| Gateway uses IP instead of authenticated client ID | Cross-client collisions or NAT-induced scope drift | Scope by principal after verification |
| Gateway caches before auth | Can bypass freshness/authorization | Never use cache to bypass verifier and policy |
| Gateway passes client-supplied `X-Verified-Client` | Principal spoofing and namespace confusion | Strip untrusted headers, authenticate internal channel |
| Two regions have eventually consistent idempotency DB | Both can reserve the same key | Use authoritative/strongly consistent reservation |
| Timeout between gateway and backend | Backend may have committed | Retry with same idempotency key; reconcile if unclear |

### 10.2. Client Retries Must Have Clear Responsibilities

A suitable retry policy might do:

~~~text
1. Generate idempotency key I before the first attempt.
2. Persist I in the logical operation's context.
3. Send attempt R1/N1/T1/HMAC1.
4. If a final result is received: finish.
5. On timeout or policy-retryable error:
   a. Wait backoff + jitter bounded by total time budget.
   b. Keep I and raw body/intent unchanged.
   c. Generate new attempt ID R2, nonce N2, timestamp T2.
   d. Recompute HMAC2 using the currently active key.
   e. Send retry.
6. If server reports IN_PROGRESS:
   honor Retry-After or poll per API; do not create a separate side effect.
7. If CONFLICT:
   Stop; key/intent reuse bug must be investigated.
8. If IN_DOUBT:
   Query reconciliation/status by operation ID;
   do not send a new payment with a different key to "work around" it.
~~~

Never retry **all HTTP 500s/timeouts indefinitely**: the first request may have already succeeded. Backoff, retry budgets, deadlines, and idempotency retention must fit the business and partner SLAs.

## 11. Authentication, Authorization, and ID Governance Responsibilities

### 11.1. Authentication Does Not Grant Permission Over a Payment

Merchant A signs a valid request:

~~~http
POST /v1/payments?mode=commit HTTP/1.1
X-Client-Id: merchant-a
X-Key-Id: key-a
X-Timestamp: <valid-seconds>
X-Nonce: <fresh-nonce>
X-Request-Id: <new-attempt-id>
X-Idempotency-Key: <stable-operation-id>
X-Signature: <valid-hmac>
~~~

Yet the body requests paying from an account owned by merchant B:

~~~text
Authentication:
  client = merchant-a
  timestamp = valid
  nonce = fresh
  HMAC = valid
  request/operation identifiers = canonical

Authorization:
  action = payments:create
  funding account owner = merchant-b
  principal = merchant-a
  decision = DENY
~~~

Do not invoke business creation, and do not return sensitive cached results from client B's old operations. `X-Idempotency-Key` is only a **client-supplied ID**, not proof of resource ownership. The idempotency store must partition namespaces by **authenticated principal**.

### 11.2. Can IDs Be Used as Access Tokens?

No. Request IDs, idempotency keys, and nonces **are not bearer tokens**. While hard-to-guess idempotency keys reduce accidental collisions and enumeration, **you must never rely on unpredictability to skip HMAC or authorization**. A client could copy an idempotency key from logs; that grants zero right to retrieve another tenant's payment response.

At the same time, if an idempotency key appears in logs, traces, support tickets, or databases, apply retention and access controls per policy because it correlates activity and could leak sensitive metadata if poorly generated.

### 11.3. If a Client's Secret Leaks, Is Idempotency Still Helpful?

An attacker holding a real secret can sign a new request with a fresh nonce and fresh idempotency key. Idempotency **does not stop** someone holding valid credentials from creating new operations; you need key revocation/rotation, quotas, authorization, velocity limits, and behavioral monitoring. It only ensures that attempts **tagged with the same logical key** do not multiply side effects per policy.

### 11.4. Idempotency Results and Permissions Changing Over Time

Suppose A created a payment while authorized, and permissions were revoked before A retried. The server must not say "same idempotency key, so return all data" while skipping authz. It can choose to return a minimal status, or require re-authorization before returning the appropriate result; this decision belongs to the API/security policy. **Never use the idempotency cache as a shortcut to bypass authentication/authorization.**

## 12. Common Mistakes

1. **Using per-attempt `X-Request-Id` as the idempotency key:** each retry becomes a new key and creates duplicates.
2. **Using nonce as the idempotency key:** retries require fresh nonces, so deduplication fails.
3. **Retrying with the exact same timestamp/nonce/signature:** anti-replay must reject, even with a valid HMAC.
4. **Omitting the idempotency key from canonical HMAC:** client/proxy/attacker can change deduplication routing outside the signed message.
5. **Using raw `X-Client-Id` as the namespace before verification:** cross-tenant nonce/idempotency poisoning.
6. **Including key ID in the idempotency scope:** credential rotation accidentally resets deduplication.
7. **Skipping fingerprint comparison:** key reuse with a different amount can return the wrong result or execute the wrong intent.
8. **Including timestamp/nonce/requestId in the fingerprint:** valid retries conflict despite identical intent.
9. **Separate `GET` then `INSERT`:** two concurrent requests both execute the side effect.
10. **Confusing RAM caches with durable transactions:** crashes lose records and still produce duplicates.
11. **Auto-retrying when outcome is unknown:** PSP may have charged while the server records a duplicate.
12. **Setting idempotency TTL equal to nonce TTL:** fails to protect retries arriving after the freshness window.
13. **Skipping re-authorization when returning cached results:** leaks data after permissions are revoked.
14. **Trusting `X-Verified-Client` outside the trust boundary:** principal spoofing and retrieving results from the wrong namespace.
15. **Embedding PII into IDs:** request identifiers appear in logs and traces.
16. **Assuming idempotency means system-wide exactly-once:** lacking transactions/outbox/reconciliation.
17. **Not rate-limiting / bounding ID cardinality:** an attacker with valid credentials can bloat the store.
18. **Failing to distinguish a new operation from a retry:** identical body with a new intent must have a new key.

## 13. Practical Exercises

**Exercise 1 — Distinguish identifiers:** Classify `X-Request-Id`, `X-Idempotency-Key`, `X-Nonce`, `X-Timestamp`, `X-Signature`, and payment ID. Which stay the same and which change when retrying the same operation?

**Exercise 2 — HTTP timeout:** A client POSTs to create a payment, the server commits, and the response is lost. Write two requests (initial attempt and retry) with fresh timestamp/nonce/signature and the same idempotency key. Which layers check the request before returning the cached result?

**Exercise 3 — Client-based scope:** Merchant A and Merchant B use the same idempotency key. If the key store maps by `(client, key)`, what happens? What happens if it maps by key alone?

**Exercise 4 — Rotation:** Merchant A retries across `key-old` and `key-new`. Why can putting key ID in the idempotency scope create duplicates, while key ID must still be a signed field?

**Exercise 5 — Fingerprint:** Two attempts share the same idempotency key and body, but differ in nonce, timestamp, and request ID. Why must their fingerprints match? What must the server do if the amount in the body changes?

**Exercise 6 — JSON bytes:** Two JSON payloads share the same business meaning but differ in whitespace. Under a raw-byte fingerprint contract, are they considered identical? Propose an alternative canonical JSON contract if they should be treated as equivalent, and analyze duplicate JSON keys.

**Exercise 7 — Race:** Two backend instances both see the idempotency key absent and both create a payment. Identify the non-atomic step and propose a database unique constraint/transaction.

**Exercise 8 — Crash after commit:** The database recorded the payment, and the process crashed before saving the idempotency result. Why could an automatic retry create a second payment? Outline a transaction/outbox/reconciliation solution.

**Exercise 9 — Nonce vs. idempotency:** Why must a retry with the old nonce be blocked, whereas a retry with a new nonce and the old idempotency key can return the stored result?

**Exercise 10 — Gateway:** A gateway automatically replaces `X-Request-Id` for tracing while that header is in the canonical HMAC. Is the signature still valid? How should a proxy-specific trace ID be used instead?

**Exercise 11 — Authorization:** Merchant A has a valid HMAC and an idempotency key matching one of B's payments. Why must the server not return B's payment data? What scope and permission checks are needed?

**Exercise 12 — TTL:** Nonce TTL is 660 seconds while the idempotency retry policy is 24 hours. If operation TTL were also set to 660 seconds, what scenario leads to duplicates?

**Exercise 13 — Concurrency:** Execute 100 attempts for the same logical operation with 100 distinct nonces across multiple nodes. Which metrics prove correct deduplication, and why is a `ConcurrentHashMap` unit test insufficient?

**Exercise 14 — In doubt:** A PSP times out after a request was sent. How do you determine whether the funds were captured without generating a new payment ID for a blind retry?

## 14. Implementation Checklist

1. **Define semantics:** per-attempt request ID differs from stable logical-operation idempotency key.
2. **Generate IDs:** 128-bit CSPRNG/contract UUID for keys; never use timestamps, emails, or HMAC tags as operation identifiers.
3. **Retryability:** keep one idempotency key per intent; generate fresh request ID, timestamp, nonce, and HMAC on every attempt.
4. **Sign the right fields:** method, raw URI/query, Content-Type, client/key IDs, timestamp, nonce, attempt request ID, idempotency key, and raw body digest per canonical contract.
5. **Strict validation:** ASCII/Base64URL formats, 32-byte tag, reject duplicate signed headers, payload size limits, and HTTP framing.
6. **Key lookup:** authenticated client and audience from trusted key record; verify `ACTIVE`/`VERIFY_ONLY`/`REVOKED`.
7. **Nonce:** atomically reserve after valid MAC, namespaced per authenticated client/audience, TTL covering timestamp window, fail closed.
8. **Operation scope:** `(audience, authenticatedClientId, idempotencyKey)`, excluding nonce/timestamp/requestId/keyId per lesson contract.
9. **Fingerprint:** method/target/type/raw body hash; mismatch ⇒ conflict, no side effect created.
10. **Authorization:** verify principal/action/resource on every attempt before returning cached results or running business logic.
11. **Atomicity:** insert-if-absent in durable store, in the same transaction as side effects when possible; handle `IN_PROGRESS/COMPLETED/IN_DOUBT` explicitly.
12. **Retention:** idempotency TTL per retry/domain window, distinct from nonce TTL; define policy for retries after record expiration.
13. **External side effects:** outbox/downstream idempotency/reconciliation for PSPs, queues, or out-of-database systems.
14. **Gateway:** do not rewrite signed IDs/body/target before HMAC; trust principal metadata only over trusted proxy/connections.
15. **Response:** stored results must be consistent and secure; never cache sensitive responses while bypassing authorization.
16. **Observability:** log attempt ID, operation ID/hashed key, and status under controls; never log secrets, expected HMACs, or sensitive raw bodies.
17. **Testing:** tampering, replay, retry, conflict, rotation, crash injection, multi-node concurrency, multi-region, TTL, and authz.

## 15. Conclusion

A **request identifier** is only meaningful once you clearly specify whether it identifies **an HTTP attempt or a logical business operation**. Under this lesson's contract:

- `X-Request-Id` changes per attempt and aids correlation.
- `X-Idempotency-Key` stays stable across all retries of one logical operation.
- `X-Nonce`, `X-Timestamp`, and `X-Signature` must be regenerated and verified on every attempt to satisfy HMAC authentication and anti-replay.
- Idempotency store lookup is scoped by **(audience, authenticated client, idempotency key)**; the fingerprint binds intent and detects payload changes.
- **Atomic reservation, durable results, transactions/outbox, and reconciliation** protect side effects, while authorization determines whether the client has permission over the real resource.

HMAC and nonces prevent requests from being tampered with or replayed, but do not by themselves resolve timeouts/retries or guarantee business exactly-once. Conversely, idempotency does not replace HMAC, secret/key rotation controls, timestamp/nonce checks, gateway integrity, or authorization. Correct design **combines these layers with clear ID scopes and transaction boundaries**.

**References:**

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): method semantics and the concept of idempotent HTTP methods; does not imply automatic POST deduplication.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): message framing, header parsing, and intermediaries.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): HTTP/2 pseudo-headers, `:method` and `:path`.
- [RFC 2104 — HMAC](https://www.rfc-editor.org/rfc/rfc2104): keyed-hash authentication.
- [RFC 4231 — HMAC-SHA-256 Test Vectors](https://www.rfc-editor.org/rfc/rfc4231): independent HMAC verification.
- [RFC 4648 — Base-N Encodings](https://www.rfc-editor.org/rfc/rfc4648): Base64URL, padding, and canonical encoding.
- [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): reference for signing HTTP components; `hmac-idempotency-v1` is a **custom learning contract**, not implicitly compatible with RFC 9421.
- [Java SE 17 — SecureRandom](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/SecureRandom.html): generating identifiers/nonces via CSPRNG.
- [Java SE 17 — Mac](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): HMAC-SHA-256 in JCA.
- [Java SE 17 — MessageDigest](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html): SHA-256 and `isEqual`.
- [Java SE 17 — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): `putIfAbsent`/`compute` only provide intra-JVM atomicity, not a replacement for database transactions.
- [Java SE 17 — Clock](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Clock.html): fixed-time tests and epoch seconds.
