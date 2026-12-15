# POST and Retries

## 1. The Problem: A POST Request May Be Sent Multiple Times, Yet Business Logic Must Execute Only Once

When a client calls an HTTP API over the network, **not receiving a response does not mean the server did not process the request**. The connection may have dropped after the server persisted data or after the payment system created the transaction. The client must decide whether to **retry**, yet resending a `POST` request without idempotency guarantees can produce **two side effects**.

For example, a partner sends a request to create a payment:

```http
POST /v1/payments?merchantId=m-42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: client-42
X-Key-Id: key-2026-11
X-Timestamp: 1795856400
X-Nonce: AAAAAAAAAAAAAAAAAAAAAA
Idempotency-Key: PAY-O42-20261128
X-Signature: <signature>

{"orderId":"O-42","amountMinor":250000,"currency":"VND"}
```

The goal of the idempotency contract: **multiple transmissions sharing the same payment-creation intent** are recognized by the system as **one operation**, preventing duplicate payments when the client retries. The HMAC signature in the example uses timestamp/nonce/secret within the authentication scope, while `Idempotency-Key` identifies the **business intent**.

The **"POST and Retries"** lesson belongs to the **Idempotency** chapter of the **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`** module. Module scope: designing HTTP request authentication using HMAC with a shared secret and a canonical request containing HTTP method, URI, headers, and/or body; verifying signatures, preventing replay with timestamp/nonce, managing key rotation, testing proxies/gateways, and **distinguishing authentication from authorization**.

This lesson clarifies a critical point at the intersection of **HTTP, security, and business processing**:

> **A valid retry must construct a freshly HMAC-signed request with a fresh nonce, while keeping the idempotency key of the same business intent.** Anti-replay rejects any request carrying an old nonce; idempotency ensures the new retry does not produce extra side effects.

After this lesson, learners can:

- Distinguish **HTTP method idempotency**, **request replay**, **client retry**, and **business idempotency**.
- Design a `POST` contract with `Idempotency-Key`, scope, expiry, fingerprint, and response policy.
- Generate a **fresh timestamp/nonce/signature** when retrying an HMAC request while keeping the business key stable.
- Use **unique constraints and transactions** to resolve concurrent retries across multiple API instances.
- Handle **in progress / succeeded / terminal failed / unknown outcome** states and integrate with payment gateways.
- Write Java 17, JUnit, and integration tests for timeouts, concurrency, crashes, gateways, replays, and key rotation.

## 2. How Does POST Idempotency Differ from GET, PUT, and DELETE?

Under HTTP semantics, a method is **idempotent** if multiple transmissions of the same request have an **intended effect** equivalent to sending it once. This **does not mean** the response bytes must be identical, logging/metrics cannot increment, or the server performs no additional work.

| Method | Safe under HTTP semantics? | Idempotent under HTTP semantics? | Relationship to retries |
| --- | --- | --- | --- |
| `GET` | Yes | Yes | Reading the same resource multiple times does not aim to alter resource state |
| `HEAD` | Yes | Yes | Similar to GET without returning response content |
| `PUT` | No | Yes | Putting the same representation at the same URI multiple times has the same intended effect as once |
| `DELETE` | No | Yes | Deleting the same target multiple times has the same intended effect as once; status may differ |
| `POST` | No | **Not by default** | May create multiple resources/transactions; requires dedicated design for safe retries |

Example:

```http
POST /v1/payments
Content-Type: application/json

{"orderId":"O-42","amountMinor":250000,"currency":"VND"}
```

If the implementation handles every incoming `POST` by running `INSERT payment` with a new ID, two submissions can create **two transactions**, even with identical payloads.

Conversely, if the API specifies an `Idempotency-Key`, persists processing state, and refuses to re-execute the action when the same operation is retried, **that POST endpoint can support idempotent retries under its application contract**. That **does not turn every POST on the Internet into an idempotent method**.

### 2.1. "Same Request" Must Be Defined Precisely

In an HMAC protocol, a valid retry request is **not** byte-for-byte identical in its headers:

```text
First send:
  X-Timestamp: T1
  X-Nonce: N1
  X-Signature: S1
  Idempotency-Key: PAY-O42

Retry:
  X-Timestamp: T2
  X-Nonce: N2
  X-Signature: S2
  Idempotency-Key: PAY-O42
```

Both can represent **the same business intent**, yet they are **two differently signed transmissions**. To enforce idempotency, the server must not require identical `X-Signature` or nonces. Instead, it needs a **stable business key + fingerprint of request semantics**.

### 2.2. Idempotency Does Not Mean "Every Error Succeeds"

If an initial POST fails due to an invalid amount, retrying the exact same payload must not silently succeed. If a POST is still processing, a retry may receive `202` or `409` per contract instead of launching a second run. And if a POST already committed, a retry may receive **the same business result** or an updated resource representation, depending on the API contract.

## 3. Dangerous Scenario: Server Committed, Client Sees Only a Timeout

Several failure points can occur during a request:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as API gateway
    participant V as HMAC verifier
    participant DB as Payment DB
    C->>G: POST /payments + signature S1
    G->>V: Forward request
    V->>V: HMAC valid, reserve nonce N1
    V->>DB: Commit payment O-42
    DB-->>V: Transaction recorded
    V-->>G: 201 Created
    Note over G,C: Connection breaks before response reaches client
    C--xG: No response received
    Note over C: Server outcome is undetermined from client view
```

The client **does not know** whether a transaction occurred. If it sends a new POST **without an idempotency key**, the server can create a second transaction.

**Core takeaway:** a network timeout is an **unknown outcome** state for the client, not confirmation that "the operation failed." The system needs a safe lookup/retry mechanism able to answer "has this business operation already been processed?".

### 3.1. Four Failure Points to Distinguish

| Failure point | What the server may have done | Risk if retried unprotected |
| --- | --- | --- |
| Before server receives request | Not processed yet | Retry may create it once, usually desired |
| After HMAC and before recording payment | May have reserved nonce | Retrying with old nonce is rejected by anti-replay |
| After recording payment, before response | Payment already exists | Retry may create a second payment |
| After calling external payment gateway | Provider may have charged | Blind retry can double-charge if provider is not idempotent |

You cannot deduce from a client-side error code at which exact step the server stopped. The API must provide an **idempotency ledger**, **business identity**, or appropriate synchronization/status-query protocol.

## 4. HMAC Anti-Replay and Idempotency Are Two Independent Mechanisms

This is the single most important distinction in this lesson.

| Aspect | HMAC anti-replay | Business idempotency |
| --- | --- | --- |
| Identifier | Signed `timestamp + nonce` | `Idempotency-Key` or stable operation ID |
| Scope | One **HTTP transmission** | One **business intent** |
| Result upon seeing same ID again | Reject request reusing a used nonce | Return old result or in-progress status |
| Changes on a valid retry? | **Yes**: fresh timestamp/nonce/signature | **No**: retain the old intent's key |
| Storage | Nonce replay store, TTL per timestamp window | Durable business idempotency store, TTL per API contract |
| Prevents forgery? | HMAC authenticates the secret holder | Idempotency key is **not** a credential |
| Prevents double transactions? | Not guaranteed | Requires ledger/transactions/business constraints |
| Needs authorization? | Yes | Yes; never return cached responses to unauthorized principals |

**Correct example:**

```text
Attempt #1: [T1, N1, HMAC1] + Idempotency-Key=PAY-O42
Attempt #2: [T2, N2, HMAC2] + Idempotency-Key=PAY-O42

HMAC verifier:
  Attempt #1 -> OK; nonce N1 fresh
  Attempt #2 -> OK; nonce N2 fresh

Idempotency handler:
  Attempt #1 -> first time, create payment
  Attempt #2 -> same intent exists, return old status/result
```

**Wrong example:**

```text
Attempt #1: [T1, N1, HMAC1] + Key=PAY-O42
Attempt #2: [T1, N1, HMAC1] + Key=PAY-O42

Anti-replay handler:
  Attempt #1 -> OK
  Attempt #2 -> REPLAY, rejected before idempotency
```

Some APIs expose a policy allowing result lookup without resending POST, such as an authorized `GET /v1/payments/by-idempotency-key`. That is a **separate interface design**, not a reason to skip nonce checks on POST.

## 5. HTTP POST Contract with Idempotency-Key

An API allowing POST retries should publish a **clear contract** rather than merely adding a header and hoping the database handles it.

Example request:

```http
POST /v1/payments?merchantId=m-42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: client-42
X-Key-Id: key-2026-11
X-Timestamp: <unix-seconds>
X-Nonce: <fresh-base64url-nonce>
Idempotency-Key: PAY-O42-20261128
X-Signature: <base64-hmac-sha256>

{"orderId":"O-42","amountMinor":250000,"currency":"VND"}
```

Signature and nonce values are placeholders, not real credentials.

Items that must be specified:

1. **Required or optional?** For example, `Idempotency-Key` is **required** for side-effecting payment creation POSTs.
2. **Client-generated or server-generated?** In the example, the client generates it **once when creating the payment intent**, stores it, and reuses it across all retries of that intent.
3. **Format and limits:** e.g., 1–128 ASCII characters from an allowed alphabet, no newlines/control chars, case-sensitive.
4. **Uniqueness scope:** e.g., `(authenticatedMerchantId, operationType, idempotencyKey)`; two different merchants can use the same key without colliding.
5. **Payload matching:** same key with different business content must **be rejected**, never reusing the old payment.
6. **Response policy:** completed returns prior result; processing returns pending status; altered input returns conflict.
7. **Retention duration:** e.g., 24 hours or longer depending on business needs, retry SLAs, and reconciliation times; must be published clearly.
8. **Cached errors:** decide whether terminal business errors, pre-execution validation errors, or 5xx responses are persisted.
9. **Authorization:** the requester must pass authorization before revealing any prior intent result.
10. **Integrity:** `Idempotency-Key` should be **included in signed headers / canonical HMAC** because altering the key changes the POST's outcome.

### 5.1. Never Use Idempotency-Key as a Secret

`Idempotency-Key` does not prove the client is authorized to create a payment; an attacker can supply any key string. The HMAC signature and principal are the authentication mechanism; authorization decides whether the principal is permitted on the merchant/resource.

Keys should be sufficiently collision-resistant across intents — a random UUID or stable operation code with strong uniqueness is a common choice. A key does not have to be secret, but **must not contain sensitive data** such as payment card numbers, access tokens, or personally identifiable information.

### 5.2. Should a Body Hash Be Used as the Idempotency Key?

Not by default. Two independent transactions can have the **exact same body** (for instance, two separate purchases of the same item for the same amount) while being two distinct intents. Conversely, retries of the same intent might have **slightly different JSON serialization** without changing business semantics.

Identify the intent with an **independent idempotency key**, and then use a **fingerprint** to detect reuse of that key for a different payload.

## 6. Client Lifecycle: Generate Key Once per Intent, Re-Sign Every Attempt

A safe backend client should manage two kinds of state:

**Business intent state:**

```text
paymentIntent {
  merchantId: "m-42"
  orderId: "O-42"
  amountMinor: 250000
  currency: "VND"
  idempotencyKey: "PAY-O42-20261128"
}
```

**Per-attempt state:**

```text
attempt1 { timestamp: T1, nonce: N1, signature: S1 }
attempt2 { timestamp: T2, nonce: N2, signature: S2 }
attempt3 { timestamp: T3, nonce: N3, signature: S3 }
```

A sound workflow:

```mermaid
flowchart TD
    A[Create business payment intent] --> B[Generate Idempotency-Key once]
    B --> C[Persist intent and key durably]
    C --> D[Build HTTP body bytes per contract]
    D --> E[Read current timestamp and create fresh nonce]
    E --> F[Canonicalize method URI signed headers and body hash]
    F --> G[HMAC sign including Idempotency-Key]
    G --> H[Send POST with exact hashed body bytes]
    H --> I{Received final result?}
    I -- Yes --> J[Save business result, finish]
    I -- No, timeout/retryable --> K{Retry policy permits?}
    K -- Yes --> E
    K -- No --> L[Query status or report unknown outcome]
```

Never generate a **new** idempotency key on each HTTP retry. Never keep the previous `X-Timestamp`/`X-Nonce`/`X-Signature` to resend verbatim; the anti-replay verifier may already have consumed the previous nonce.

### 6.1. What If Retrying with a Different Body?

If the client discovers the amount/currency/order was wrong, that is normally a **different request intent**, not a retry of the same payment. Generate a **new idempotency key** and enforce business permissions/conditions.

If only JSON whitespace or field ordering changed, the fingerprint contract determines whether it counts as the same intent. Never let the client arbitrarily "tweak a few bytes" after computing HMAC: each attempt must sign the **exact raw body bytes sent**.

### 6.2. The Key Must Outlive a Single Process

If the client application restarts after a timeout and generates a different key, the server has no way to know the two attempts share the same intent. The client should store the **key alongside the business operation** in a database/outbox or durable queue, rather than only in a thread's local variable.

## 7. Protecting Idempotency-Key in the Canonical HMAC Request

If the key is absent from the signed fields, an intermediary could modify it and make the server look up a **different intent** in the idempotency store while the HMAC over the remaining fields still validates.

Example:

```http
Idempotency-Key: PAY-O42-20261128
```

A signing contract might define a version:

```text
HMAC-SHA256-PAYMENT-V1
POST
/v1/payments
merchantId=m-42
content-type:application/json
x-client-id:client-42
x-key-id:key-2026-11
x-timestamp:<unix-seconds>
x-nonce:<base64url-nonce>
idempotency-key:PAY-O42-20261128
<body-sha256-lowercase-hex>
```

**This is a new illustrative contract for the payment endpoint**; do not confuse it with another 10-line canonical format omitting `Idempotency-Key`. Both client and verifier must implement the **exact same version and line order**. Placeholders must be replaced with real values before computing HMAC.

HMAC signing:

```text
bodyBytes = actual bytes transmitted
contentHash = lowerHex(SHA-256(bodyBytes))
canonicalBytes = UTF8(canonical request including Idempotency-Key)
tag = HMAC-SHA256(sharedSecret, canonicalBytes)
signatureHeader = Base64.Basic.Padded(tag)
```

**The server must never** take `Idempotency-Key`, body hash, or target URI from an internet-supplied `X-Original-*` header and treat it as protected. It must build the canonical request from the actual HTTP data received at the proper trust boundary.

### 7.1. What If Idempotency-Key Changes While HMAC Remains Valid?

In a **validly re-signed** retry, a client holding the secret might intentionally supply a different key — which constitutes a **different intent under the idempotency protocol**. HMAC cannot automatically know two keys belong to the same order. The business layer needs constraints on **`orderId`/`clientReference`** or additional unique constraints if double charges on the same order must be blocked even when the client sends multiple keys.

When an **attacker lacks the secret**, altering the key while keeping the old tag must fail HMAC if the key is signed. That is why the key must be in the canonical request.

### 7.2. Raw-Body HMAC and Intent Fingerprint Are Two Different Digests

The raw-body SHA-256 in HMAC protects the **actual payload bytes**. The idempotency fingerprint can be designed over **stable business semantics**. They do not have to be the exact same digest:

```text
HMAC body hash:
  SHA-256(exact raw JSON bytes of this HTTP attempt)

Idempotency fingerprint:
  SHA-256(canonical semantic representation of validated intent)
```

If using a semantic fingerprint, clearly specify rules for field canonicalization, types, duplicate JSON properties, numbers, and default values. Do not treat arbitrary parsers/serializers as automatically equivalent, and never "loosen" security inputs during processing.

## 8. Fingerprint: Same Key with a Different Payload Must Be Rejected

Suppose the client sends:

```text
Key: PAY-O42
Operation: CREATE_PAYMENT
Merchant: m-42
Order: O-42
Amount: 250000
Currency: VND
```

And later sends:

```text
Key: PAY-O42
Operation: CREATE_PAYMENT
Merchant: m-42
Order: O-42
Amount: 999999
Currency: VND
```

If the server simply looks up the key and returns the old result, the client might not realize the new amount request was **ignored**. The idempotency contract should reject **key reuse with a mismatched payload per fingerprint policy**, e.g. HTTP `409 Conflict`.

### 8.1. Two Options for Computing Fingerprints

**Option A — raw-body fingerprint:**

```text
fingerprint = SHA-256(
    method || canonical target || rawBodyBytes
)
```

Pros: unambiguous byte-by-byte; fits clients using stable serialization. Cons: two semantically identical JSON payloads with different field order or whitespace yield different fingerprints. Requires unambiguous encoding of concatenated parts.

**Option B — semantic fingerprint:**

```text
validated = {
    principalScope: "merchant:m-42",
    operation: "CREATE_PAYMENT",
    orderId: "O-42",
    amountMinor: 250000,
    currency: "VND"
}

fingerprint = SHA-256(
    deterministic canonical encoding of validated
)
```

Pros: retries do not depend on JSON whitespace. Cons: must precisely define **schema, numeric types, duplicate keys, unknown fields, Unicode normalization, and nulls/defaults** and avoid mismatches between verifier and business handler.

For payment APIs, Option B is often useful once a validated DTO and versioned fingerprint contract exist. Still, every attempt **must remain HMAC-verified over its raw bytes**; fingerprints do not replace HMAC.

### 8.2. Rules for Recording Fingerprints

| Submission | Idempotency key | Fingerprint | Action |
| --- | --- | --- | --- |
| First attempt | `K1` | `F1` | Claim key and process |
| Retry same intent | `K1` | `F1` | Return prior result or in-progress status |
| Reuse key with different amount | `K1` | `F2` | **Conflict**, do not create new payment |
| New intent | `K2` | `F2` | Process as new operation if permitted |
| Retry with different JSON bytes, same semantics | `K1` | `F1` per semantic contract | Treated as same intent, after each attempt's HMAC validates |

**What not to do:** compare fingerprints using only client-supplied unsigned headers, or let callers supply the fingerprint themselves to bypass server-side parsing/validation.

## 9. State Machine for Idempotent POSTs

A proper idempotency table does not only track "key seen yet" — it also tracks **processing state**.

```mermaid
flowchart TD
    A[HMAC/nonce-authenticated POST] --> B[Authorize and validate intent]
    B --> C{Atomic key claim}
    C -- First claim --> D[PROCESSING]
    C -- Key exists --> E{Fingerprint matches?}
    E -- No --> F[CONFLICT, reject]
    E -- Yes --> G{Record state}
    G -- COMPLETED --> H[Return stored result]
    G -- PROCESSING --> I[Return running status or ask to retry later]
    G -- UNKNOWN_OUTCOME --> J[Lookup/reconcile, do not blindly re-execute]
    G -- TERMINAL_FAILURE --> K[Return stored business failure per contract]
    D --> L[Execute exactly one business operation]
    L -- Commit succeeded --> M[COMPLETED and save response]
    L -- Terminal business failure --> N[TERMINAL_FAILURE and save result]
    L -- Uncertain whether executed --> O[UNKNOWN_OUTCOME or keep PROCESSING to reconcile]
```

### 9.1. How Should These States Be Understood?

| State | Meaning | Handling retries with same key + fingerprint |
| --- | --- | --- |
| **PROCESSING** | Intent accepted, one worker is processing | Do not spawn a second worker/payment; may return `202`/`409` per contract |
| **COMPLETED** | Business operation committed; durable result exists | Return stored result or corresponding resource state |
| **TERMINAL_FAILURE** | Final business failure decided and persisted | Return same business failure; do not restart operation automatically |
| **UNKNOWN_OUTCOME** | Unclear whether external provider processed it | Reconcile/query by provider operation ID; do not blindly issue a new charge |

A generic `FAILED` state is usually **too vague**: pre-start validation errors, terminal business rejections, and timeouts after sending to a provider should not share the same retry policy.

### 9.2. Validate Before or After Claiming?

You can validate **syntax/schema and basic permissions** before creating an idempotency record to save resources on invalid requests. However, once the operation is claimed, **every terminal outcome** must be recorded consistently per contract, especially where side effects exist.

Example contract: if JSON omits `amountMinor`, the server returns `400` and **does not claim the key** because the operation never began. If schema passes but limits are exceeded and business logic rejects the payment, you can persist a **terminal business failure** so retries do not unexpectedly turn into a new payment.

Publish explicit policies so some nodes do not cache `4xx` while others reprocess them.

## 10. Durable Storage and Atomic Claims: The Database Is the Decision Point

A flawed implementation:

```java
if (!repository.existsByIdempotencyKey(key)) {
    paymentService.charge(request);
    repository.saveIdempotencyKey(key);
}
```

Two API instances can **both see the key missing**, both charge, and both save. That is a race condition.

A viable design uses a **unique constraint** in the database:

```sql
CREATE TABLE payment_idempotency (
    principal_id        VARCHAR(100) NOT NULL,
    operation_type      VARCHAR(80)  NOT NULL,
    idempotency_key     VARCHAR(128) NOT NULL,
    fingerprint_version VARCHAR(20)  NOT NULL,
    request_fingerprint CHAR(64)     NOT NULL,
    state               VARCHAR(30)  NOT NULL,
    payment_id          VARCHAR(100),
    http_status         INTEGER,
    response_json       TEXT,
    created_at          TIMESTAMP NOT NULL,
    expires_at          TIMESTAMP NOT NULL,
    PRIMARY KEY (
        principal_id, operation_type, idempotency_key
    )
);
```

This is an **illustrative schema**; it has not yet chosen SQL dialect, isolation level, encryption-at-rest, partitioning, migrations, or production indexes. If storing responses with sensitive data, add corresponding data protection, retention, and access controls.

### 10.1. Key Claiming Cannot Be Separated from the Unique Constraint

Pseudocode:

```text
function begin(principal, operation, key, fingerprint):
    try INSERT record(
        principal, operation, key, fingerprint,
        state = PROCESSING
    ) under unique constraint

    if INSERT succeeded:
        return FIRST_OWNER

    if unique constraint conflict:
        record = SELECT existing record
        if fingerprint != record.fingerprint:
            return CONFLICT
        if record.state == COMPLETED:
            return CACHED_RESULT
        if record.state == TERMINAL_FAILURE:
            return CACHED_FAILURE
        return IN_PROGRESS_OR_RECONCILIATION

    if database timeout/error:
        fail closed; outcome may be uncertain
```

An **`INSERT` with a unique constraint**, `INSERT ... ON CONFLICT`, or equivalent **transactional compare-and-set** makes "claim key" atomic.

**Insufficient:** placing a Java `synchronized` lock inside each JVM. That only coordinates threads within a single process and does not prevent two pods from writing to the same database.

### 10.2. Transaction Boundary with the Payment Row

Two tasks must be coordinated:

1. Writing the idempotency state/claim.
2. Writing the payment business state or **enqueuing an outbox event**.

If both live in the same database, perform the critical steps inside **one transaction** with suitable constraints. If the system creates the payment row first and inserts the idempotency record **later**, a crash between the two steps can make retries think the operation never ran.

A clean pattern:

```text
DB transaction:
    claim idempotency key (unique)
    create payment row with unique business operation ID
    create outbox event for processing
    commit

Background worker:
    read outbox
    call provider using stable provider idempotency reference
    update payment and operation outcome
```

Do not hold a DB transaction open across the entire **HTTP call to the provider**. That causes long locks, timeouts, and needless resource contention. Instead, use a **durable state machine**, outbox, and proper reconciliation.

### 10.3. "Exactly Once" Must Be Stated Carefully

A unique key ensures **one operation in the database** has a single representative record. It does not by itself guarantee **every external side effect** happens once, especially when a provider call times out after the provider already processed it.

Realistic guarantees are:

- **At-most-one business intent record** in the database under the unique key.
- **At-least-once delivery** of outbox events.
- **Idempotent consumer/provider operations** so duplicate deliveries do not cause duplicate side effects.
- **Reconciliation** when uncertain whether the provider processed the request.

Never write in docs or PRs that merely adding an `Idempotency-Key` header achieves **exactly-once distributed execution**.

## 11. Java 17 Example: Decision Model for Claim and Retry

To stay focused on POST and retries, we build Java types modeling **idempotency decisions**. A real repository must enforce unique claims/transactions in a real database; the illustrative code below **does not provide production JDBC or Redis**.

```java
import java.util.Objects;

public final class PaymentIdempotencyV1 {
    private PaymentIdempotencyV1() {}

    public record OperationKey(
            String authenticatedPrincipal,
            String operation,
            String idempotencyKey) {
        public OperationKey {
            Objects.requireNonNull(authenticatedPrincipal);
            Objects.requireNonNull(operation);
            Objects.requireNonNull(idempotencyKey);

            if (authenticatedPrincipal.isBlank()
                    || operation.isBlank()
                    || !idempotencyKey.matches(
                            "[A-Za-z0-9._:-]{1,128}")) {
                throw new IllegalArgumentException(
                        "Invalid operation idempotency key");
            }
        }
    }

    public record RequestFingerprint(
            String version, String sha256Hex) {
        public RequestFingerprint {
            if (version == null || version.isBlank()
                    || sha256Hex == null
                    || !sha256Hex.matches("[0-9a-f]{64}")) {
                throw new IllegalArgumentException(
                        "Invalid fingerprint");
            }
        }
    }

    public enum Decision {
        STARTED,
        COMPLETED,
        TERMINAL_FAILURE,
        IN_PROGRESS,
        UNKNOWN_OUTCOME,
        CONFLICT
    }

    public record StoredResult(
            int httpStatus,
            String responseJson,
            String paymentId) {}

    public record BeginResult(
            Decision decision,
            StoredResult storedResult) {}

    public interface Repository {
        // beginOrRead must enforce unique/atomic claim in real datastore.
        BeginResult beginOrRead(
                OperationKey key, RequestFingerprint fingerprint);

        // Updating result and business state must use a transaction
        // or a suitably durable synchronization protocol.
        void completeAtomically(
                OperationKey key, StoredResult result);

        void markUnknownForReconciliation(OperationKey key);
    }
}
```

**Note:** `authenticatedPrincipal` must be verified by the HMAC verifier and key resolver; never use a self-declared `X-Client-Id` directly as a trusted identity.

### 11.1. Deterministic Fingerprint from Validated Business Data

Example business intent: merchant, order, amount in minor units, and currency. To avoid delimiter bugs, use **length-prefixed encoding** rather than naively joining `merchant + ":" + order`.

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;

public final class PaymentFingerprintV1 {
    private PaymentFingerprintV1() {}

    private static void append(StringBuilder out, String value) {
        // Example constraint: caller already validated schema and lengths.
        out.append(value.length())
           .append(':')
           .append(value);
    }

    public static PaymentIdempotencyV1.RequestFingerprint of(
            String merchantId,
            String orderId,
            long amountMinor,
            String currency) throws Exception {

        if (merchantId == null || merchantId.isBlank()
                || orderId == null || orderId.isBlank()
                || amountMinor <= 0
                || currency == null
                || !currency.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Invalid payment intent");
        }

        StringBuilder canonical = new StringBuilder();
        append(canonical, "PAYMENT-FINGERPRINT-V1");
        append(canonical, merchantId);
        append(canonical, orderId);
        append(canonical, Long.toString(amountMinor));
        append(canonical, currency);

        byte[] bytes = canonical.toString()
                .getBytes(StandardCharsets.UTF_8);

        String sha256 = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(bytes));

        return new PaymentIdempotencyV1.RequestFingerprint(
                "PAYMENT-FINGERPRINT-V1", sha256);
    }
}
```

**Example limitation:** uses `String.length()` (UTF-16 code units) as the length prefix because both producer and verifier of the fingerprint run in Java here. For **cross-language** fingerprints, define prefixes in **UTF-8 bytes** or use a standard canonical serialization format agreed across all implementations. This computes an internal backend fingerprint after validation; it does not replace the client's canonical HMAC request.

If business data contains additional fields affecting side effects (merchant account, capture mode, currency exponent, beneficiary, etc.), you **must** include them in the versioned fingerprint. Do not take this 4-field example as a complete fingerprint for every payment API.

### 11.2. How Should Controllers/Adapters Use BeginResult?

Pseudocode (intentionally not a standalone-compilable Spring Controller):

```java
// 1. HTTP adapter verifies HMAC/timestamp/nonce first.
//    Key resolver returns authenticated principal if valid.
String principal = authenticateSignedRequest(httpRequest);

// 2. Check permission on target merchant; validate schema.
PaymentIntent intent = validateAndAuthorize(
        principal, httpRequest);

// 3. Build scope and fingerprint after validation.
var opKey = new PaymentIdempotencyV1.OperationKey(
        principal, "CREATE_PAYMENT", idempotencyKeyFromRequest);

var fp = PaymentFingerprintV1.of(
        intent.merchantId(), intent.orderId(),
        intent.amountMinor(), intent.currency());

// 4. beginOrRead is atomic in the real repository.
var begin = repository.beginOrRead(opKey, fp);

switch (begin.decision()) {
    case CONFLICT -> rejectConflict();
    case COMPLETED, TERMINAL_FAILURE ->
            returnStoredResponse(begin.storedResult());
    case IN_PROGRESS, UNKNOWN_OUTCOME ->
            returnPendingStatusOrReconciliationLink();
    case STARTED ->
            enqueuePaymentOperationAtomically(opKey, intent);
}
```

**Key point:** never call `charge()` before checking `beginOrRead`. If `beginOrRead` merely runs `SELECT` and then `INSERT` without a unique constraint, two requests can still both start.

In a real transactional implementation, `beginOrRead` and enqueueing/row creation need a durable protocol to handle crashes between `STARTED` and writing the work item. For instance, a transactional outbox can place the claim and the business work record in the same commit.

## 12. Two Concurrent POSTs with the Same Key: One Request Wins Initialization

When a mobile or backend client retries due to a slow network, **a new attempt may reach the server before the first finishes**. The server may see the same idempotency key on two instances.

```mermaid
sequenceDiagram
    autonumber
    participant A as API A
    participant B as API B
    participant DB as Idempotency DB
    participant W as Payment worker
    Note over A,B: Both HTTP attempts already passed HMAC and distinct nonces
    A->>DB: INSERT intent K,F with unique key
    B->>DB: INSERT intent K,F with unique key
    DB-->>A: Claim succeeded
    DB-->>B: Unique conflict: read existing record
    A->>W: Enqueue business operation for K
    B-->>B: Return IN_PROGRESS, do not enqueue twice
    W->>DB: Commit payment outcome and mark COMPLETED
    Note over A,B: Later retries looking up K,F receive recorded result
```

**Right:** at most one **owner** is created for `(principal,operation,key)`. Each additional retry is still HMAC-authenticated with its **own timestamp and nonce**, but has no right to initiate a new side effect.

**Wrong:** using a JVM-local map to deduplicate across multiple pods; requests hitting another pod will not see the old key. Use a unique constraint or durable synchronization primitive whose consistency matches your commitments.

### 12.1. Timeout During Key Claiming Has an Uncertain Outcome

Suppose the database committed the `INSERT`, yet the response back to the API was lost. The API does not know whether the claim succeeded. Do not assume "timeout = insert did not happen" and execute business logic.

Instead:

- **Do not create side effects** when claim state is undetermined.
- Read/reconcile by operation key once the database is reachable again.
- When the client retries, it continues using the **same idempotency key** while generating a **fresh nonce/signature**.
- Maintain sufficient state to resolve a submission that was claimed but not yet enqueued.

## 13. External Payment Providers: Idempotency Needed Across Boundaries

This scenario is frequently oversimplified. A server can guarantee **no duplicate payment record in its own database**, yet still accidentally call **provider charge** twice if a worker retries after the provider succeeded and dropped its response.

```mermaid
sequenceDiagram
    autonumber
    participant API as Payment service
    participant DB as Local DB
    participant P as External provider
    API->>DB: Save intent K, paymentId P-42
    API->>P: Charge with providerRequestId P-42
    P->>P: Charge succeeds
    Note over P,API: Provider response lost
    API->>DB: Mark UNKNOWN_OUTCOME / needs reconcile
    API->>P: Query status using P-42
    P-->>API: P-42 already charged
    API->>DB: Mark COMPLETED, save result
```

If the provider supports its own **idempotency key / merchant reference**, pass a **stable provider operation code** across retries to that provider. It is **not** the incoming HTTP request's timestamp/nonce.

If the provider **does not support** reliable deduplication or reconciliation, never claim "exactly once charge" based solely on an API-tier idempotency ledger. You need a business reconciliation protocol, unique payment constraints, or manual review workflows for uncertain states.

### 13.1. Transactional Outbox

If the payment service must enqueue work after recording an intent, a common pattern is:

```text
Transaction:
  INSERT idempotency record with unique key
  INSERT payment record / business operation ID
  INSERT outbox event linked to payment ID
Commit

Outbox publisher:
  publish events (possibly more than once)

Consumer:
  dedupe using stable operation ID
  call provider using stable provider idempotency reference
  reconcile unknown outcomes
```

An outbox prevents the gap where the DB commits yet the event is never enqueued. It does not by itself prevent **duplicate event delivery**, so consumers and providers still need idempotency.

### 13.2. Leases and Recovery for PROCESSING

A `PROCESSING` record can stay stuck forever if a worker crashes. When using a **lease**, enforce an owner token/version and **fencing** so an old worker cannot write results after the lease transfers to a new worker.

Never decide "if PROCESSING exceeds 30 seconds, start charging again" without knowing whether the provider already charged. For external effects, **query/reconcile** before retrying a charge.

## 14. Response Policy for POST Retries: HTTP Choices to Publish

HTTP defines no universal rule forcing every idempotent API to return the exact same status/body. Define a **clear contract**, for example:

| Situation | Example status | Condition |
| --- | --- | --- |
| First creation succeeds | `201 Created` | New resource created, with `Location` if applicable |
| Existing successful outcome for same intent | Replayed `201` or `200 OK` | Policy returns stored result or resource representation |
| Operation currently running | `202 Accepted` or `409 Conflict` | No new side effect executed; may include `Retry-After` |
| Same key, different fingerprint | `409 Conflict` | Key cannot be used for a different payload |
| Missing/invalid idempotency key | `400 Bad Request` or contract error | Rejected before execution |
| Terminal validation/business refusal | Domain-specific `4xx` | Terminal outcome may be persisted for consistent retries |
| Rate limited | `429 Too Many Requests` | May include `Retry-After` |
| Transient server unavailable | `503 Service Unavailable` | Client decides retry per policy |
| Unknown provider outcome | `202` with tracking resource, or specific pending status | Never blindly call the provider again |

**The codes above are illustrative API choices**, not mandatory standards imposed by idempotency. One API may persist and replay the initial response status/body verbatim; another may return `200` with the current payment status.

### 14.1. Does Idempotent Mean "Identical Response Bytes"?

No. `Date`, `Request-Id`, and tracing headers can vary across attempts; status codes and bodies can also vary per contract. What must be guaranteed is **not creating additional business side effects beyond the intended operation**.

If an API publishes exact replay of cached responses, protect response storage, expiry policies, and private data. Never let an unauthorized principal use a guessed key to retrieve someone else's data.

### 14.2. Header Indicating a Replayed Response

Some APIs use metadata such as `Idempotency-Replayed: true` or a dedicated status field to let clients know an old result was returned. This is a **product convention**, not a mandatory standard header. If used, document it clearly and avoid leaking user/tenant state via response differences.

## 15. Client Retry Policy: Do Not Blindly Retry Every Error

Server-side idempotency makes retries safer, yet clients still need a **bounded retry policy** to prevent storms, avoid overloading providers, or avoid leaving requests pending indefinitely.

Suggested classification:

| Situation | Should POST be retried? | Approach |
| --- | --- | --- |
| Network timeout, connection reset, unknown outcome | Usually **yes**, if endpoint has an idempotency contract | Keep key, re-sign fresh attempt, or query operation status |
| `503` or transient 5xx error | Possibly, with limits and backoff | Respect `Retry-After` when present |
| `429` | Possibly, per rate limits | Backoff or `Retry-After` |
| `409` because **in progress** | Do not create a new intent | Poll status or retry same key after delay per contract |
| `409` because **fingerprint conflict** | **Do not retry same key with altered payload** | Fix client bug or create a legitimately new intent |
| `400` invalid input | Usually **no** | Fix request; do not blindly resend |
| `401` invalid HMAC/timestamp | Do not blindly retry with broken credentials | Diagnose key/clock/canonicalization; re-sign only if policy allows |
| `403` missing permission | No | Authorization problem, not a transient error |
| Terminal business failure (quota exceeded, disallowed state) | Domain-dependent, usually no auto-retry | Check contract; do not double-charge |
| Uncertain whether provider charged | Do not send a new operation without reconciling | Rely on idempotency status + provider ID |

### 15.1. Exponential Backoff and Jitter

A common retry policy uses increasing backoff and random jitter:

```text
attempt 1: immediate
attempt 2: after base delay, with jitter
attempt 3: longer delay, with jitter
...
stop at maximum attempts or deadline
```

Java 17 example returning illustrative delay, **without sleeping or networking**:

```java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class BackoffPolicy {
    private BackoffPolicy() {}

    public static Duration fullJitterDelay(
            int retryIndex, long baseMillis, long capMillis) {
        if (retryIndex < 0 || retryIndex > 30
                || baseMillis <= 0 || capMillis <= 0) {
            throw new IllegalArgumentException("Bad retry policy");
        }
        long multiplier = 1L << retryIndex;
        long upper;
        if (baseMillis > Long.MAX_VALUE / multiplier) {
            upper = capMillis;
        } else {
            upper = Math.min(capMillis, baseMillis * multiplier);
        }

        if (upper == Long.MAX_VALUE) {
            throw new IllegalArgumentException("capMillis too large");
        }
        long delay = ThreadLocalRandom.current()
                .nextLong(upper + 1L);
        return Duration.ofMillis(delay);
    }
}
```

**Helper limits:** the code rejects configurations that would overflow `upper + 1L`; production should still cap `capMillis` to a reasonable business bound (e.g., a few minutes). `ThreadLocalRandom` here is used solely for **retry jitter**, **never** for cryptographic `X-Nonce` values.

If the server sends `Retry-After`, the client must parse and apply it alongside rate limits and the overall deadline. Never loop infinitely or fire thousands of requests simultaneously when all clients retry in lockstep.

### 15.2. Deadlines and Retry Semantics

Clients should enforce an **end-to-end deadline**. For example, if a payment API has not resolved an outcome after several tries or 30 seconds, the client can transition to **pending/reconciliation** instead of spawning a new intent.

Even if a connection drops before the client is certain the request went out on the wire, never assume the server received nothing; idempotency keys exist precisely for this uncertainty zone.

## 16. Java 17 Example: Creating Signed Retries with the Same Idempotency-Key

This example illustrates a backend Java client creating a stable payment intent, then taking a fresh timestamp and nonce on every attempt. The code fixes URI/Content-Type to stay focused on retries; production signers must compute the canonical request from the **exact data being sent** and manage keys via a secret manager.

### 16.1. Intent Data Unchanged Across Attempts

```java
import java.nio.charset.StandardCharsets;

record PaymentIntent(
        String merchantId,
        String orderId,
        long amountMinor,
        String currency,
        String idempotencyKey) {}

PaymentIntent intent = new PaymentIntent(
        "m-42", "O-42", 250000L,
        "VND", "PAY-O42-20261128");

// Serialize ONLY once in this example, so the exact body bytes
// are hashed and sent via HttpClient.
byte[] bodyBytes = (
        "{\"orderId\":\"O-42\",\"amountMinor\":250000,"
      + "\"currency\":\"VND\"}"
).getBytes(StandardCharsets.UTF_8);
```

In production, the intent and idempotency key should be durably persisted before starting HTTP calls. If re-serialized on another attempt, the signer must sign the **new body bytes**; the idempotency fingerprint can remain matching only if semantics remain equivalent under the contract.

### 16.2. A Helper Creating an HMAC Signature with Signed Idempotency-Key

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class PaymentPostSignerV1 {
    private PaymentPostSignerV1() {}

    public static String sign(
            byte[] secret,
            byte[] bodyBytes,
            String clientId,
            String keyId,
            String timestamp,
            String nonce,
            String idempotencyKey)
            throws GeneralSecurityException {

        Objects.requireNonNull(secret);
        Objects.requireNonNull(bodyBytes);

        if (secret.length == 0
                || clientId == null
                || !clientId.matches("[A-Za-z0-9._-]{1,80}")
                || keyId == null
                || !keyId.matches("[A-Za-z0-9._-]{1,80}")
                || timestamp == null
                || !timestamp.matches("[1-9][0-9]{0,11}")
                || nonce == null
                || !nonce.matches("[A-Za-z0-9_-]{22}")
                || idempotencyKey == null
                || !idempotencyKey.matches(
                        "[A-Za-z0-9._:-]{1,128}")) {
            throw new IllegalArgumentException(
                    "Invalid signing metadata");
        }

        String digest = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(bodyBytes));

        String canonical = String.join("\n",
                "HMAC-SHA256-PAYMENT-V1",
                "POST",
                "/v1/payments",
                "merchantId=m-42",
                "content-type:application/json",
                "x-client-id:" + clientId,
                "x-key-id:" + keyId,
                "x-timestamp:" + timestamp,
                "x-nonce:" + nonce,
                "idempotency-key:" + idempotencyKey,
                digest);

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));

        byte[] tag = mac.doFinal(
                canonical.getBytes(StandardCharsets.UTF_8));

        return Base64.getEncoder().encodeToString(tag);
    }
}
```

**Example constraints:** path/query are **hardcoded**; the code only demonstrates signing `POST /v1/payments?merchantId=m-42`. Do not use this class to sign arbitrary other requests or drop query/path when adapting. The verifier must validate the actual received raw body bytes, signed headers, canonical nonce format, timestamp window, and HMAC under the **exact same version** before passing the operation to the idempotency handler.

### 16.3. Generating Each Attempt and Building a Java HttpRequest

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Base64;

final class PaymentAttemptFactory {
    private final SecureRandom secureRandom = new SecureRandom();

    HttpRequest createAttempt(
            PaymentIntent intent,
            byte[] stableBodyBytes,
            byte[] secret,
            String clientId,
            String keyId) throws Exception {

        String timestamp = Long.toString(
                Instant.now().getEpochSecond());

        byte[] nonceBytes = new byte[16];
        secureRandom.nextBytes(nonceBytes);
        String nonce = Base64.getUrlEncoder()
                .withoutPadding().encodeToString(nonceBytes);

        String signature = PaymentPostSignerV1.sign(
                secret, stableBodyBytes, clientId, keyId,
                timestamp, nonce, intent.idempotencyKey());

        return HttpRequest.newBuilder(URI.create(
                "https://api.example.test"
              + "/v1/payments?merchantId=m-42"))
                .header("Content-Type", "application/json")
                .header("X-Client-Id", clientId)
                .header("X-Key-Id", keyId)
                .header("X-Timestamp", timestamp)
                .header("X-Nonce", nonce)
                .header("Idempotency-Key",
                        intent.idempotencyKey())
                .header("X-Signature", signature)
                .POST(HttpRequest.BodyPublishers.ofByteArray(
                        stableBodyBytes))
                .build();
    }
}
```

Each call to `createAttempt` generates a **fresh timestamp/nonce/signature** while reusing the **same `intent.idempotencyKey()`**. Callers must keep `stableBodyBytes` immutable between hashing and HTTP transmission. If the body could mutate, clone it and pass the snapshot to the publisher.

**Never send from a browser using a backend shared secret:** long-lived shared secrets cannot stay secret in public JavaScript; sign on a trusted backend or via a BFF. Use `SecureRandom` for nonces, never `ThreadLocalRandom`.

### 16.4. Why Not Auto-Retry the Old HTTP Client Request Object?

If an HTTP library or HTTP filter retries the **exact already-signed request object** after a timeout, the timestamp and nonce are reused. The server's anti-replay guard will reject it if the first attempt was already accepted.

When using retry middleware, **signing must run anew on every actual attempt**, after middlewares have finalized method/URI/body/headers per contract. Never invoke the signer once and let the HTTP transport replay those stale bytes multiple times.

## 17. Security & Authorization: Never Let Idempotency Leak Data

A guessable key must never let one client retrieve another client's result. Before retrieving a cached response:

1. **Verify HMAC, timestamp, and nonce** of the current attempt.
2. Look up the active secret and establish the **authenticated principal**.
3. Check **authorization** on the actual merchant/resource.
4. Resolve scope `(principal, operation, idempotencyKey)`.
5. Compare the fingerprint to block key reuse with a different payload.
6. Only then return the cached business result or processing status.

**Never** design an unauthenticated endpoint `GET /idempotency/{key}` that returns payment results given only the key; authenticate and authorize it just like every other API.

### 17.1. Key Rotation and Idempotency Scope

If a merchant rotates its secret from `key-old` to `key-new`, retries of the same business intent **must use the same idempotency key**, even though `X-Key-Id` and the HMAC signature change.

Idempotency scope should use the **stable authenticated principal/merchant identity**, not the signing key ID, to differentiate intents. If the scope were `(clientId,keyId,idempotencyKey)`, retrying under a new key could create a duplicate operation — defeating the goal.

The key resolver must still reject **revoked keys** under current policy. A cached response must never become a bypass for an invalid HMAC or a revoked key.

### 17.2. Cross-Tenant Key Reuse

Two different merchants can coincidentally use the same `Idempotency-Key`:

```text
merchant m-42 + key PAY-O42 -> payment A
merchant m-99 + key PAY-O42 -> payment B
```

Those are two separate scopes, provided the business contract allows it. However, if client `m-42` sends a forged request targeting merchant `m-99`, the server must **enforce authorization** before reading or creating an operation in `m-99`'s scope.

### 17.3. Replay Key TTL and Idempotency TTL Are Two Different Clocks

| State store | What it holds | What drives its TTL? |
| --- | --- | --- |
| **Replay nonce store** | `(principal, nonce)` | Timestamp acceptance window + clock skew margin |
| **Idempotency store** | `(principal, operation, business key)` | Client retry horizon + processing/reconciliation time + retention policy |
| **Business transaction ledger** | Payment/order ID, financial outcome | Business, accounting, and legal policies; may be very long |

Do not set idempotency TTL to **300 seconds** merely because the HMAC timestamp window is 300 seconds. A client may need to retry a payment minutes or hours later due to network issues or provider reconciliation; if the idempotency record expires too soon, the old key looks brand new and risks double execution.

### 17.4. Terminal Outcomes and Sensitive Data

If caching response JSON, minimize fields, encrypt sensitive data at rest where appropriate, enforce ACLs, purge per retention policy, and never return data to a caller that lost permissions.

Never log full HMAC secrets, replayable signatures, or payment card details. You may log request IDs and redacted hashes/key IDs if allowed by policy.

## 18. Gateways, Load Balancers, and Infrastructure Auto-Retries

Even when a client issues no retry, a **proxy/gateway/service mesh** can resend a request if an upstream connection breaks. For side-effecting POSTs, any **automatic transport-level retry** must be evaluated carefully.

```text
Client HMAC-signed POST
  -> CDN/WAF
  -> API Gateway
  -> Service mesh (may retry)
  -> HMAC verifier
  -> Idempotency DB
  -> Payment service / provider
```

| Situation | Risk | Control |
| --- | --- | --- |
| Gateway retries exact signed POST | Reuses old nonce if first attempt was already reserved | Disable blind retries, or design retry/re-signing at trusted boundaries |
| Proxy alters path/query before verifier | HMAC fails or signs wrong target | Verify at ingress before rewrite, or preserve trusted canonical target |
| Proxy reformats JSON | Body hash changes | Hash exact received bytes; never rewrite after signing |
| Gateway strips `Idempotency-Key` | Cannot identify business operation | Preserve signed headers; reject if missing |
| Gateway injects idempotency key after signing | Missing from client's MAC input | Generate key **before** signing or use an explicit gateway contract |
| Duplicate `Idempotency-Key` headers | Proxy/app pick different values | Reject duplicates before merging |
| Load balancer routes retry to another node | Local map lacks the key | Shared DB/store with unique atomic claims |
| Queue delay ages out timestamp | HMAC attempt exits freshness window | Sign close to dispatch time where secrets live |
| CORS preflight `OPTIONS` | Browser does not sign business requests | Handle preflight under separate CORS policy |
| Multi-region eventual consistency | Two regions both claim same key | Strong conditional writes/ownership/fencing or narrow guarantees |

### 18.1. HMAC Verification and Idempotency Must Align with Trust Boundaries

A common architecture:

```mermaid
flowchart TD
    A[HTTP request from Internet] --> B[Gateway validates headers and request limits]
    B --> C[HMAC verifier checks timestamp/nonce/signature]
    C --> D{Valid?}
    D -- No --> X[Reject]
    D -- Yes --> E[Authenticated principal]
    E --> F[Authorization + business validation]
    F --> G[Idempotency claim under DB unique constraint]
    G --> H{Intent exists?}
    H -- Yes, same fingerprint --> I[Return cached/pending business result]
    H -- Yes, different fingerprint --> J[Reject conflict]
    H -- No --> K[Create payment + outbox atomically]
    K --> L[Business worker / provider / reconciliation]
```

If the gateway verifies and reserves the nonce before forwarding to the backend, the backend must receive a **trusted identity assertion** over a protected internal channel, never trusting an internet-supplied `X-Authenticated-Client`. It also must not re-reserve the **same nonce** in the same replay scope, or it will reject the valid forwarded request as a self-replay.

## 19. Testing POST Retries: Unit, Concurrency, and Failure Injection

Do not stop at testing "two POSTs with the same key return the same JSON." Separate **attempt authentication** from **business deduplication**.

### 19.1. Unit Test for Fingerprint

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class PaymentFingerprintV1Test {
    @Test
    void sameIntentHasSameFingerprint() throws Exception {
        var a = PaymentFingerprintV1.of(
                "m-42", "O-42", 250000L, "VND");
        var b = PaymentFingerprintV1.of(
                "m-42", "O-42", 250000L, "VND");

        assertEquals(a, b);
    }

    @Test
    void changedAmountOrMerchantChangesFingerprint()
            throws Exception {
        var original = PaymentFingerprintV1.of(
                "m-42", "O-42", 250000L, "VND");

        assertNotEquals(original,
                PaymentFingerprintV1.of(
                        "m-42", "O-42", 999999L, "VND"));

        assertNotEquals(original,
                PaymentFingerprintV1.of(
                        "m-99", "O-42", 250000L, "VND"));
    }
}
```

A fingerprint test does not prove at-most-once business effects. It only verifies stability and sensitivity to the fields selected in that fingerprint version.

### 19.2. Concurrency Test for Atomic Claim

A fake repository using `ConcurrentHashMap.putIfAbsent` can test the idea within **one JVM**:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class IdempotentClaimConcurrencyTest {

    @Test
    void onlyOneAttemptClaimsAnIntent() throws Exception {
        ConcurrentMap<String, Boolean> claims =
                new ConcurrentHashMap<>();

        int contenders = 32;
        ExecutorService pool =
                Executors.newFixedThreadPool(contenders);
        CountDownLatch start = new CountDownLatch(1);
        AtomicInteger started = new AtomicInteger();

        try {
            var futures = new java.util.ArrayList<Future<?>>();
            for (int i = 0; i < contenders; i++) {
                futures.add(pool.submit(() -> {
                    start.await();
                    boolean won = claims.putIfAbsent(
                            "m-42|CREATE_PAYMENT|PAY-O42",
                            true) == null;
                    if (won) started.incrementAndGet();
                    return null;
                }));
            }
            start.countDown();
            for (Future<?> future : futures) future.get();

            assertEquals(1, started.get());
        } finally {
            pool.shutdownNow();
        }
    }
}
```

**Note:** this `ConcurrentHashMap` is neither durable nor shared across pods. Production tests must run **multiple API instances hitting the same database**, genuinely racing `INSERT`s against the unique constraint, confirming **one** business operation is created and all losing attempts read the proper record.

### 19.3. Testing Across HMAC Nonce and Idempotency

Simulate two attempts targeting the same key `PAY-O42`:

```text
Attempt #1:
  Idempotency-Key = PAY-O42
  timestamp = T1
  nonce = N1
  signature = HMAC(... T1, N1, PAY-O42, body ...)
  -> HMAC OK; reserve N1; claim K -> STARTED; create payment P-42

Attempt #2:
  Idempotency-Key = PAY-O42
  timestamp = T2
  nonce = N2
  signature = HMAC(... T2, N2, PAY-O42, body ...)
  -> HMAC OK; reserve N2; read K -> COMPLETED; return P-42

Attacker copies Attempt #1:
  Idempotency-Key = PAY-O42
  timestamp = T1
  nonce = N1
  signature = S1
  -> replay store rejects before business handler
```

Both **Attempt #2** and the **replay** share the exact same idempotency key. The difference is **whether the HMAC nonce is valid and unused or already used**, demonstrating that the two mechanisms cannot replace each other.

### 19.4. Testing Signed Idempotency-Key and Fresh Signatures per Retry

This test focuses on the difference between **stable business identity** and **per-attempt authentication**. Two retries with the same key but fresh timestamp/nonce must produce different signatures; if the key is modified after signing, the expected signature also differs. An all-`A` nonce is **encoding fixture data**, never for production.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class PaymentPostSignerV1Test {
    private static final byte[] SECRET = (
            "0123456789abcdef0123456789abcdef"
    ).getBytes(StandardCharsets.US_ASCII);

    private static final byte[] BODY = (
            "{\"orderId\":\"O-42\",\"amountMinor\":250000,"
          + "\"currency\":\"VND\"}"
    ).getBytes(StandardCharsets.UTF_8);

    private static String sign(String timestamp, String nonce,
                               String idempotencyKey)
            throws Exception {
        return PaymentPostSignerV1.sign(
                SECRET, BODY, "client-42", "key-2026-11",
                timestamp, nonce, idempotencyKey);
    }

    @Test
    void sameIntentNewAttemptUsesNewMac() throws Exception {
        String first = sign("1795856400",
                "AAAAAAAAAAAAAAAAAAAAAA", "PAY-O42");
        String retry = sign("1795856401",
                "AAAAAAAAAAAAAAAAAAAAAQ", "PAY-O42");

        assertNotEquals(first, retry);
        // Both select the same business idempotency key.
    }

    @Test
    void changingIdempotencyKeyChangesSignature() throws Exception {
        String original = sign("1795856400",
                "AAAAAAAAAAAAAAAAAAAAAA", "PAY-O42");
        String tampered = sign("1795856400",
                "AAAAAAAAAAAAAAAAAAAAAA", "PAY-O43");

        assertNotEquals(original, tampered);
        // Verifier must never accept the old signature
        // when Idempotency-Key was altered after signing.
    }
}
```

These assertions verify **signed-data binding and MAC changes**, not that a database performs atomic claims. That is why concurrency and integration tests in the next section remain essential.

### 19.5. Integration Testing Matrix

| ID | Scenario | Expectation |
| --- | --- | --- |
| I01 | First POST with key K1 and fingerprint F1 | One operation created |
| I02 | Retry K1/F1 with new timestamp/nonce/signature | Returns result/pending; no extra payment created |
| I03 | Retry K1 with different fingerprint F2 | Conflict; old result untouched |
| I04 | Retry K1 keeping old nonce | Anti-replay rejects |
| I05 | Alter `Idempotency-Key` keeping old signature | HMAC mismatch |
| I06 | POST missing key when endpoint requires it | Input rejected |
| I07 | Empty, oversized, or control-char key header | Rejected |
| I08 | Duplicate `Idempotency-Key` differing in case | Rejected at ingress |
| I09 | Two concurrent POSTs with same scope/K/F | Unique claim elects one winner |
| I10 | Two POSTs with same K, different principals | Two separate scopes; no cached result leak |
| I11 | Same principal, colliding K, different operations | Separated per operation scope contract |
| I12 | Crash after DB claim before enqueue | Recovery/outbox handles it; no phantom operation |
| I13 | Crash after business commit before response | Retry receives old result |
| I14 | Crash after provider charge before DB update | Reconcile; no blind second charge |
| I15 | Provider timeout with unknown outcome | Keep uncertain state, query provider |
| I16 | Worker retries outbox event multiple times | Provider/idempotent consumer creates no duplicates |
| I17 | HMAC key rotates A to B, idem key unchanged | Reads same intent; revoked old key rejected |
| I18 | Cached response belongs to another merchant | Authorization/scope rejects |
| I19 | API gateway retries exact signed request | No extra side effect; nonce reuse caught |
| I20 | Proxy alters method/URI/body/idempotency key | HMAC fails when field is signed |
| I21 | DB idempotency store timeout | Fail closed or return uncertain status; no charge |
| I22 | Idem record expires before retry horizon | Test detects premature re-creation risk |
| I23 | Key reuse after expiry | Behavior per contract; business constraints guard duplicates |
| I24 | `429` with `Retry-After` | Client backs off within retry budget |
| I25 | `409` due to `IN_PROGRESS` | Client keeps key, waits/polls |
| I26 | `409` due to fingerprint conflict | Client stops retrying verbatim and diagnoses |
| I27 | Semantically same JSON with different whitespace | Follows published semantic/raw fingerprint policy |
| I28 | Duplicate JSON fields, different numeric representations | Parser/fingerprint has clear policy, avoiding ambiguity |
| I29 | Different `orderId` with same key | Fingerprint conflict |
| I30 | Idempotency key included in canonical HMAC | Signed-header test verifies |
| I31 | Nonce replay TTL expires too early | Security test catches replay gap |
| I32 | Retries across eventually consistent regions | Tests conflicts/races and guarantee bounds |
| I33 | `PROCESSING` lease recovery with two workers | Fencing/CAS prevents stale worker from committing |
| I34 | Query cached result after losing permission | Authorization denies |
| I35 | Replayed response contains PII | Never leaked to another principal; retention enforced |
| I36 | Idempotency record gone while payment row remains | Business unique constraint / reconciliation prevents double charge |

**Priority:** first test **correct business outcomes** on retries after unknown outcomes, **atomic claims**, **fingerprint conflicts**, **fresh HMAC nonces**, and **authorization**. Then add fault injection for DB, provider, gateway, and multi-region setups.

### 19.6. Tests Should Not Rely on Multi-Hour `Thread.sleep`

Idempotency TTL may be 24 hours or more. Unit tests use a fake or injected clock to advance time; integration tests need some real TTL cases while testing expiry logic separately. Never wait out real multi-hour TTLs in every CI run.

## 20. Common Design Flaws and Code Review Checklist

| Anti-pattern | Why dangerous? | Fix |
| --- | --- | --- |
| "POST is idempotent by default" | Retries can create new resources | Design an explicit idempotency contract |
| Retries generate a new idempotency key | Server treats as a new intent | Keep the key for the same intent |
| Retries reuse timestamp/nonce/signature | Anti-replay may reject | Re-sign every attempt |
| Omitting `Idempotency-Key` from signature | Attacker can alter business intent selector | Include key in signed headers |
| Key unique only per HMAC key ID | Rotation splits the intent | Scope by principal/operation |
| Storing key without storing fingerprint | Key reuse with changed amount undetected | Fingerprint request semantics |
| Using only raw body hash as intent identity | Two valid intents with same body wrongly merged | Use a separate stable idempotency key |
| `SELECT` then `INSERT` without constraint | Race between 2 pods | Unique atomic claim |
| Using `synchronized` alone | Does not synchronize multiple JVMs | Database / strongly consistent store |
| Calling provider before claiming idempotency | Timeout/race causes duplicate charges | Claim/ledger first, stable provider ID |
| Marking `COMPLETED` before business commit | Cached result claims success without transaction | Atomic state transition/transaction |
| Returning `FAILED` on all timeouts and recharging | Provider may have processed it | `UNKNOWN_OUTCOME` and reconciliation |
| Re-charging when `PROCESSING` lease expires | Old worker/provider may still be running | Fencing, outcome query, idempotent provider |
| Setting idem TTL equal to nonce TTL | Long-lived retries treated as new operations | Retention matching business retry horizon |
| Returning cached response without permission check | Leaks other tenants' data | AuthN/AuthZ before lookup/result |
| Bypassing key check on database errors | Fail-open causes double charges | Never run side effects when ledger is uncertain |
| Gateway blindly retrying POSTs | Can replay old nonces or double-send | Adjust gateway retry policy |
| Not protecting payload with HMAC | Body can be altered while keeping same key | HMAC canonical raw body/hash; fingerprint separately |
| Promising "exactly once" just from a header | Does not solve distributed external effects | Outbox/constraints/reconciliation |
| Using `ThreadLocalRandom` for HMAC nonces | Not a CSPRNG | `SecureRandom` |

### 20.1. Checklist for Reviewing a PR Adding POST Retries

A reviewer should verify in order: **contract**, **scope**, **authentication**, **claim atomicity**, **fingerprint**, **business state**, **retry policy**, and **failure recovery**.

- [ ] Endpoint specifies clearly which POSTs are retryable via an idempotency key.
- [ ] Client generates and persists the idempotency key **once per intent**.
- [ ] Every HTTP attempt carries a **fresh timestamp, nonce, and HMAC signature**.
- [ ] `Idempotency-Key` is signed whenever it affects request semantics.
- [ ] Server validates key format and rejects duplicate headers.
- [ ] Server verifies HMAC + nonce before using the key for business decisions.
- [ ] Authorization is checked on the authenticated principal/resource before returning cached results.
- [ ] Key scope stays stable across key rotation and fits tenancy rules.
- [ ] Fingerprint is versioned and includes all fields affecting side effects.
- [ ] Same key with a different fingerprint **is rejected**, never silently returning cached success.
- [ ] Claim is an **atomic unique operation**, not separate `exists`/`put` calls.
- [ ] Recovery handles crashes between claim and enqueue/commit.
- [ ] External providers have stable operation references/idempotency or reconciliation.
- [ ] `PROCESSING`/`UNKNOWN_OUTCOME` are never treated as "safe to charge again."
- [ ] Idempotency TTL covers the retry horizon; nonce TTL is computed independently.
- [ ] Datastore/provider errors are never caught and swallowed to let business execution proceed.
- [ ] Integration tests cover concurrency, post-commit timeouts, restarts/failovers, and gateways.
- [ ] Monitoring/logging protect secrets, signatures, and payment data.

## 21. Practical Exercise: Building a Safely Retryable Payment POST API

You are designing a backend-to-backend API for a payment system. Clients send `POST /v1/payments`, signed with HMAC-SHA-256 plus timestamp/nonce, and may time out after the server commits. The system runs across multiple API instances, a relational database, and an external payment gateway.

**Questions:**

1. Why do two POSTs with identical bodies not automatically guarantee a single business effect?
2. Why is a client timeout insufficient proof that the server did not create the payment?
3. When retrying the same intent, how should `Idempotency-Key`, `X-Timestamp`, `X-Nonce`, and `X-Signature` be kept or changed?
4. Why must anti-replay block a verbatim copy of a request while allowing a freshly signed retry?
5. Should an idempotency key act as a secret or authentication token? Why?
6. Why should `Idempotency-Key` be included in the HMAC canonical request?
7. If the same key `PAY-O42` is retried with amounts `250000` and `999999`, what must the server do?
8. If JSON bytes differ only by whitespace while business semantics match, how do the two fingerprint options handle it?
9. Why is `if (!exists(key)) { charge(); save(key); }` unsafe across two API nodes?
10. What does a database unique constraint guarantee, and what does it **not** automatically guarantee for an external provider?
11. Propose a state machine for `PROCESSING`, `COMPLETED`, `TERMINAL_FAILURE`, and `UNKNOWN_OUTCOME`.
12. If the provider charged successfully yet the response to the worker was lost, how do you handle retries without blind double-charging?
13. The idempotency key works for 24 hours while nonces have a TTL of only a few minutes. Why do the two TTLs differ?
14. When a client switches HMAC keys during rotation, should it change the idempotency key of an existing payment intent?
15. Two different merchants happen to use the same idempotency key; how should the scope be designed?
16. What problems can occur if a gateway retries an already HMAC-signed request verbatim?
17. A request has a valid HMAC and valid idempotency key, yet the caller lacks permission on the requested merchant. Can the cached payment response be returned?
18. Why might `409` indicate either **in-progress** or a **fingerprint conflict**, and how must clients distinguish them per contract?
19. Write a concurrency test sending **32 POSTs with the same key and fingerprint** across two or more API instances, verifying payment row count and provider call count.
20. Design a fault-injection test at "DB commit succeeded, client never received response," stating expected retry behavior and final outcome.

**Answer guide:** (1) POST is not idempotent by default; (2) response can be lost after commit; (3) keep Idempotency-Key, change timestamp/nonce/signature; (4) anti-replay blocks used nonces, fresh retries use fresh nonces; (5) keys do not prove identity; (6) prevents tampering with operation selector after signing; (7) fingerprint conflict, reject; (8) raw fingerprint may differ, semantic fingerprint can match if contract defines it; (9) check-then-insert race; (10) establishes one claim/representative row, does not solve unknown provider outcomes; (11) store state durably and do not blindly rerun; (12) reconcile using stable provider reference; (13) nonce tracks timestamp window, idem key tracks business retry horizon; (14) no, scope by principal; (15) `(principal,operation,key)`; (16) old nonce replay or double-send; (17) no, authorization is mandatory; (18) distinct error codes/bodies per domain contract; (19) unique claim, no duplicate effects; (20) client retries same key with new signature and receives the committed result.

## 22. Summary

**POST and retries** is the problem of **preserving one business intent across multiple HTTP transmission attempts**. POST is not inherently idempotent; if the server treats every delivery as a new operation, timeouts and retries can create duplicate payments or transactions.

In systems using HMAC request authentication, **every attempt must carry a fresh timestamp, fresh nonce, and fresh signature**, while the **`Idempotency-Key` of the same business intent stays unchanged**. Anti-replay governs **HTTP transmissions**; idempotency governs **business side effects**. The key should be signed in the canonical request, scoped by principal/operation stably across key rotation, and bound to a fingerprint to detect reuse with altered payloads.

On the server side, you need **atomic unique claims**, durable processing states, transactions/outbox, reconciliation for **unknown provider outcomes**, proper retention, authorization checks before returning cached results, and **fail-closed** behavior when state cannot be determined. Gateways and proxies must neither break the canonical request nor blindly retry POSTs. Correctness must be proven with **unit tests, multi-node concurrency, fault injection, provider reconciliation, and authorization tests**, rather than merely checking whether two HTTP responses look alike.

A reliable system combines **HMAC + timestamp/nonce anti-replay + `Idempotency-Key` + atomic business ledger + key rotation + authorization + retry policies**. These mechanisms complement one another; no single mechanism replaces the rest.
