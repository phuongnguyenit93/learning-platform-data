# Client-Side Idempotency: Safely Retrying Commands Under HMAC Request Authentication

## 1. Why Does a Client Need Idempotency?

Suppose an application calls a payment creation API:

```http
POST /v1/payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: 5c4dc2ca-c902-477f-b38f-8a4ca6c43e41
X-Key-Id: merchant-a-2026-11
X-Signature-Version: hmac-idem-v1
X-Timestamp: 2026-11-28T09:59:00Z
X-Nonce: 2QPBtoWEFdpx7YIl2lXAp1HV90mD5RGf
X-Signature: <64 lowercase hex characters>

{"account":"A123","amount":150000,"currency":"VND"}
```

The server created the payment successfully, yet the response was lost due to a dropped connection. The client **cannot distinguish** "server never received the request" from "server committed but failed to reply." If the application resends the same POST as a brand-new operation, the customer could be charged twice.

**Client-side idempotency** is the discipline where the **client generates and retains a stable idempotency key for a single business intent (logical operation)** across all send attempts. The server uses that key to recognize a **request re-attempting the same operation**, compare payload and processing state, and avoid creating a second side effect.

The **Client-Side Idempotency** lesson belongs to the **Idempotency** chapter in `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module covers designing HTTP request authentication using **HMAC with a shared secret**, signing a canonical request from method, URI, headers, or body per contract; verifying signatures, preventing replay with timestamp/nonce, managing key rotation, testing proxies/gateways, and distinguishing **authentication** from **authorization**. Accordingly, this lesson explains both the **client's responsibilities during retries** and the **server-side idempotency contract** when every HTTP attempt must carry a valid HMAC signature.

### Learning Objectives

- Distinguish **logical operation**, **HTTP attempt**, **idempotency key**, **HMAC nonce**, and **tracing request ID**.
- Generate client-side keys **once per business intent**, persist them durably across retries/restarts, and never share them across distinct operations.
- Keep the idempotency key and business payload unchanged on retry, while **generating a fresh timestamp, nonce, and HMAC signature** for every HTTP attempt.
- Design contracts so the server binds the idempotency key to the **authenticated caller, route/operation, and request fingerprint**, handling duplicates atomically.
- Handle timeouts, in-progress requests, lost responses, differing payloads with the same key, expired TTLs, and committed side effects whose results were not yet saved.
- Test Java 17+, proxies/gateways, caches/replay stores, and the difference between authentication and authorization.

## 2. Two Different "Non-Repetition" Layers: Nonces and Idempotency Keys

With HMAC request authentication, a request with a **valid signature** can still be replayed verbatim within the timestamp window. The module uses **timestamp and nonce**, HMAC-signed, to stop replays of authenticated requests.

Yet when a client wants a **valid retry** after a timeout, it must sign a new HTTP request. A fresh nonce passes the replay cache, while the **old idempotency key** tells the server the business intent remains the same.

| Property | HMAC nonce | Client-side idempotency key |
| --- | --- | --- |
| Unit identified | **One signed HTTP request attempt**. | **One logical operation** such as "create payment P". |
| Who creates it? | Client / signer, usually via CSPRNG. | Client / application, when forming the business intent. |
| On retry after timeout | **Create a fresh nonce**, fresh timestamp, fresh HMAC. | **Keep the old key** for the same operation. |
| Server storage scope | Replay cache by credential/scope + nonce. | Idempotency store by caller/scope + key. |
| Goal | Block resending an already-accepted signed request. | Prevent executing the **same business action** multiple times. |
| TTL | Covers timestamp window + future skew + margin. | Per business contract, typically much longer than nonce TTL. |
| Success condition | Atomic nonce claim after HMAC/freshness. | Atomic operation reserve/commit, fingerprint match, and state/result. |

These two concepts are not interchangeable:

```text
Attempt 1: logical operation O1, idemKey=I1, nonce=N1,
           timestamp=T1, signature=S1
Attempt 2: logical operation O1, idemKey=I1, nonce=N2,
           timestamp=T2, signature=S2    <- safe retry

Attempt 3: logical operation O2, idemKey=I2, nonce=N3,
           timestamp=T3, signature=S3    <- new action
```

`S1` and `S2` normally **differ** because timestamp/nonce changed; the idempotency key is **identical**. The server is allowed to authenticate both HTTP attempts, yet executes intent O1 **at most once** within the guarantee bounds of the idempotency contract.

### HTTP POST Does Not Become Idempotent Automatically

Under HTTP semantics, methods like `GET` and `PUT` carry idempotent properties by method definition, whereas **`POST` is not idempotent by default**. Adding an `Idempotency-Key` to a POST **does not magically make the server safe**: both client and server need a corresponding **contract and backend implementation**. Likewise, do not assume GET/PUT are automatically immune to all retry bugs, auth issues, unintended side effects, or flawed application logic.

## 3. What Does "Client-Side" Mean in Terms of Who Owns What?

The client is responsible for **initiating and maintaining a stable identifier for a business intent**. The server is responsible for **enforcing the guarantee** via stateful data and transactions.

<escape>**Client responsibilities:**</escape>

1. When the user confirms "Create this payment," generate **one random UUID** or opaque key with sufficient entropy/uniqueness.
2. Bind the key to the **logical operation ID and immutable payload**, persisting it in appropriate durable storage (client database, outbox, durable job record; context-dependent).
3. On every HTTP attempt for the same operation, send **the exact same `Idempotency-Key`**.
4. On every attempt, generate a **fresh timestamp and nonce**, rebuild the canonical request, and compute HMAC over the **same business body bytes**.
5. When a response is unclear, apply a **bounded retry policy**, backoff/jitter, deadlines, and a business status-lookup channel if available.
6. Never silently change payload/route/merchant/currency while keeping the old key; if it is a different intent, create a new operation and a new key.

<escape>**Server responsibilities:**</escape>

1. Verify HTTP/HMAC, timestamp, nonce, and credential status/scope; never trust a key merely because the client sent valid syntax.
2. Build the **idempotency scope from the authenticated identity** and operation, never solely from a caller-asserted header.
3. Compute the contract **request fingerprint** from method/route/payload or canonical business fields, with explicit versioning.
4. **Reserve the key atomically** so only one request earns permission to initiate side-effecting logic.
5. For the same scope/key/fingerprint, return the committed outcome or in-progress status per contract; for **same key with different fingerprint**, reject conflict.
6. Ensure idempotency state, business transactions, and responses **do not suffer races or inconsistency** across crashes, timeouts, deployments, and failovers.

### Idempotency Keys Are Not Authentication Tokens

A key is client-generated data sent over HTTP, **not a shared secret**, bearer token, API key, or proof of authorization. If a server lets callers retrieve payment results merely by knowing an idempotency key, cross-customer leakage can occur.

**The server must re-authenticate every retry**, check authorization, and look up outcomes strictly within the verified identity's scope. In this lesson's HMAC profile, the idempotency key must also **be included in the signed canonical request** so it cannot be tampered with in transit.

## 4. Lifecycle of a Client-Generated Idempotency Key

A key must live alongside the **intent** rather than an individual **HTTP request object**:

```mermaid
flowchart TD
    A["User confirms logical operation O1"] --> B["Create I1 once, persist with payload"]
    B --> C["Attempt 1: timestamp T1 + nonce N1 + HMAC S1"]
    C --> D{"Deterministic response received?"}
    D -->|Yes, terminal| E["Save outcome O1, stop retrying"]
    D -->|Timeout / connection dropped| F["Keep I1 and payload O1"]
    F --> G["Backoff/jitter + check deadline/status"]
    G --> H["Attempt 2: fresh T2 + N2 + S2, keep I1"]
    H --> D
    A --> I["New intent O2"]
    I --> J["Create new key I2"]
```

Example lifecycle in a mobile app:

```text
Local operation:
    operationId = "checkout-2026-00042"
    idempotencyKey = "5c4dc2ca-c902-477f-b38f-8a4ca6c43e41"
    payloadBytes = UTF8({"account":"A123","amount":150000,"currency":"VND"})
    status = PENDING

Attempt #1:
    timestamp = 2026-11-28T09:59:00Z
    nonce = N1
    signature = HMAC(secret, canonical(...I1, N1, T1, bodySHA256...))
    response = TIMEOUT

Attempt #2:
    timestamp = 2026-11-28T09:59:07Z
    nonce = N2
    signature = HMAC(secret, canonical(...I1, N2, T2, bodySHA256...))
    response = already-committed outcome of O1
```

**Never generate the key inside the HTTP retry function** if that function runs on every attempt: every retry would become a brand-new intent to the server. Create the key when the operation is formed, and store it on the persisted operation object.

### Two Symmetric Errors

- **New key for a retry of the same operation:** breaks idempotency, risking a second payment.
- **Reusing one key for a different operation:** server should catch the fingerprint mismatch and return conflict; if the server skips fingerprint checks, it may return the wrong cached result or skip a new operation.

Keys should be **opaque values** embedding no emails, account numbers, tokens, or secrets. A UUID v4 from a suitable random source is easy to implement; do not assume every client must use only UUID v4 if a contract specifies another format.

## 5. Client-Side Retry Rules

A safe retry policy is more than `while(true) send()`. Different outcomes demand different decisions:

| Attempt outcome | Reasonable client response |
| --- | --- |
| `201 Created` / terminal success response | Save result, stop retrying operation. |
| Timeout **before knowing whether server received it** | Treat outcome as **unknown**, keep idempotency key and payload; query status or retry with fresh nonce/time/signature. |
| Connection dropped after server committed | Retry same key so server returns stored result; never treat timeout as proof of non-commit. |
| `202 Accepted` / operation still running | Poll status endpoint or retry per contract and `Retry-After`; do not create a new operation. |
| `409 Conflict` or `422` for same key, different payload | **Never swap keys to "bypass the error"**; investigate logical operation/fingerprint bug. |
| `401` due to invalid HMAC/timestamp/nonce | Fix credential, UTC clock, signing, or issue fresh timestamp/nonce; never reuse old signature. |
| `403` missing permissions | Never blindly retry; fix permissions/authorization first. |
| Transient `429` or `503` | Backoff + jitter per policy, respect `Retry-After`, keep key for same operation. |
| `400` invalid schema/body | Fix request before creating a **new operation** if business content changed; never reuse keys carelessly. |

There is no mandatory rule saying "retry every 5xx": some errors are terminal, some are transient, and some timeouts happen **after commit**. Clients need an **overall timeout/deadline**, bounded attempt count, and a status lookup mechanism for workers/users when uncertain. Retries must **stay within the idempotency key's retention** or fall back to status queries; once a key expires, the server can no longer deduplicate the operation.

## 6. Illustrative HTTP and HMAC Contract: HMAC-IDEM-V1

To avoid mixing signing mechanics with idempotency, this lesson uses a **self-defined educational profile**: `hmac-idem-v1`. This profile is **not automatically compatible** with every API's signing format or arbitrary `Idempotency-Key` headers.

```http
POST /v1/payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: 5c4dc2ca-c902-477f-b38f-8a4ca6c43e41
X-Key-Id: merchant-a-2026-11
X-Signature-Version: hmac-idem-v1
X-Timestamp: 2026-11-28T09:59:00Z
X-Nonce: 2QPBtoWEFdpx7YIl2lXAp1HV90mD5RGf
X-Signature: <64 lowercase hex characters>

{"account":"A123","amount":150000,"currency":"VND"}
```

Mandatory profile clauses:

| Component | Rule |
| --- | --- |
| HTTP method/target | `POST`, raw target `/v1/payments`; never alter path/query when verifying. |
| Audience | `https://api.example.test` from trusted routing; never blindly trust client-declared `Host` or `X-Forwarded-Host`. |
| `Content-Type` | Exact single `application/json`; UTF-8 JSON body bytes, profile does not support `Content-Encoding`. |
| `Idempotency-Key` | Exact single field line, lowercase UUID v4 `8-4-4-4-12`; **HMAC-signed**. |
| `X-Key-Id` | Exact single field line; selects secret from credential store; verify active, scope, rotation. |
| `X-Signature-Version` | `hmac-idem-v1`; selects fixed algorithm/canonical schema, no downgrade. |
| `X-Timestamp` | UTC `YYYY-MM-DDTHH:mm:ssZ`, signed in canonical; max age 300s, future skew 30s. |
| `X-Nonce` | 24 random bytes, unpadded Base64URL, 32 chars, signed in canonical; **fresh nonce per attempt**. |
| `X-Signature` | Full 32-byte HMAC-SHA256 → 64 lowercase hex, single header; **do not include signature itself in canonical**. |
| Body | SHA-256 of **exact sent/received body bytes after stripping transfer framing, before parsing/reformatting**; handler uses the exact verified snapshot. |

Every signed field must appear on **exactly one field line** (case-insensitive name matching); missing, duplicate, CR/LF, or malformed values must be rejected at the HTTP adapter/ingress **before merging drops occurrence details**.

The canonical message consists of the following lines joined by **LF (0A)**, UTF-8 encoded, **with no trailing LF**:

```text
HMAC-IDEM-V1
POST
https://api.example.test
/v1/payments
content-type:application/json
idempotency-key:5c4dc2ca-c902-477f-b38f-8a4ca6c43e41
x-key-id:merchant-a-2026-11
x-signature-version:hmac-idem-v1
x-timestamp:2026-11-28T09:59:00Z
x-nonce:2QPBtoWEFdpx7YIl2lXAp1HV90mD5RGf
<64 lowercase hex characters of SHA-256(bodyBytes)>
```

The final line is a **placeholder** that must be replaced by the real body digest without `<`/`>` brackets. Signing:

```text
bodyDigestHex = lowercaseHex(SHA-256(bodyBytes))
canonical     = UTF8(linesJoinedByLF)
signatureHex  = lowercaseHex(HMAC-SHA256(sharedSecretBytes, canonical))
```

On retry, `Idempotency-Key` and `bodyDigestHex` **stay unchanged**, while the fresh `timestamp` and `nonce` cause **canonical text and signature** to change. The receiver must **verify HMAC on every attempt**; never treat "idempotency key already known" as a reason to skip authentication or anti-replay.

### Where Is the Idempotency Key Checked?

**After verifying credential/MAC/freshness/nonce**, the server holds a trusted identity to build the idempotency scope and look up the record. Policy may place authorization before or after idempotency lookup, yet **never return a sensitive cached response to an unauthorized caller**. For clarity, this lesson uses the flow:

```text
HTTP parsing -> canonical HMAC verification -> timestamp -> nonce claim
             -> verified identity -> authorization
             -> atomic idempotency lookup/reserve -> business commit
```

Steps before idempotency lookup must produce no business side effects. All retries must traverse proper authentication and permission checks, even if the operation already completed earlier.

## 7. Designing Idempotency Scope and Request Fingerprint

If the server uses **idempotency key alone** as a global primary key across callers, two customers accidentally or intentionally using the same value can interfere with each other. If it uses `X-Key-Id` in the scope, a client **rotating secrets to a new key ID** could resend the same payment and have it treated as a new operation.

Therefore, this lesson selects:

```text
identity = verifiedPrincipalId       // internal identity stable across key rotation
action   = "POST /v1/payments"        // trusted operation/route
key      = Idempotency-Key           // client-generated value, HMAC-signed

idempotencyRecordKey = (identity, action, key)
```

`verifiedPrincipalId` must come from the **verified credential**, never from `X-Tenant`, JSON `account`, or any self-asserted header. If one principal owns multiple independent projects/merchants, the contract may add a **verified business scope** for isolation. Keys must still be sufficiently random; scoping does not justify replacing random keys with guessable sequences.

### Fingerprints Must Reflect *Business Intent*, Not the HTTP Attempt

Every retry has a different timestamp, nonce, and signature. If the fingerprint were computed over **all HTTP request bytes**, a valid retry would be mistaken for a different payload.

This lesson's profile computes the operation fingerprint as:

```text
fingerprintInput =
    "IDEMPOTENCY-PAYMENT-V1" + LF
    + "POST" + LF
    + "/v1/payments" + LF
    + "application/json" + LF
    + lowercaseHex(SHA-256(bodyBytes))

fingerprint = SHA-256(UTF8(fingerprintInput))
```

**Included in the fingerprint:** method, logical action/route, content type, and body bytes carrying business meaning. **Excluded from the fingerprint:** timestamp, nonce, signature, rotation key ID, and network tracing headers. Verified principal and action are already in the **record scope**, and may also be added to the fingerprint if specified by contract.

This is a **raw-body fingerprint** choice: JSON differing in spacing or key order yields a different fingerprint even for the same logical object. Clients should serialize once and **persist the body bytes** for retries. If a product wants fingerprinting over **canonical business JSON**, publish exact rules for schema, numbers, Unicode, and duplicate-key handling with a dedicated version, never arbitrary `Map.toString()`.

### When the Same Key Is Reused

| Record under `(principal, action, key)` | New request fingerprint | Correct behavior |
| --- | --- | --- |
| **Does not exist** | F1 | Atomically reserve and start new operation. |
| **`PROCESSING`** with F1 | F1 | Do not create a second side effect; return `202`/in-progress or wait/poll per contract. |
| **`COMPLETED`** with F1 | F1 | Return stored result (checking permissions) or corresponding status. |
| **`FAILED_TERMINAL`** with F1 | F1 | Return terminal error outcome per contract; do not re-run task. |
| **`COMPLETED`/`PROCESSING`** with F1 | F2, F2 != F1 | Reject as **idempotency conflict**, e.g. `409` or `422` per API contract. |
| Record expired/purged | F1 | May be treated as a new operation; client must not assume guarantee still holds. |

Do not assume a single HTTP status is mandatory for all idempotency APIs. Some systems persist and replay **error statuses/bodies** even for certain `5xx` errors; others cache only different terminal results. What is mandatory is **defining explicitly** which results persist, how in-progress is handled, retention duration, and how uncertain outcomes are queried.

## 8. Server-Side State Machine and Reservation

A model for managing idempotency records can include:

```mermaid
flowchart TD
    A["Authenticated + authorized request"] --> B["Atomic reserve principal+action+key"]
    B --> C{"New reservation?"}
    C -->|Yes| D["PROCESSING, fingerprint=F1"]
    C -->|No| E{"Fingerprint matches?"}
    E -->|No| X["CONFLICT: do not execute"]
    E -->|Yes| F{"Existing state?"}
    F -->|COMPLETED| G["Return stored result"]
    F -->|PROCESSING| H["In-progress / poll / retry later"]
    F -->|FAILED_TERMINAL| I["Return stored terminal error"]
    D --> J["Business operation, validation + transaction"]
    J --> K{"Transaction outcome?"}
    K -->|Commit| L["COMPLETED + durable outcome"]
    K -->|Terminal failure| M["FAILED_TERMINAL per policy"]
    K -->|Ambiguous / crash| N["Recover / reconcile state"]
    N --> J
```

**Crucial:** reservation must guarantee two concurrent requests sharing `(principal, action, key)` **cannot both execute the side effect**. Use a store with unique constraints or atomic compare-and-set over the business scope. Running `SELECT if absent, then INSERT` as two unlocked statements is a race identical to `GET then SET` in a replay cache.

For business transactions inside the **same database**, you can reserve the key, write the payment, and save the outcome in **one database transaction**. When calling external services, sending emails, or charging cards at another payment provider, a local transaction **cannot provide cross-system atomicity**; you need downstream idempotency, transactional outbox/inbox, or business recovery/reconciliation.

### An Illustrative SQL Table

```sql
-- Design-level PostgreSQL schema example, not a drop-in
-- production migration.
CREATE TABLE idempotency_operations (
    principal_id      text        NOT NULL,
    operation_name    text        NOT NULL,
    idempotency_key   uuid        NOT NULL,
    fingerprint       bytea       NOT NULL,
    state             text        NOT NULL
                      CHECK (state IN ('PROCESSING',
                                      'COMPLETED', 'FAILED_TERMINAL')),
    http_status       integer,
    response_body     bytea,
    created_at        timestamptz NOT NULL,
    expires_at        timestamptz NOT NULL,
    PRIMARY KEY (principal_id, operation_name, idempotency_key)
);
```

Inside a transaction, you might write:

```sql
BEGIN;

INSERT INTO idempotency_operations
    (principal_id, operation_name, idempotency_key,
     fingerprint, state, created_at, expires_at)
VALUES
    (:verified_principal, 'POST /v1/payments', :key,
     :fingerprint_bytes, 'PROCESSING', now(), :retention_end)
ON CONFLICT DO NOTHING;

-- If INSERT won: execute payment write + durable outcome
-- in the SAME transaction, then UPDATE state='COMPLETED'.
-- If INSERT lost: SELECT existing record with locking /
-- consistent read per DB isolation; compare fingerprint, state.
-- Do not proceed to create a second payment.

COMMIT;
```

The pseudocode above illustrates **two separate branches**, not runnable SQL that branches automatically: application code must inspect the **`INSERT` row count / `RETURNING`** to decide. If the entire side effect and `COMPLETED` update happen in the same DB transaction, crashing before commit rolls back both reservation and payment. If an **external call** sits in between, never treat the comments above as an exactly-once guarantee; design explicit `PROCESSING` leases and reconciliation workflows.

## 9. Why a Redis Idempotency Cache Alone Is Usually Not Enough

A nonce replay cache aims to **block identical attempts for a few minutes**, where atomic `SET NX EX` can work if storage meets TTL, consistency, and durability needs. Idempotency governs **financial or long-lived business side effects**:

- If an idempotency entry is evicted after the payment committed, the same key looks brand new and causes a second payment.
- If the app claims a key and crashes before committing, a `PROCESSING` entry can hang without a known outcome.
- If the app commits the payment yet crashes before writing `COMPLETED`, a retry can execute twice without a unique business constraint or reconciliation.
- If two regions have eventually consistent replicas, both can believe they reserved the key first.

Pick database unique constraints and transactions/outboxes, or a durable conditional-write store matched to your risk. **Never treat `ConcurrentHashMap`, Redis, or a standalone unique index as absolute proof of "exactly once"** when side effects lie outside the atomic boundary.

## 10. Java 17+: Client Creates One Operation, Re-Signs Every HTTP Attempt

The program below is a **self-contained** example (`ClientSideIdempotencyDemo.java`). It combines three small components:

1. **Client:** `LogicalOperation` holds the idempotency key and body snapshot; every `signAttempt` call generates a fresh nonce and signs the canonical request.
2. **Mock HMAC verifier:** server checks route, MAC, timestamp, credential, and nonce; outputs a verified principal rather than using key ID as business identity.
3. **Mock idempotency store:** uses `ConcurrentHashMap.putIfAbsent` to reserve one record **within the same JVM**, checks fingerprint, and returns old result or `IN_PROGRESS`. A counter simulates one side effect, **not production payments**.

**Limitations:** Clients must store `LogicalOperation` **durably** in a real app; the demo stores it only in memory. The HMAC verifier assumes an HTTP adapter already rejected duplicate signed headers, malformed framing, Content-Encoding, and proxy rewrites, providing a reliable body snapshot and target. The sample replay cache exists in one JVM only with no TTL. The sample idempotency store **is not durable and handles neither crashes/failovers nor external side effects**, so use it purely to study semantics, not production payments.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class ClientSideIdempotencyDemo {
    private static final String VERSION = "hmac-idem-v1";
    private static final String ORIGIN = "https://api.example.test";
    private static final String TARGET = "/v1/payments";
    private static final String CONTENT_TYPE = "application/json";
    private static final HexFormat HEX = HexFormat.of();
    private static final Duration MAX_AGE = Duration.ofSeconds(300);
    private static final Duration FUTURE_SKEW = Duration.ofSeconds(30);

    // One logical operation: created ONCE, retains body bytes across retries.
    public record LogicalOperation(String idempotencyKey, byte[] body) {
        public LogicalOperation {
            if (idempotencyKey == null || body == null) {
                throw new IllegalArgumentException("Missing operation");
            }
            body = body.clone();
        }
        @Override public byte[] body() { return body.clone(); }
    }

    // HTTP attempt: distinct from the logical operation.
    public record SignedAttempt(
            String method, String target, String trustedOrigin,
            String contentType, String idempotencyKey,
            String keyId, String version, String timestamp,
            String nonce, byte[] body, String signatureHex) {
        public SignedAttempt {
            body = body == null ? null : body.clone();
        }
        @Override public byte[] body() {
            return body == null ? null : body.clone();
        }
    }

    public record Credential(
            String keyId, String verifiedPrincipalId,
            byte[] secret, boolean active, Set<String> versions) {
        public Credential {
            secret = secret == null ? null : secret.clone();
        }
        @Override public byte[] secret() {
            return secret == null ? null : secret.clone();
        }
    }

    // Created ONLY after HMAC, freshness, and nonce checks pass.
    public record Verified(
            String principalId, String method, String target,
            String contentType, String idempotencyKey, byte[] body) {
        public Verified {
            body = body.clone();
        }
        @Override public byte[] body() { return body.clone(); }
    }

    public record Receipt(String state, String paymentId, int httpStatus) {}

    // Client: UUID.randomUUID() generates a random UUID v4.
    public static LogicalOperation createOperation(byte[] serializedBody) {
        return new LogicalOperation(
                UUID.randomUUID().toString(), serializedBody);
    }

    private static String sha256Hex(byte[] bytes)
            throws GeneralSecurityException {
        return HEX.formatHex(
                MessageDigest.getInstance("SHA-256").digest(bytes));
    }

    private static byte[] canonicalBytes(SignedAttempt attempt)
            throws GeneralSecurityException {
        String canonical = String.join("\n",
                "HMAC-IDEM-V1",
                attempt.method(),
                ORIGIN,
                attempt.target(),
                "content-type:" + attempt.contentType(),
                "idempotency-key:" + attempt.idempotencyKey(),
                "x-key-id:" + attempt.keyId(),
                "x-signature-version:" + attempt.version(),
                "x-timestamp:" + attempt.timestamp(),
                "x-nonce:" + attempt.nonce(),
                sha256Hex(attempt.body()));
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmac(
            byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonical);
    }

    // One logical operation, yet EACH attempt has its own T/N/HMAC.
    public static SignedAttempt signAttempt(
            LogicalOperation operation, Credential credential,
            Instant now, SecureRandom random)
            throws GeneralSecurityException {
        byte[] nonceBytes = new byte[24];
        random.nextBytes(nonceBytes);
        String nonce = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(nonceBytes);
        String timestamp = now.truncatedTo(ChronoUnit.SECONDS).toString();

        SignedAttempt unsigned = new SignedAttempt(
                "POST", TARGET, ORIGIN, CONTENT_TYPE,
                operation.idempotencyKey(), credential.keyId(),
                VERSION, timestamp, nonce, operation.body(), "");
        String signature = HEX.formatHex(
                hmac(credential.secret(), canonicalBytes(unsigned)));
        return new SignedAttempt(
                unsigned.method(), unsigned.target(),
                unsigned.trustedOrigin(), unsigned.contentType(),
                unsigned.idempotencyKey(), unsigned.keyId(),
                unsigned.version(), unsigned.timestamp(),
                unsigned.nonce(), unsigned.body(), signature);
    }

    // Simulated server-side HMAC + replay verifier.
    public static final class Verifier {
        private final Set<String> consumedNonces =
                ConcurrentHashMap.newKeySet();

        public Optional<Verified> verify(
                SignedAttempt a, Credential credential, Clock clock)
                throws GeneralSecurityException {
            if (a == null || credential == null || clock == null
                    || a.body() == null || a.signatureHex() == null
                    || a.timestamp() == null || a.nonce() == null
                    || a.idempotencyKey() == null
                    || a.keyId() == null
                    || credential.keyId() == null) return Optional.empty();

            if (!"POST".equals(a.method())
                    || !TARGET.equals(a.target())
                    || !ORIGIN.equals(a.trustedOrigin())
                    || !CONTENT_TYPE.equals(a.contentType())
                    || !VERSION.equals(a.version())
                    || !a.keyId().equals(credential.keyId())
                    || !credential.active()
                    || credential.versions() == null
                    || !credential.versions().contains(VERSION)
                    || credential.verifiedPrincipalId() == null
                    || credential.secret() == null
                    || credential.secret().length < 32
                    || !a.idempotencyKey().matches(
                            "[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-"
                          + "[89ab][0-9a-f]{3}-[0-9a-f]{12}")
                    || !a.nonce().matches("[A-Za-z0-9_-]{32}")
                    || !a.signatureHex().matches("[0-9a-f]{64}")
                    || a.body().length == 0
                    || a.body().length > 1_048_576) {
                return Optional.empty();
            }

            byte[] nonceBytes;
            try {
                nonceBytes = Base64.getUrlDecoder().decode(a.nonce());
            } catch (IllegalArgumentException invalid) {
                return Optional.empty();
            }
            if (nonceBytes.length != 24
                    || !a.nonce().equals(Base64.getUrlEncoder()
                            .withoutPadding().encodeToString(nonceBytes))) {
                return Optional.empty();
            }

            Instant issuedAt;
            try {
                issuedAt = Instant.parse(a.timestamp());
            } catch (RuntimeException invalid) {
                return Optional.empty();
            }
            if (issuedAt.getNano() != 0
                    || !issuedAt.toString().equals(a.timestamp())) {
                return Optional.empty();
            }

            byte[] expected = hmac(
                    credential.secret(), canonicalBytes(a));
            byte[] received = HEX.parseHex(a.signatureHex());
            if (!MessageDigest.isEqual(expected, received)) {
                return Optional.empty();
            }

            Instant serverNow = clock.instant();
            if (issuedAt.isBefore(serverNow.minus(MAX_AGE))
                    || issuedAt.isAfter(serverNow.plus(FUTURE_SKEW))) {
                return Optional.empty();
            }
            String nonceKey = credential.keyId() + ":" + a.nonce();
            // Atomic within ONE JVM in this DEMO; production uses
            // shared atomic cache with TTL covering the time window.
            if (!consumedNonces.add(nonceKey)) {
                return Optional.empty();
            }
            return Optional.of(new Verified(
                    credential.verifiedPrincipalId(), a.method(),
                    a.target(), a.contentType(),
                    a.idempotencyKey(), a.body()));
        }
    }

    // Demo server store: single reservation in one JVM, not durable.
    public static final class IdempotencyStore {
        private record Scope(
                String principalId, String operationName,
                String idempotencyKey) {}
        private record Entry(
                String fingerprint, CompletableFuture<Receipt> outcome) {}

        private final ConcurrentHashMap<Scope, Entry> operations =
                new ConcurrentHashMap<>();
        private final AtomicInteger createdPayments = new AtomicInteger();

        private static String fingerprint(Verified r)
                throws GeneralSecurityException {
            String input = String.join("\n",
                    "IDEMPOTENCY-PAYMENT-V1",
                    r.method(), r.target(), r.contentType(),
                    sha256Hex(r.body()));
            return sha256Hex(input.getBytes(StandardCharsets.UTF_8));
        }

        // Call ONLY after valid authentication + authorization.
        public Receipt process(Verified r)
                throws GeneralSecurityException {
            Objects.requireNonNull(r, "verified request");
            // Principal stays stable across key rotation.
            Scope scope = new Scope(
                    r.principalId(), "POST /v1/payments",
                    r.idempotencyKey());
            String fp = fingerprint(r);
            Entry newEntry = new Entry(fp, new CompletableFuture<>());
            Entry existing = operations.putIfAbsent(scope, newEntry);

            if (existing != null) {
                if (!existing.fingerprint().equals(fp)) {
                    return new Receipt("CONFLICT", "", 409);
                }
                // Nonblocking demo: production needs in-progress policy,
                // durable outcomes, deadlines, and reconciliation.
                Receipt completed = existing.outcome().getNow(null);
                if (completed == null) {
                    return new Receipt("IN_PROGRESS", "", 202);
                }
                return new Receipt(
                        "REUSED_RESULT",
                        completed.paymentId(), completed.httpStatus());
            }

            // Counter ONLY simulates creating a payment in one JVM.
            // Never perform out-of-DB side effects inside a map operation
            // without transaction/outbox and recovery.
            int serial = createdPayments.incrementAndGet();
            Receipt result = new Receipt(
                    "CREATED", "pay-" + serial, 201);
            newEntry.outcome().complete(result);
            return result;
        }

        public int sideEffectCount() {
            return createdPayments.get();
        }
    }

    private static void require(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) throws Exception {
        SecureRandom random = new SecureRandom();
        byte[] secretNovember = new byte[32];
        byte[] secretDecember = new byte[32];
        random.nextBytes(secretNovember);
        random.nextBytes(secretDecember);

        Credential keyNovember = new Credential(
                "merchant-a-2026-11", "principal-merchant-a",
                secretNovember, true, Set.of(VERSION));
        Credential keyDecember = new Credential(
                "merchant-a-2026-12", "principal-merchant-a",
                secretDecember, true, Set.of(VERSION));

        // Client serializes ONCE and preserves the operation's payload/key.
        byte[] stableBody = (
                "{\"account\":\"A123\",\"amount\":150000,"
                + "\"currency\":\"VND\"}")
                .getBytes(StandardCharsets.UTF_8);
        LogicalOperation operation = createOperation(stableBody);
        Verifier verifier = new Verifier();
        IdempotencyStore server = new IdempotencyStore();
        Instant t1 = Instant.parse("2026-11-28T10:00:00Z");
        Clock clock1 = Clock.fixed(t1, ZoneOffset.UTC);

        SignedAttempt first = signAttempt(
                operation, keyNovember, t1, random);
        Verified verified1 = verifier.verify(
                first, keyNovember, clock1).orElseThrow();
        Receipt result1 = server.process(verified1);
        require("CREATED".equals(result1.state()), "first create");

        // Simulate first response lost.
        // Retry uses same operation body/key, fresh nonce and MAC.
        Instant t2 = t1.plusSeconds(7);
        Clock clock2 = Clock.fixed(t2, ZoneOffset.UTC);
        SignedAttempt retry = signAttempt(
                operation, keyNovember, t2, random);
        require(first.idempotencyKey().equals(retry.idempotencyKey()),
                "Idempotency key must stay stable");
        require(!first.nonce().equals(retry.nonce()),
                "Fresh nonce per attempt");
        require(!first.signatureHex().equals(retry.signatureHex()),
                "Fresh signed canonical message");

        Verified verified2 = verifier.verify(
                retry, keyNovember, clock2).orElseThrow();
        Receipt result2 = server.process(verified2);
        require("REUSED_RESULT".equals(result2.state()),
                "retry must reuse prior outcome");
        require(result1.paymentId().equals(result2.paymentId()),
                "same payment id");
        require(server.sideEffectCount() == 1,
                "only one logical payment");

        // Replay EXACT attempt #1: old nonce -> HMAC replay reject.
        require(verifier.verify(
                first, keyNovember, clock2).isEmpty(),
                "identical HTTP attempt must be rejected");

        // Same key with different payload: if validly re-signed,
        // HMAC may pass, yet idempotency fingerprint must FAIL.
        LogicalOperation changedBody = new LogicalOperation(
                operation.idempotencyKey(),
                ("{\"account\":\"A123\",\"amount\":250000,"
                 + "\"currency\":\"VND\"}")
                    .getBytes(StandardCharsets.UTF_8));
        SignedAttempt changedAttempt = signAttempt(
                changedBody, keyNovember, t2.plusSeconds(1), random);
        Verified changedVerified = verifier.verify(
                changedAttempt, keyNovember,
                Clock.fixed(t2.plusSeconds(1), ZoneOffset.UTC))
                .orElseThrow();
        Receipt conflict = server.process(changedVerified);
        require("CONFLICT".equals(conflict.state()),
                "same idempotency key + different payload must conflict");

        // Key rotation: new credential key ID, same verified principal.
        SignedAttempt rotatedAttempt = signAttempt(
                operation, keyDecember, t2.plusSeconds(2), random);
        Verified rotatedVerified = verifier.verify(
                rotatedAttempt, keyDecember,
                Clock.fixed(t2.plusSeconds(2), ZoneOffset.UTC))
                .orElseThrow();
        Receipt rotatedResult = server.process(rotatedVerified);
        require("REUSED_RESULT".equals(rotatedResult.state()),
                "same principal + operation + key across rotation");
        require(server.sideEffectCount() == 1,
                "rotation cannot create another payment");

        System.out.println("First: " + result1);
        System.out.println("Retry: " + result2);
        System.out.println("Changed payload: " + conflict);
        System.out.println("Key rotation retry: " + rotatedResult);
        System.out.println("Simulated created payments: "
                + server.sideEffectCount());
    }
}
```

### Reading the Demo Output

```text
First:             CREATED, paymentId=pay-1
Retry:             REUSED_RESULT, paymentId=pay-1
Changed payload:   CONFLICT, no new payment recorded
Key rotation retry: REUSED_RESULT, paymentId=pay-1
Simulated created payments: 1
```

The output above summarizes **meaning**; exact formatting comes from `record.toString()`. The demo generates random secrets in memory and **never prints secrets to the console**. It proves two separate properties: **each HTTP attempt uses a distinct HMAC nonce** and **the idempotency record binds once to the same logical operation**.

### What This Java Snippet Must Not Be Used to Infer

- `ConcurrentHashMap.putIfAbsent` is atomic **within one JVM only**, does not persist across crashes, is not shared across instances, and **does not transact with a payment gateway**.
- `CompletableFuture` only models an in-progress record; real systems need **retention, leases/recovery, durable outcomes, timeouts, audits, and reconciliation**.
- `Verifier` uses a local `Set` for replay; production needs an **atomic shared nonce store with TTL**, failing closed on store errors.
- `SignedAttempt` represents adapter-checked data: never pass a client-supplied DTO without checking duplicate headers, HTTP framing, raw target, and gateway transformations.
- `verifiedPrincipalId` must come from a **server-side credential lookup**, never from a self-declared request parameter; passing `Credential` in the demo is purely illustrative.
- Demo results **do not constitute e2e testing**, nor do they replace backend authorization/transactions/idempotency.

## 11. Implementing a Java 17 Client Using Real `HttpClient`

Java's `java.net.http.HttpClient` supports sending the exact signed body bytes via `BodyPublishers.ofByteArray`. The snippet below illustrates **building the request**, without making network connections or sending requests in the documentation:

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.time.Duration;

// operation and signed were created by the profile's SDK signer.
// signed.body() returns the exact byte[] snapshot used to compute HMAC.
HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://api.example.test/v1/payments"))
    .timeout(Duration.ofSeconds(10))
    .header("Content-Type", signed.contentType())
    .header("Idempotency-Key", signed.idempotencyKey())
    .header("X-Key-Id", signed.keyId())
    .header("X-Signature-Version", signed.version())
    .header("X-Timestamp", signed.timestamp())
    .header("X-Nonce", signed.nonce())
    .header("X-Signature", signed.signatureHex())
    .POST(HttpRequest.BodyPublishers.ofByteArray(signed.body()))
    .build();
```

In real code, place the builder and canonical signer in the same SDK so nothing accidentally modifies method/URI/headers or body after signing. If adding query strings, redirects, or content compression, the profile must specify how they are signed and tested. **Never auto-forward `X-Signature`, key IDs, or auth metadata to another origin on redirect**; validate the destination and sign a fresh request if appropriate. Connection-level retransmissions by `HttpClient` likewise do not turn an old nonce into a fresh business retry.

### Client-Side Durable Outbox

A mobile app or backend service calling a payment API should save the operation before sending. Model data:

```text
client_operations
  operation_id       // internal ID to look up in the app
  idempotency_key    // UUID generated once per operation
  endpoint_operation // POST /v1/payments
  body_bytes         // snapshot or reference protecting exact bytes
  status             // PENDING | IN_FLIGHT | SUCCEEDED | UNKNOWN | FAILED
  created_at
  retry_deadline
  next_retry_at
  last_attempt_at
  last_http_status
  server_payment_id
```

When the process restarts, the worker reads the **persisted operation** rather than generating a new key for an `UNKNOWN` operation. A new attempt generates a fresh timestamp/nonce and signs the **old body snapshot**. Secrets/key IDs can rotate across attempts; if the principal is unchanged, the server idempotency scope must stay consistent.

When a user taps "Pay" multiple times, the client can disable the button while an operation is running; however, that is only a **UX mitigation**, not a guarantee. App crashes, OS retries, multiple tabs/devices, or network retries can still create duplicate requests. You need a **shared/controlled operation ID** if multiple devices can trigger **the same intent**, and the server must always enforce the idempotency contract.

## 12. Failure Analysis and Two-Sided Recoverability

Idempotency matters most precisely when the network and systems can return **undetermined outcomes**. Consider each crash point in a transaction:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API verifier
    participant I as Idempotency DB
    participant P as Payment operation

    C->>A: POST + key I1 + nonce N1 + HMAC S1
    A->>A: Verify MAC, timestamp, nonce, authorization
    A->>I: Reserve (principal, action, I1) with fingerprint F1
    I-->>A: Owner of reservation
    A->>P: Create/charge payment
    P-->>A: Success
    A->>I: Persist COMPLETED + outcome
    Note over C,A: Connection drops right before HTTP response
    C->>A: Retry I1, fresh nonce N2, new signature S2
    A->>A: Verify HMAC of new attempt, replay claim N2
    A->>I: Lookup I1/F1
    I-->>A: COMPLETED + saved outcome
    A-->>C: Return old payment result; DO NOT charge again
```

This is the ideal path when payment and idempotency result commit consistently. Different crash points require explicit policies:

| Failure point | Observable state | Proper recovery |
| --- | --- | --- |
| Client crashes **before first send**. | Operation saved in client outbox; server likely unaware. | Load old operation and key I1 on startup, sign a new attempt. |
| Client times out **before knowing if backend received**. | Unknown whether request arrived. | Keep I1, check status or retry per contract; never auto-create I2. |
| Server HMAC verify fails. | No authenticated operation. | Reject; neither reserve idempotency record nor run business logic. |
| Replay cache nonce claim fails. | HTTP attempt failed replay guard. | Reject without reaching business logic. Client retries with fresh nonce per policy. |
| Server reserves I1 then crashes **before business commit**. | Stuck `PROCESSING`, or entire DB transaction rolls back. | Lease/recovery/owner retry rules; verify no side effect occurred before continuing. |
| Server commits payment, crashes **before writing idempotency `COMPLETED`**. | Risk that backend thinks I1 is unprocessed and re-charges. | Same transaction if single DB; for external PSP, downstream idempotency / reconciliation required. |
| Server committed outcome, response lost. | `COMPLETED` record holds payment ID. | Retry I1/F1 returns old outcome without creating a new payment. |
| Two concurrent retries send I1/F1. | One owner, one duplicate arriving while owner runs. | Unique atomic reserve; return `IN_PROGRESS`/poll to second request. |
| Two requests share I1 with different payloads F1/F2. | Operation identity reused improperly. | Reject conflict; **do not record F2 payment**. |
| Key past retention window. | Server may have purged record, no longer knows I1. | Client stops blind retries, checks status by business ID, or requires longer dedup mechanism. |

### External Payment Providers: Two Transaction Domains

Suppose the backend calls an external payment gateway:

```text
Backend idempotency DB (transaction X)
          |
          | HTTP call charge(account, amount)
          v
External PSP (transaction Y)
```

Even when the backend atomically reserved `I1`, **transaction X cannot automatically roll back transaction Y**. A timeout between X and Y can leave the charge succeeded while the backend missed the response.

Safe designs can combine:

1. Passing a **per-operation idempotency key** to the PSP if supported; scope and retention must fit. Never use the HMAC nonce as the PSP idempotency key.
2. Using a **transactional outbox**: persist business intent and outbox event in the same transaction; worker calls the PSP using a **stable downstream idempotency key**.
3. Using **inbox/deduplication** for PSP callbacks/webhooks; callbacks can arrive multiple times and must not trigger business effects again.
4. When a response is unclear, **querying/reconciling the transaction at the PSP** by stable operation ID before concluding failure and sending a new command.
5. Using **leases/fencing tokens** for worker owners when retrying processing jobs; timed-out stale workers must not overwrite results over newer workers.

These are additional measures to approach **exactly-once business effects**. Neither HMAC, nonces, nor client idempotency keys alone can prove exactly-once across a distributed system.

## 13. How to Persist Idempotency Outcomes Correctly

Once an operation reaches a terminal state, the store must know **what to return on retry**, not just a "seen" flag.

A record design may contain:

```text
scope:
    verified_principal_id
    operation_name
    idempotency_key

request:
    fingerprint_version
    fingerprint_sha256
    created_at
    expires_at

execution:
    state                      // PROCESSING / COMPLETED / FAILED_TERMINAL
    owner_lease / fencing      // if using async workers
    payment_id / business_id
    result_version
    http_status
    sanitized_response_body
    retry_after / status_url   // if operation is running
```

### Cached Outcomes Must Never Bypass Access Control

If `I1` created a payment for merchant A, a retry from merchant B **must not obtain A's payment details** just because it knows key I1. The namespace must bind **verified principal**, and returning old outcomes must obey current permission policies—especially if user roles or tenant memberships changed or the outcome contains sensitive data.

For many APIs, returning the **exact terminal HTTP status code and body** is convenient. Another system may return `200 OK` instead of `201 Created`, or `202` while running. What matters is that the client knows precisely how to interpret a **replayed response** and never mistakes `IN_PROGRESS` for committed.

**Response headers must be selective:** do not cache/replay hop-by-hop headers, session cookies, tracing IDs, short-lived tokens, expiring sensitive headers, or stale HTTP response signatures without an appropriate contract. Response storage may require encryption, access controls, and retention policies; never keep sensitive bodies indefinitely just for retries.

### Idempotency Retention/TTL Differs from Nonce TTL

Example application policy:

```text
HMAC request freshness = 5 minutes
Replay nonce retention = 6 minutes (per future skew + margin)
Idempotency retention = 24 hours (EXAMPLE per business contract)
Client retry deadline = under 24 hours, or status lookup if later
```

**24 hours is only an example**, not a default across all idempotency APIs. Select retention based on maximum retry duration, async jobs, payment characteristics, reconciliation windows, storage, compliance, and duplicate side-effect risk.

If a record is deleted after TTL and the system lets the same idempotency key through as a new operation, a late client retry could create a second payment. For critical business flows, add a long-lived **business unique transaction ID** and status lookup rather than relying solely on cache TTL against double spends.

### When the Client "Forgets" the Old Key

If a client keeps the idempotency key **only in memory** and crashes after sending a payment, restarting loses I1. It might generate I2 for the same intent, making the server treat it as a new command. That is a **client-side idempotency bug** even if the backend reserves properly.

Clients should persist **operation ID + idempotency key + body snapshot** before the first attempt, or rely on an outbox / durable service state. If two devices can send **the same logical operation**, they must share a business-layer operation identity or enforce **business-level uniqueness**; the server cannot guess that two independent keys represent the same intent merely because amounts match.

## 14. Handling Concurrency: Multiple Attempts, One Logical Operation

Suppose two workers of the same client service pick up pending operation O1 and both send requests:

```text
HTTP attempt A: idemKey=I1, nonce=NA, HMAC=SA
HTTP attempt B: idemKey=I1, nonce=NB, HMAC=SB
```

Both HMACs can pass, **both nonces are fresh**, and the replay cache lets both through. The server must ensure only one attempt executes:

```mermaid
sequenceDiagram
    participant A as Client worker A
    participant B as Client worker B
    participant S as Server
    participant D as Idempotency DB

    A->>S: I1 + NA + SA
    B->>S: I1 + NB + SB
    S->>S: Both HMAC and nonces are valid
    S->>D: Atomic reserve (principal, operation, I1), F1
    D-->>S: Attempt A wins reservation
    S->>D: Attempt B sees same F1 and PROCESSING
    S-->>B: IN_PROGRESS + status URL / Retry-After
    S->>D: Commit payment + outcome
    S-->>A: 201 Created / payment ID
    B->>S: Poll or retry I1, fresh nonce
    S-->>B: Saved payment ID of O1
```

Do not write:

```java
// WRONG if two threads/nodes read at the same time:
if (!idempotencyStore.exists(principal, operation, key)) {
    paymentProvider.charge(...);
    idempotencyStore.put(principal, operation, key, result);
}
```

Both requests can observe `exists=false` and charge twice. The reserve step must be **atomic** and tied to durable business execution. Never try to fix races with random sleeps or load-balancer sticky sessions.

### Should Clients Suppress Concurrent Attempts Themselves?

**Yes, they can and should**, to save resources: a client outbox should hold its own per-operation-ID lease/claim limiting concurrent workers sending the same action. Yet that is an **optimization**, not a substitute for server-side idempotency. Multiple client instances, failovers, HTTP library retries, or skewed callbacks can still emit concurrent attempts.

Upon receiving `IN_PROGRESS`, the client can respect `Retry-After` or poll an authenticated endpoint; **never** send a fresh payment POST with a new idempotency key just to avoid waiting.

## 15. Gateways, Key Rotation, and Client-to-Server Consistency

Client-side idempotency must operate over the **exact request that was signed**. Proxies/gateways can accidentally or intentionally alter headers/URIs/bodies, breaking verification on valid HTTP attempts or causing idempotency fingerprints to diverge across tiers.

| Scenario | Risk | Required protection |
| --- | --- | --- |
| Client signs `Idempotency-Key: I1`, gateway **strips header**. | Backend lacks key to deduplicate, or falls back dangerously. | Reject requests missing signed headers; preserve headers per contract. |
| Gateway **changes I1 to I2**. | Old HMAC breaks; if key were unsigned, causes duplicate payment. | Include idempotency key in canonical HMAC; never alter signed fields. |
| Two `Idempotency-Key` headers differing in case. | One layer picks I1, another picks I2. | Reject duplicate field lines case-insensitively **before merging**. |
| HTTP/1.1 ↔ HTTP/2 mapping changes path, authority, or query. | MAC mismatch or fingerprint computed on different route. | Canonical target and trusted audience must align across ingress/backend. |
| Gateway decompresses gzip or re-serializes JSON. | Body digest/fingerprint changes; handler may process body different from signature. | Freeze body snapshot; version `Content-Encoding` if supported. |
| API gateway verifies HMAC then forwards `X-Verified-Principal`. | Internet callers might spoof header if backend lacks stripping/isolation. | Gateway strips untrusted identity headers, authenticates internally, secures backend link. |
| Backend verifies behind gateway. | Gateway may lose raw header lines and URI metadata. | Reject duplicates at ingress; forward trusted request snapshot/route per contract. |
| Client rotates secret K1 to K2. | If idempotency scope includes key ID, same operation re-runs. | Scope by **stable verified principal ID**; key ID is for HMAC/replay only. |
| Client revoked between attempts. | Retry of I1 no longer authorized. | Never skip HMAC/key scope/authorization just because record I1 exists. |
| Client resends after redirect to another host. | Credentials/signatures may leak or signed audience mismatches. | Never auto-forward auth headers; verify destination and sign fresh request if allowed. |
| CDN/cache returns response before authorization. | May leak payment data or status under I1. | Never cache private responses by public URL/key; consider `Cache-Control: no-store` and edge enforcement. |
| Rolling deploy changes fingerprint normalization. | Retry of I1 treated as F2 despite unchanged body. | Version fingerprints and maintain compatibility across the full retention window. |

### When Verifying HMAC at the Gateway

If HMAC and nonces are verified at the gateway, the backend should not accept requests carrying **only a caller-declared key ID** to execute payments. The gateway forwards **verified principal, verified idempotency key, trusted route, and body snapshot** over a trusted internal channel; the backend must block direct Internet access and reject unauthenticated metadata.

### When Verifying HMAC at the Backend

The gateway must pass signed headers, URI semantics, and body bytes intact per contract. If an API gateway rewrites `/public/payments` to `/v1/payments`, both client and backend must sign/verify the **exact published canonical target**; never rely on a caller-supplied `X-Original-URI`. A valid HMAC over gateway-inspected data while the handler uses different data is a *parser differential / TOCTOU* vulnerability that must be tested.

### Rotation Must Never Partition the Idempotency Namespace

Example:

```text
Before rotation:
  signed keyId = merchant-a-2026-11
  verified principal = merchant-a
  idem scope = (merchant-a, POST /v1/payments, I1)

After rotation:
  signed keyId = merchant-a-2026-12
  verified principal = merchant-a
  idem scope = (merchant-a, POST /v1/payments, I1)
```

Because the idempotency scope is **identical**, a post-rotation retry still retrieves the prior operation's result. Conversely, the **HMAC nonce replay cache** may scope per credential ID because it guards individual signed attempts. Never conflate the two namespace rules.

## 16. Authorization and Data Safety When Returning Old Results

An often overlooked hazard is **"cached response bypass"**:

```text
Retry request:
  Idempotency-Key = I1
  Principal = client B

Backend:
  finds I1 in store
  returns client A's payment result
  (skips authentication/scope checks)
```

That is a critical flaw. An idempotency key is not a bearer credential and **does not prove permission to read an outcome**. The workflow should:

1. Authenticate HMAC for the **current attempt**, not only the first attempt.
2. Check timestamp/nonce, active credential, and route/audience scope.
3. Resolve principal from **server-side credential mapping**, never self-asserted.
4. Check authorization so the current principal is allowed to execute or view the operation/result.
5. Look up the record by `(verified principal, operation, idempotency key)` and verify fingerprint/state.
6. Return the prior outcome or status per policy; strip expired response metadata.

If permissions were revoked after initial payment creation, idempotency still protects against **creating a second payment**, whereas **whether the full old response can be returned** depends on current authorization. Never open an unauthorized read channel just because the call is a retry.

### Limiting Client-Supplied Keys

The server should validate length, format, and quotas on idempotency keys. Oversized strings, newlines, arbitrary delimiters, or PII payloads can cause:

- Database index amplification and memory bloat.
- Log injection or data leakage through traces.
- Key collisions from predictable client timestamps/sequences, or insufficient uniqueness.
- Parser bugs when gateways merge duplicate headers.

The demo profile accepts only **lowercase UUID v4**; other systems may accept opaque strings up to a fixed length, provided grammar, normalization, and storage policies are published. **Never treat UUID uniqueness as authorization**.

## 17. Client-Side Idempotency Testing Matrix

Golden fixtures should clearly separate **logical operation** from **HTTP attempts**: key I1, body bytes and fingerprint F1, test key ID/secret, per-attempt signed timestamp/nonce/MAC, verified principal, idempotency store state, business side-effect count, and expected response.

| Test case | Expectation |
| --- | --- |
| First POST with I1/F1, valid HMAC, fresh nonce. | Reserve succeeds, creates one payment, stores outcome. |
| Retry after lost response: I1/F1, fresh timestamp/nonce/HMAC. | Authentication PASS; returns old payment ID, **no second payment created**. |
| Retry **verbatim HTTP request** with old nonce. | Replay protection rejects, even though idempotency key matches. |
| Client generates I2 for a retry attempt of O1. | Test catches client bug; backend risks treating as new operation. |
| Client creates genuinely new O2, generates new I2 and new payload. | Server executes new operation if authorized. |
| Client keeps I1, changes amount/body to F2, re-signs valid HMAC. | **Idempotency conflict**, F2 not executed. |
| Client keeps I1/F1, changes raw JSON key order/whitespace. | Under demo's raw-body fingerprint, F2 differs → conflict; no auto-normalization. |
| Client retries I1 with same body and fresh timestamp. | Fingerprint **unchanged**, signature changes. |
| Client retries I1 with same body and fresh nonce. | Replay cache claims fresh nonce; idempotency store reuses outcome. |
| Key rotation from key ID K1 to K2, same verified principal. | I1 still points to the **same idempotency record**. |
| Key K1 revoked, retry uses K1. | Authentication/key policy rejects; cached result cannot bypass. |
| Verified principal B guesses principal A's I1. | Cannot access A's record/response; scope and authorization block. |
| Two simultaneous identical logical attempts with distinct nonces N1/N2. | Both pass HMAC, yet only **one business execution**. |
| Two concurrent requests with I1 and differing fingerprints. | One fingerprint owns record; other conflicts, no second effect. |
| Server returns `IN_PROGRESS`. | Client polls or retries with backoff, keeps I1, never generates I2. |
| Server commits payment, HTTP response lost. | Retry I1 returns **committed outcome**, no re-charge. |
| Server crashes before DB commit (same transaction). | Reservation and payment roll back consistently; recovery re-handles per contract. |
| Server crashes after external PSP charge, before saving outcome. | Test recovery/reconciliation; never blindly charge PSP a second time. |
| Idempotency DB times out before or after reserve. | Never treat unknown outcome as unexecuted; fail safe and reconcile. |
| Redis/local cache evicts entry after operation committed. | Key must not be assumed fresh: requires durable business uniqueness or proper retention. |
| Client crashes after send, restarts, reads outbox O1. | Uses **I1** and same body; generates fresh timestamp/nonce/HMAC. |
| Client loses I1 because stored only in memory. | Test catches inability to retry safely; requires durable operation state. |
| Two devices create shared logical operation with different keys I1/I2. | Client workflow / business uniqueness must coordinate; distinct idempotency keys do not auto-deduplicate. |
| Client uses `Idempotency-Key` from an unsigned header. | Security test detects tampering risk I1→I2; profile must sign this field. |
| Two `Idempotency-Key` field lines differing in case. | Reject duplicates before canonicalization/lookup. |
| Gateway strips `Idempotency-Key`. | Reject missing signed field; never invent a default key. |
| Proxy rewrites body or signed target. | MAC mismatch or contract validation rejects. |
| Oversized body or wrong Content-Type. | Reject before business logic; no reservation/payment. |
| Timestamp older than 300s, unused nonce. | Reject freshness; never invoke idempotency handler. |
| Valid HMAC request lacking permission on account. | Authorization rejects; cannot read unauthorized cached outcome. |
| Business operation exceeds limits or invalid data. | Validation/authorization rejects; terminal-error caching must be contract-defined. |
| Retry after idempotency record retention expires. | Deduplication not guaranteed; use status lookup or durable business ID against double charges. |
| Two regions with replication lag both reserve I1. | Test detects race; requires appropriate unique/conditional write consistency. |
| Terminal response holds expired token or sensitive header. | Never replay dangerous metadata; store/return controlled response per contract. |

### Testing Client Retries with an Immutable Operation

A simple Java 17 test can build on `LogicalOperation` and `signAttempt` from the example:

```java
var operation = ClientSideIdempotencyDemo.createOperation(bodyBytes);
var a1 = ClientSideIdempotencyDemo.signAttempt(
        operation, credential, time1, random);
var a2 = ClientSideIdempotencyDemo.signAttempt(
        operation, credential, time2, random);

assert a1.idempotencyKey().equals(a2.idempotencyKey());
assert java.util.Arrays.equals(a1.body(), a2.body());
assert !a1.nonce().equals(a2.nonce());
assert !a1.signatureHex().equals(a2.signatureHex());
```

This is a **test fragment**, assuming `bodyBytes`, `credential`, `time1`, `time2`, and `random` are initialized in the fixture. With Java `assert`, run with `-ea` or use an assertion framework; verify via integration tests that **the server actually creates only one business record**, rather than only checking client-side key strings.

## 18. Scenario-Based Practical Exercises

### Exercise A: Client Retry After Timeout

Design a backend application sending payments. The client persisted:

```text
operationId     = checkout-0042
idempotencyKey  = 5c4dc2ca-c902-477f-b38f-8a4ca6c43e41
body            = {"account":"A123","amount":150000,"currency":"VND"}
status          = UNKNOWN
attempt1Nonce   = N1
attempt1Time    = 2026-11-28T09:59:00Z
```

Explain:

1. On retry, which fields **must stay unchanged** and which **must be generated fresh**?
2. If the backend already committed the payment yet the response dropped, how is the idempotency record used?
3. If the old `Idempotency-Key` was not persisted across restarts, what risk occurs?
4. If retrying 48 hours later while the API retains idempotency for only 24 hours, how should the client handle it?

**Assessment hints:** keep idempotency key and body bytes; generate fresh timestamp, nonce, and MAC; look up status when retention is no longer guaranteed; never assume "timeout = unexecuted."

### Exercise B: Same Key, Different Payload

Two signed HTTP attempts both have valid HMACs:

```text
Attempt #1:
  Principal=merchant-a, key=I1, amount=150000, nonce=N1

Attempt #2:
  Principal=merchant-a, key=I1, amount=250000, nonce=N2
```

Compute the **different fingerprints** under the raw-body contract and explain why Attempt #2 must return conflict even though nonce N2 is fresh and MAC is valid. Do not fix it by switching I1 to I2 without confirming **whether the user intentionally confirmed a new logical operation**.

### Exercise C: Replay and Retry Follow Two Separate Paths

Given:

```text
R1: I1, N1, T1, S1
R2: I1, N1, T1, S1
R3: I1, N2, T2, S2
```

`R2` is an exact copy of `R1`, while `R3` is a new attempt for the same operation. Build a table of expected outcomes for HMAC, timestamp, nonce claim, fingerprint lookup, and business side-effect count. Conclude: **`R2` must be blocked by the replay cache**, whereas **`R3` passes authentication and reuses `I1`'s outcome**.

### Exercise D: Rotating Secrets While Client Is Retrying

The first send used key ID `merchant-a-2026-11`. After a timeout, the client receives key ID `merchant-a-2026-12` due to rotation. Both key IDs map to **verified principal `merchant-a`**.

Design two separate namespaces:

```text
Replay nonce key:
    (credentialId, nonce)

Business idempotency key:
    (verifiedPrincipalId, operationName, idempotencyKey)
```

If the rotating `keyId` were placed inside the business idempotency namespace, what could happen to payment I1? What must be checked if the old key was revoked?

### Exercise E: Concurrency and Crash Recovery

Two workers A/B both pick up operation I1. Both generate valid nonces and MACs and call the server simultaneously. Do the following:

1. Propose a **unique key or conditional insert** giving only one attempt ownership of operation I1.
2. Describe how to return `IN_PROGRESS` to the trailing attempt.
3. Handle both owner crash before commit and external PSP already charged before backend persisted the outcome.
4. Prove why relying on `ConcurrentHashMap.putIfAbsent` across two JVMs **is insufficient**.

### Exercise F: Proxy Rewrites Signed Idempotency Header

A request carries `Idempotency-Key: I1`, and the gateway accidentally turns it into `I2`. Explain:

- If the header is in canonical HMAC, how does the server detect the change?
- If the header is absent from canonical input, how can an attacker break idempotency?
- Where must duplicate headers be checked and the trusted principal bound?
- Which golden fixtures should be added for HTTP/1.1, HTTP/2, and the gateway/backend path?

## 19. Client-Side Idempotency Implementation Checklist

- [ ] **One key per logical operation**, not one key per HTTP attempt.
- [ ] Key generated **before the first send**, with sufficient randomness/uniqueness and explicit grammar/length; contains no secrets, PII, or bearer tokens.
- [ ] Client persists **idempotency key, operation ID, request body snapshot, and retry state** to recover across crashes/restarts.
- [ ] Client keeps **method, action/route, business body, and idempotency key** stable when retrying the same operation; altered payloads must create a new operation per real intent.
- [ ] Every HTTP attempt generates a **fresh timestamp and nonce** and re-signs HMAC over the final canonical request; never copy old `X-Signature`/nonce on retry.
- [ ] `Idempotency-Key` sits in **signed headers** or is cryptographically bound per signature profile; never let gateway/client alter it after signing.
- [ ] HMAC canonical request includes method, URI/target, trusted audience, signed headers, body digest, key ID, signature version, timestamp, and nonce per schema/version.
- [ ] HTTP ingress rejects **missing/duplicate signed headers**, malformed signed values, ambiguous framing, non-contract body transforms, and inconsistent raw URIs.
- [ ] Verifier resolves shared secret/key status from server-side credential store; never brute-force keys or downgrade signature versions.
- [ ] Timestamp freshness and **atomic replay nonce claim** complete before backend idempotency reservation and side effects.
- [ ] Server resolves **verified principal ID stable across key rotation**, never using ephemeral key IDs or self-declared tenants as business idempotency scope.
- [ ] Idempotency record key includes **principal + operation/action + idempotency key**, with uniqueness / atomic reservation across the full deployment scope.
- [ ] Fingerprint is versioned, bound to **business intent**, and excludes attempt timestamp, nonce, signature, and key ID; same key with different fingerprint must conflict.
- [ ] Explicitly handle **`PROCESSING`, `COMPLETED`, `FAILED_TERMINAL`, and `UNKNOWN`/recovery** states, with timeouts/leases and clear responses.
- [ ] Business side effects are protected by transactions / durable unique constraints, or downstream idempotency/outbox/reconciliation when spanning systems.
- [ ] Terminal responses are saved/returned per contract with **current authorization checks**, redaction, encryption/access controls, and retention.
- [ ] Client enforces **retry deadlines**, exponential backoff + jitter, bounded attempts, `Retry-After` compliance, and status lookups when outcomes are uncertain.
- [ ] Idempotency retention covers retries and async jobs; never equate nonce TTL with idempotency TTL; post-expiry relies on business IDs/status lookups against duplicates.
- [ ] Never treat local caches, sticky sessions, or eventually consistent replication as multi-node/region guarantees; test real races and failovers.
- [ ] Key rotation/revocation neither re-executes the same operation nor lets revoked credentials access cached outcomes without permission.
- [ ] Gateways and CDNs never strip/rewrite signed idempotency keys, bodies, or targets, nor serve cached private responses before authentication/authorization.
- [ ] Emit idempotency metrics: new reservations, reuses, conflicts, in-progress hits, stuck recoveries, latency, retention expirations, and business duplicate attempts; never log raw secrets, full signatures, or sensitive payment info.
- [ ] Include tests for lost responses, outbox restarts, concurrent retries, changed payloads, nonce replays, rotated credentials, unauthorized lookups, storage outages, external PSP timeouts, and cache evictions.
- [ ] HMAC/idempotency never replace **HTTPS/TLS, authorization, business validation, limits, fraud detection**, and transaction controls.

## 20. Summary

**Client-side idempotency** starts with one decision: **assign every business intent exactly one stable key**, persisted across retries and restarts. Any new HTTP attempt for that intent can change timestamp, nonce, and HMAC signature, yet **must never regenerate the idempotency key or alter the payload**.

The server must implement the other half of the contract: authenticate HMAC on **every attempt**, verify timestamp/nonce, resolve the verified principal, atomically reserve the idempotency key in the right scope, compare the fingerprint, handle `PROCESSING`/terminal states, and durably store recoverable business outcomes. For payments or distributed systems, idempotency also requires transactions/outboxes, downstream deduplication, and reconciliation to handle failures at commit boundaries.

**Key takeaway:** **A fresh HMAC nonce for every attempt; the same old idempotency key for the same logical operation.** HMAC authenticates the *attempt*, the replay cache blocks *replayed requests*, and the idempotency store prevents *re-executing the business intent*. These three layers complement rather than replace one another; **authorization** always decides whether the authenticated caller has permission to execute or view the outcome of that operation.
