# Testing Idempotency in HMAC-Signed HTTP Requests

A client calls `POST /v1/orders` to create an order; the server commits the order, yet the response drops on the network. The client **does not know** whether the order was created and resends the request. In an HMAC system with anti-replay, the second request **must carry a fresh timestamp, nonce, and signature**; if the exact old request is reused, the nonce store will reject it. Yet once the fresh request authenticates successfully, the backend could **create a second order** without an idempotency mechanism.

That is why **idempotency testing** must go beyond asking "is the HMAC signature valid?". You must prove a **business intent** executes at most once under the idempotency contract—even when clients retry, two requests arrive concurrently, a gateway times out after commit, or a system fails over.

This lesson belongs to the **Idempotency** chapter of module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`: designing HTTP request authentication using **HMAC with a shared secret**, a canonical request covering method, URI, signed headers, or raw body; verifying signatures, preventing replay with timestamp/nonce, key rotation, testing proxies/gateways, and distinguishing **authentication** from **authorization**. This lesson's direct topic is **Testing idempotency** — designing test oracles, test data, concurrency/fault scenarios, and criteria proving correctness at the business layer.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **HMAC authentication**, **replay protection**, and **business idempotency** via observable test outcomes.
2. Define an `Idempotency-Key` contract: principal/tenant scope, same key + same fingerprint, same key + different payload, retention, and response replay.
3. Design tests for **side-effecting POST/PATCH**: retries after timeout, concurrent requests, same key with altered payload, expired keys, key rotation, store failures, and transaction failures.
4. Explain why nonces must be **fresh per HTTP attempt** while idempotency keys must **stay unchanged across the same business intent**.
5. Integrate `Idempotency-Key` into the **canonical HMAC request** to prevent clients/intermediaries from altering the value while preserving the signature.
6. Write a standalone Java 17 demo using HMAC-SHA256, a simulated nonce store, and an in-memory idempotency store with an atomic critical section; test retries, replays, conflicts, concurrency, and key rotation.
7. Build production test criteria at the level of **DB transactions/outboxes, multi-instance, TTLs, storage failures, gateways, and authorization**.
8. Report test results in terms of provable invariants: **side-effect count**, **response semantics**, **key scope**, and **no principal or side-effect creation on authentication failure**.

## 2. What Is Idempotency and What Are We Testing?

In mathematics, an operation `f` is idempotent if applying it again does not change the result compared to applying it once:

\[
f(f(x))=f(x).
\]

In HTTP, method idempotency relates to the **intended effect on the server** when multiple identical requests are sent; it does not mean every response has the same status or the server skips audit logs. `GET`, `PUT`, and `DELETE` have idempotent semantics in HTTP when implemented faithfully; `POST` is **not idempotent by default**. An API can establish an **idempotency contract** for `POST` or `PATCH` via explicit keys and outcome storage.

**Business-layer idempotency** in the order-creation example:

> For the same authenticated principal, same idempotency key, and same action fingerprint, the backend creates **only one order**, while valid retries can read back the first attempt's outcome.

Tests must observe **both the response and durable state**:

| Check | What it proves | What it does NOT prove alone |
| --- | --- | --- |
| Both HTTP responses return `201` with the same `orderId`. | Suggests the prior result was returned. | Does not confirm **one** DB commit if a layer faked responses or duplicated external business side effects. |
| `COUNT(orders WHERE intent_id = X) = 1`. | One order matches the intent in that table. | Does not prove emails/payments/events fired only once. |
| Idempotency record has state `COMPLETED`. | Outcome was recorded in the idempotency store. | If record and business commit are non-atomic, duplicate risk remains. |
| Two concurrent requests produce only one committed effect. | Concurrency test passes for the tested topology. | Does not prove failover or multi-region if tests ran inside one JVM. |
| Valid HMAC with old nonce gets `401`. | Replay protection blocks **the same HTTP attempt**. | Does not verify idempotency for **new attempts with fresh nonces**. |

**The goal is not "accept only one HTTP request ever."** Two retries with fresh nonces can both authenticate; idempotency makes them refer to **one intent and one business outcome**.

## 3. Three Values to Isolate in Every Test

| Field | Scope and lifetime | When client retries same intent? | Which layer checks it? |
| --- | --- | --- | --- |
| `X-Timestamp` | Time an attempt was prepared, HMAC-signed. | **Fresh**, within freshness window. | Authentication/freshness. |
| `X-Nonce` | Single-use value per credential/audience, HMAC-signed. | **Fresh**, never reused. | Authentication/replay store. |
| `Idempotency-Key` | Identifies **one business intent** of principal/tenant within retention policy. | **Kept unchanged**. | Authorization first, then idempotency/business transaction. |
| `X-Signature` | MAC over method, target, signed headers, and body digest. | **Recomputed** when nonce/timestamp change. | Authentication. |

Example of two valid attempts for the **same order**:

```text
Attempt A
  X-Timestamp:    2026-11-28T02:00:00Z
  X-Nonce:        <random-A>
  Idempotency-Key: 75f0b6ac-d133-46b0-8f9d-d82d78529114
  X-Signature:    v1=<HMAC-A>
  Result:         201 {"orderId":42}

Attempt B, retry after timeout
  X-Timestamp:    2026-11-28T02:00:07Z
  X-Nonce:        <random-B>
  Idempotency-Key: 75f0b6ac-d133-46b0-8f9d-d82d78529114
  X-Signature:    v1=<HMAC-B>
  Result:         201 {"orderId":42}  (per illustrative contract)
```

Strings in `<...>` are placeholders. Attempt B **does not reuse** signature A because the signed timestamp and nonce changed. Both attempts pass HMAC/nonce; the second returns the **already-created order**, without creating a new order.

If the client resends **Attempt A verbatim**, anti-replay must reject it because nonce A was already claimed, **before** idempotency returns any cached response. That is expected: idempotency must never act as a shortcut bypassing authentication.

## 4. The Idempotency Contract Must Be Clear Before Writing Tests

This lesson uses an **illustrative** contract for `POST /v1/orders?channel=partner`. This is not a mandatory rule for all HTTP APIs.

| Property | V2 test policy |
| --- | --- |
| Header | Single `Idempotency-Key`, standard lowercase UUID value (36 chars). |
| Key scope | `(audience, authenticatedClientId, tenantId, idempotencyKey)`. Never take arbitrary client ID or tenant from headers. |
| Request fingerprint | Method + **raw target** + Content-Type + SHA-256(raw body bytes) in canonical representation. |
| First time with key | Atomic reserve or insert, execute business logic, store successful result. |
| Retry same key + same fingerprint | No new side effects; return **the exact stored status and response body** per contract. |
| Same key, different fingerprint | `409 Conflict` (or API-specific code), **do not** execute the new payload. |
| Key currently `IN_PROGRESS` | Contract may return `409`/`425`/`202` or wait for outcome; demo chooses **wait**. |
| Retention | E.g., **24 hours** from first acceptance; afterward the key may be reused per policy, and clients must know the limit. |
| Authentication/authorization failures | Never reserve the key when the request is unauthenticated or unauthorized. |
| Business result | Specify which outcomes are cached (successes, terminal 4xx, 5xx). Demo **only** simulates successful order creation. |
| Durable guarantee | Idempotency record and related side effects must be protected by transactions or proven recovery/outbox mechanisms. |

**24-hour retention is only an example.** In payment/order domains, duplicate protection may need to last much longer, even requiring unique business constraints independent of idempotency TTL. Once a key expires past retention, the server may treat it as new; tests must verify that policy is documented and causes no dangerous surprises.

### Two Easily Confused Conflict Policies

- **Same key, same fingerprint:** permitted to return the first attempt's result.
- **Same key, different fingerprint:** must reject or require generating a **different idempotency key** for the new intent; never arbitrarily overwrite the payload and run a second operation.

Never use `Idempotency-Key` as a secret or proof of identity. Being able to send a key string does not imply permission over another principal's records.

## 5. Canonical HMAC Requests Must Sign the Idempotency Key

If `Idempotency-Key` determines whether the backend creates a new order or returns a cached result, that header **affects business behavior** and must be bound by HMAC. Otherwise, an intermediary could alter the key of a signed request, causing wrong deduplication while the MAC remains valid.

The new illustrative contract `HMAC-SHA256-V2` extends V1 to sign `Idempotency-Key`; this is an **intentional version bump**.

```http
POST /v1/orders?channel=partner HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-202611
X-Timestamp: 2026-11-28T02:00:00Z
X-Nonce: Zq8DxKtUokcwPGNj3d_yvQ
Idempotency-Key: 75f0b6ac-d133-46b0-8f9d-d82d78529114
X-Signature: v2=<BASE64_FULL_HMAC_SHA256>

{"sku":"BK-42","quantity":2}
```

Canonical string (LF between lines, no trailing LF):

```text
HMAC-SHA256-V2
orders-api-prod
POST
/v1/orders?channel=partner
content-type:application/json
x-key-id:partner-a-202611
x-timestamp:2026-11-28T02:00:00Z
x-nonce:Zq8DxKtUokcwPGNj3d_yvQ
idempotency-key:75f0b6ac-d133-46b0-8f9d-d82d78529114
sha256:<LOWERCASE_SHA256_HEX_OF_RAW_BODY>
```

Strings in `<...>` are placeholders, not real signatures/digests. Policy:

- `HmacSHA256`, full 32-byte tag, **standard padded** Base64 (44 chars), `v2=` prefix making wire value **47 chars** long.
- Nonce header uses **unpadded** Base64URL of 16 CSPRNG bytes (22 chars).
- Timestamp UTC `YYYY-MM-DDTHH:mm:ssZ`, signed, freshness ±300 seconds.
- Method exact `POST`, target signed raw as `/v1/orders?channel=partner`.
- `Content-Type` exact `application/json`; `Content-Encoding` disallowed in the illustrative V2 contract.
- Server takes raw body bytes **before JSON parsing**, computes SHA-256, and builds the canonical string from the actual received request.
- `X-Key-Id` must map to an `ACTIVE` credential matching audience/version; never try multiple secrets/algorithms to force a MAC match.
- `Idempotency-Key` is a **single** and **signed** header, immutable after signing.

Signing math:

\[
d=\operatorname{SHA256}(\mathrm{rawBodyBytes}),\quad
T=\operatorname{HMAC}_{\mathrm{SHA256}}(K,\operatorname{UTF8}(C)),\quad
S=\texttt{v2=}\Vert\operatorname{Base64}(T).
\]

**Why is a new version needed?** In V1 of earlier examples, `Idempotency-Key` was absent from the canonical string. Adding a header while keeping the V1 name would cause old SDKs/providers to disagree. V2 demonstrates binding the new key with test vectors and clear rollout. Production needs **policy-authorized** version negotiation, never silently "trying V1 if V2 fails."

## 6. Properly Ordered End-to-End Test Pipeline

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway / HMAC Verifier
    participant N as Shared nonce store
    participant I as Idempotency store
    participant D as Business DB / Outbox

    C->>G: POST + new nonce N1 + idemKey K + HMAC V2
    G->>G: Format, credential, canonical HMAC, timestamp
    G->>N: Atomic claim (audience,keyId,N1)
    N-->>G: INSERTED
    G->>G: Authenticated -> Authorize client/tenant/scope
    G->>I: Reserve (principal,K) + fingerprint F
    I-->>G: Owner; first intent
    G->>D: Commit order + idempotency result atomically
    D-->>G: orderId=42
    G-->>C: 201 {"orderId":42}
    Note over C,G: Response may be lost after commit
    C->>G: Retry POST + new nonce N2 + same K/F + fresh HMAC V2
    G->>N: Atomic claim (...,N2)
    N-->>G: INSERTED
    G->>G: Authenticated -> Authorize
    G->>I: Lookup/reserve (principal,K) + F
    I-->>G: COMPLETED; cached result
    G-->>C: 201 {"orderId":42}; no additional commit
```

**Critical invariants:**

1. **Authentication must run for every attempt**, even retries seeking a cached response. Never skip HMAC or nonce checks because `Idempotency-Key` already exists in the store.
2. **Authorization must run against the authenticated principal** before retrieving the idempotency key's outcome. If permissions were revoked, policy may deny even if previously allowed; publish that behavior.
3. Idempotency keys must be **scoped by principal/tenant/audience** so no one receives someone else's cached response.
4. Check **request fingerprint** before returning prior results; if different, report conflict rather than running the new payload.
5. Reserve/complete/result and side effects need proper atomic/recovery mechanisms. Never report success if the backend has not committed.
6. When the outcome of claim/reserve/commit is unknown due to store failures, **never blindly re-run the operation**.

## 7. Designing Test Oracles: What Should Be Observed?

A strong idempotency test does not stop at `assertEquals(201, status)`. Use **three oracle layers**:

| Layer | What to prove | Evidence |
| --- | --- | --- |
| HTTP | Status/response body, key conflict, in-progress response, retry behavior. | Captured HTTP responses, request IDs, API contract. |
| Security | Each attempt has fresh nonce; V2 MAC signs idempotency key; actual principal identity; revoked keys, replays, `401`/`403`. | Trusted verifier events, nonce claim outcomes. |
| Business | **One and only one effect per intent** within contract conditions, no duplicate payments/events. | DB rows, ledger, outbox, unique constraints, idempotency records. |

Example valid assertions for two requests of the same intent:

```text
attemptA.status == 201
attemptB.status == 201
attemptA.responseBody == attemptB.responseBody
attemptA.orderId == attemptB.orderId
ordersCommittedForIntent(K, principal) == 1
outboxMessagesForIntent(K, principal) == 1
attemptA.nonce != attemptB.nonce
attemptA.signature != attemptB.signature
attemptA.idempotencyKey == attemptB.idempotencyKey
```

`attemptA.signature != attemptB.signature` is expected when nonce/timestamp change in HMAC; if random fixtures ever produce the same tag, inspect test wiring. Never rely solely on response bodies "looking identical" to prove no second side effect happened.

### Which Results Are Cached?

There is no single answer for every API. Some APIs cache **the first response including errors**, some cache **successes and certain final errors**, and some allow retrying uncommitted `5xx` infrastructure failures. Tests must follow the **published rules**:

- If validation fails before reserve, the key may remain unconsumed; a subsequent attempt with a fixed payload must still be a freshly signed attempt per contract.
- If the side effect committed yet the HTTP response was lost, retries must return the **committed old outcome** or safely query the outcome.
- While work is `IN_PROGRESS`, never start a second execution just because `COMPLETED` is not yet written.

## 8. State Machine and Concurrency: Where Bugs Hide

A production idempotency store can be modeled as:

```mermaid
flowchart LR
    A["ABSENT"] -->|Atomic reserve| B["IN_PROGRESS\nowner + request fingerprint"]
    B -->|Commit effect + result| C["COMPLETED\nstored status/body/reference"]
    B -->|Retry while active| B
    C -->|Same key + same fingerprint| C
    C -->|Different fingerprint| X["409 Conflict\nno side effect"]
    B -->|Worker crash/lease expiry| R["Recovery / reconciliation"]
    R -->|Proven committed| C
    R -->|Proven not committed| B
    R -->|Outcome unknown| U["Do not blindly execute again"]
```

### The Check-Then-Insert Bug

```java
// WRONG across multiple threads/processes:
if (!idempotencyStore.exists(scope, key)) {
    createOrder();                  // May commit twice
    idempotencyStore.put(scope, key, response);
}
```

Two workers both see the key absent and both execute business logic. **Atomic reserve** must occur **before** business logic starts, and completion/results must tie into a transaction/outbox or recovery mechanism preventing duplicate side effects.

### In-Progress Does Not Mean Failed

A second request arrives while the owner is still processing. Valid contract behaviors include:

- **Wait/join:** wait boundedly for the owner to finish, then return the same result.
- **Return conflict/in-progress:** `409 Conflict` or a contract-specific status code, optionally with `Retry-After`. Do not misuse `425 Too Early`, which is meant for HTTP early data.
- **Return accepted for async job:** `202` with operation ID / status URL.

No single choice fits every API; what matters is that the **second request creates no additional side effect**. If the owner dies, the system needs state reconciliation rather than deleting the entry to re-run when DB commit status is unknown.

### Transactions and Outboxes

Ideally, with an appropriate DB transaction:

```text
BEGIN TRANSACTION
  claim or lock idempotency row by (scope,key)
  verify fingerprint and state
  INSERT order (unique business intent)
  INSERT outbox event (unique event intent)
  UPDATE idempotency row = COMPLETED + response reference
COMMIT
```

This is **architectural pseudocode**, not SQL runnable on every database. For external payment providers or emails, DB transactions do not span network calls; you need **provider idempotency keys**, transactional outboxes, consumer deduplication, and reconciliation. Inject crashes between steps in tests.

## 9. Mandatory Test Case Suite

| Test ID | Input / execution | Expected |
| --- | --- | --- |
| `IDEM-01` | One HMAC V2 POST, new key, fresh nonce. | `201`, creates one order and one idempotency record. |
| `IDEM-02` | Retry **fresh nonce/timestamp/signature**, same key and raw body. | Same `orderId`/status/body, effect count unchanged. |
| `IDEM-03` | Replay **exact request**, same nonce/signature. | Authentication rejects replay (`401` or per contract), never bypasses to cached result. |
| `IDEM-04` | Same key/principal, different body, properly re-signed HMAC. | `409 Conflict`, no new effect. |
| `IDEM-05` | Same key, different method/target (multi-route endpoint). | Conflict or method/target scoping **per contract**, never returns wrong cached result. |
| `IDEM-06` | Two POSTs same key/fingerprint arriving **concurrently**, distinct nonces. | One effect; both responses follow in-progress/replay contract. |
| `IDEM-07` | Two gateways to two instances/regions, same key. | Same single-effect invariant per consistency policy; no local-only store. |
| `IDEM-08` | Response dropped **after commit**. | Retry retrieves old result; no extra commit. |
| `IDEM-09` | Owner dies **after reserve before business**. | Clean recovery, no permanent lock; no duplicate run. |
| `IDEM-10` | Owner dies **after business commit before complete**. | Effect reconciled; not run a second time. |
| `IDEM-11` | Idempotency store timeout/error. | Fail closed / proper unavailable status, no blind business run. |
| `IDEM-12` | Nonce store timeout. | Authentication fails; business key not reserved. |
| `IDEM-13` | Revoked credential or invalid HMAC. | `401`, no cached response read and no effect created. |
| `IDEM-14` | Valid HMAC without scope/tenant permission. | `403`; never leaks another principal's outcome. |
| `IDEM-15` | Two different principals/tenants use same idempotency key string. | Two independent scopes; no cross-disclosure. |
| `IDEM-16` | Rotation from key A to key B of **same client**, then retry. | Per client scope: recognizes same intent and returns old outcome. |
| `IDEM-17` | TTL expires per contract, then key reused. | Behavior **matches policy**; never claim eternal at-most-once. |
| `IDEM-18` | Missing/malformed key or duplicate `Idempotency-Key`. | Rejected before side effects; never pick first/last. |
| `IDEM-19` | Same key with altered `Content-Type`/body encoding. | Fingerprint conflict or policy rejection, never re-serialize to pass. |
| `IDEM-20` | Proxy retry/redirect alters target or strips signed key. | HMAC mismatch or policy rejection, no bypass. |
| `IDEM-21` | Two attempts with distinct nonces, same intent, high concurrency. | Effect metric equals one; atomicity holds. |
| `IDEM-22` | One request returns validation error, client fixes payload with same key. | Follows reserve/cache contract explicitly; never guess. |
| `IDEM-23` | Same key with response body backend might serialize differently. | Result replay uses saved outcome / canonical representation per contract. |
| `IDEM-24` | Repeated response despite authorization changing between retries. | Re-authorize per policy before returning cached result; no data leak. |

**Do not test only the happy path.** Cases `IDEM-06`–`IDEM-12` directly expose race/crash/lost-response bugs; `IDEM-13`–`IDEM-16` verify idempotency never breaks authentication trust boundaries.

## 10. Java 17: Self-Contained Demo Testing HMAC, Nonces, and Idempotency

The following program **uses JDK 17** with no frameworks. It models **request fields after ingress parsing**, without real HTTP sockets, to focus on invariants across the two layers:

- Each attempt carries a UTC timestamp, 16-byte CSPRNG unpadded Base64URL nonce, and lowercase UUID `Idempotency-Key`.
- `HMAC-SHA256-V2` signs **idempotency key along with timestamp/nonce, method, raw target, and body digest**.
- Verifier checks ACTIVE/audience credential, full tag via `MessageDigest.isEqual`, ±300s freshness, and atomic nonce claim.
- Business store scopes keys by **authenticated client/tenant/audience**, not key ID; hence key rotation preserves idempotency.
- Business store verifies **fingerprint** and uses `synchronized` to **prevent running business logic twice inside the demo JVM**.
- Tests exact replay, fresh-nonce retry, key conflict, principal scoping, rotation, MAC tampering, nonce-store outage, and **two concurrent threads**.

**Limitations:** `synchronized` and `HashMap` do not make idempotency durable across multiple nodes or crashes. The demo omits database transactions/outboxes, TLS/HTTP parsers, distributed nonce stores, and recovery; those require separate integration/chaos tests.

Save as `IdempotencyHmacV2TestDemo.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeParseException;
import java.time.temporal.ChronoUnit;
import java.util.Arrays;
import java.util.Base64;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class IdempotencyHmacV2TestDemo {
    private static final String VERSION = "HMAC-SHA256-V2";
    private static final String AUDIENCE = "orders-api-prod";
    private static final String TARGET = "/v1/orders?channel=partner";
    private static final String TYPE = "application/json";
    private static final String SIG_PREFIX = "v2=";
    private static final long WINDOW = 300;
    private static final long MARGIN = 30;

    private IdempotencyHmacV2TestDemo() {}

    public record Credential(
            String keyId, String clientId, String tenantId,
            boolean active, String audience, byte[] secret,
            Set<String> scopes) {
        public Credential {
            secret = secret.clone();
            scopes = Set.copyOf(scopes);
        }
        @Override
        public byte[] secret() {
            return secret.clone();
        }
    }

    public record Principal(
            String clientId, String tenantId, Set<String> scopes) {
        public Principal {
            scopes = Set.copyOf(scopes);
        }
    }

    public record SignedRequest(
            String method, String rawTarget, String contentType,
            String keyId, String timestamp, String nonce,
            String idempotencyKey, byte[] body, String signature) {
        public SignedRequest {
            if (body != null) {
                body = body.clone();
            }
        }
        @Override
        public byte[] body() {
            return body == null ? null : body.clone();
        }
    }

    public enum AuthStatus {
        AUTHENTICATED, BAD_REQUEST, INVALID_CREDENTIAL,
        INVALID_SIGNATURE, NOT_FRESH, REPLAY, UNAVAILABLE
    }

    public record AuthResult(AuthStatus status, Principal principal) {
        public AuthResult {
            if ((status == AuthStatus.AUTHENTICATED)
                    != (principal != null)) {
                throw new IllegalArgumentException("Principal invariant");
            }
        }
        static AuthResult deny(AuthStatus status) {
            return new AuthResult(status, null);
        }
        static AuthResult allow(Principal principal) {
            return new AuthResult(AuthStatus.AUTHENTICATED, principal);
        }
    }

    public static class StoreUnavailable extends Exception {}

    public interface NonceStore {
        boolean claim(String key, Instant expiresAt, Instant now)
                throws StoreUnavailable;
    }

    /** Test only: atomic within ONE JVM, not distributed. */
    public static final class LocalNonceStore implements NonceStore {
        private final Map<String, Instant> records = new HashMap<>();

        @Override
        public synchronized boolean claim(
                String key, Instant expiresAt, Instant now) {
            records.entrySet().removeIf(
                    e -> !e.getValue().isAfter(now));
            if (!expiresAt.isAfter(now) || records.containsKey(key)) {
                return false;
            }
            records.put(key, expiresAt);
            return true;
        }
    }

    private static boolean validUuid(String key) {
        if (key == null || key.length() != 36) {
            return false;
        }
        try {
            return UUID.fromString(key).toString().equals(key);
        } catch (IllegalArgumentException invalid) {
            return false;
        }
    }

    private static String newNonce(SecureRandom random) {
        byte[] bytes = new byte[16];
        random.nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(bytes);
    }

    private static boolean validNonce(String nonce) {
        if (nonce == null || nonce.length() != 22) {
            return false;
        }
        try {
            byte[] bytes = Base64.getUrlDecoder().decode(nonce);
            return bytes.length == 16
                    && Base64.getUrlEncoder().withoutPadding()
                            .encodeToString(bytes).equals(nonce);
        } catch (IllegalArgumentException invalid) {
            return false;
        }
    }

    private static Instant strictTimestamp(String timestamp) {
        if (timestamp == null || !timestamp.matches(
                "[0-9]{4}-[0-9]{2}-[0-9]{2}T"
                + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z")) {
            throw new IllegalArgumentException("Bad timestamp syntax");
        }
        try {
            Instant instant = Instant.parse(timestamp);
            if (!instant.truncatedTo(ChronoUnit.SECONDS)
                    .toString().equals(timestamp)) {
                throw new IllegalArgumentException("Noncanonical time");
            }
            return instant;
        } catch (DateTimeParseException invalid) {
            throw new IllegalArgumentException("Invalid timestamp", invalid);
        }
    }

    private static boolean validShape(SignedRequest r) {
        if (r == null
                || !"POST".equals(r.method())
                || !TARGET.equals(r.rawTarget())
                || !TYPE.equals(r.contentType())
                || r.keyId() == null
                || !r.keyId().matches("[A-Za-z0-9_-]{1,80}")
                || !validNonce(r.nonce())
                || !validUuid(r.idempotencyKey())
                || r.body() == null || r.body().length > 8192) {
            return false;
        }
        try {
            strictTimestamp(r.timestamp());
            return true;
        } catch (IllegalArgumentException malformed) {
            return false;
        }
    }

    private static String bodySha256(byte[] bytes)
            throws GeneralSecurityException {
        return HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(bytes));
    }

    private static byte[] canonicalBytes(SignedRequest r)
            throws GeneralSecurityException {
        String canonical = String.join("\n",
                VERSION, AUDIENCE, r.method(), r.rawTarget(),
                "content-type:" + r.contentType(),
                "x-key-id:" + r.keyId(),
                "x-timestamp:" + r.timestamp(),
                "x-nonce:" + r.nonce(),
                "idempotency-key:" + r.idempotencyKey(),
                "sha256:" + bodySha256(r.body()));
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmac(byte[] secret, byte[] message)
            throws GeneralSecurityException {
        if (secret == null || secret.length < 32) {
            throw new GeneralSecurityException("Invalid test credential");
        }
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(message);
    }

    private static byte[] decodeTag(String wire) {
        if (wire == null || wire.length() != 47
                || !wire.startsWith(SIG_PREFIX)) {
            return null;
        }
        String encoded = wire.substring(SIG_PREFIX.length());
        if (!encoded.matches("[A-Za-z0-9+/]{43}=")) {
            return null;
        }
        try {
            byte[] bytes = Base64.getDecoder().decode(encoded);
            return bytes.length == 32
                    && Base64.getEncoder().encodeToString(bytes)
                            .equals(encoded) ? bytes : null;
        } catch (IllegalArgumentException invalid) {
            return null;
        }
    }

    public static SignedRequest signForTest(
            Credential c, String timestamp, String nonce,
            String idemKey, byte[] body)
            throws GeneralSecurityException {
        SignedRequest draft = new SignedRequest(
                "POST", TARGET, TYPE, c.keyId(), timestamp,
                nonce, idemKey, body, null);
        if (!validShape(draft)) {
            throw new IllegalArgumentException("Invalid test request");
        }
        String sig = SIG_PREFIX + Base64.getEncoder().encodeToString(
                hmac(c.secret(), canonicalBytes(draft)));
        return new SignedRequest(
                draft.method(), draft.rawTarget(), draft.contentType(),
                draft.keyId(), timestamp, nonce, idemKey, body, sig);
    }

    public static final class Verifier {
        private final Map<String, Credential> registry;
        private final NonceStore nonces;
        private final Clock clock;

        Verifier(Map<String, Credential> registry,
                NonceStore nonces, Clock clock) {
            this.registry = registry;
            this.nonces = nonces;
            this.clock = clock;
        }

        AuthResult authenticate(SignedRequest r) {
            if (!validShape(r)) {
                return AuthResult.deny(AuthStatus.BAD_REQUEST);
            }
            Credential c = registry.get(r.keyId());
            if (c == null || !c.active()
                    || !AUDIENCE.equals(c.audience())
                    || !r.keyId().equals(c.keyId())) {
                return AuthResult.deny(AuthStatus.INVALID_CREDENTIAL);
            }
            byte[] supplied = decodeTag(r.signature());
            if (supplied == null) {
                return AuthResult.deny(AuthStatus.INVALID_SIGNATURE);
            }
            try {
                byte[] expected = hmac(c.secret(), canonicalBytes(r));
                if (!MessageDigest.isEqual(expected, supplied)) {
                    return AuthResult.deny(AuthStatus.INVALID_SIGNATURE);
                }
            } catch (GeneralSecurityException providerError) {
                return AuthResult.deny(AuthStatus.UNAVAILABLE);
            }

            Instant now = clock.instant();
            Instant signedTime = strictTimestamp(r.timestamp());
            if (signedTime.isBefore(now.minusSeconds(WINDOW))
                    || signedTime.isAfter(now.plusSeconds(WINDOW))) {
                return AuthResult.deny(AuthStatus.NOT_FRESH);
            }
            String replayKey = AUDIENCE + ":" + c.keyId() + ":" + r.nonce();
            Instant expiresAt = signedTime.plusSeconds(WINDOW + MARGIN);
            try {
                if (!nonces.claim(replayKey, expiresAt, now)) {
                    return AuthResult.deny(AuthStatus.REPLAY);
                }
            } catch (StoreUnavailable error) {
                return AuthResult.deny(AuthStatus.UNAVAILABLE);
            }
            Principal principal = new Principal(
                    c.clientId(), c.tenantId(), c.scopes());
            return AuthResult.allow(principal);
        }
    }

    public record Response(int status, String body, boolean reused) {}

    public record Scope(
            String audience, String clientId, String tenantId, String key) {}

    private record Saved(
            String fingerprint, int status, String body) {}

    /**
     * Demonstrates an atomic critical section INSIDE ONE JVM.
     * In production, use a database transaction/unique constraint
     * and an outbox or recovery strategy for external effects.
     */
    public static final class IdempotentOrders {
        private final Map<Scope, Saved> results = new HashMap<>();
        private int orderCount = 0;

        public synchronized Response create(
                Principal principal, SignedRequest request) {
            Scope scope = new Scope(
                    AUDIENCE, principal.clientId(),
                    principal.tenantId(), request.idempotencyKey());
            String fingerprint;
            try {
                fingerprint = String.join("\n",
                        request.method(), request.rawTarget(),
                        request.contentType(), bodySha256(request.body()));
            } catch (GeneralSecurityException error) {
                throw new IllegalStateException("SHA-256 unavailable", error);
            }

            Saved old = results.get(scope);
            if (old != null) {
                if (!old.fingerprint().equals(fingerprint)) {
                    return new Response(
                            409, "{\"error\":\"idempotency_conflict\"}", false);
                }
                return new Response(old.status(), old.body(), true);
            }

            // Both the simulated side effect and its result are under
            // one synchronized critical section, ONLY in this JVM.
            int id = ++orderCount;
            String resultBody = "{\"orderId\":" + id + "}";
            Saved saved = new Saved(fingerprint, 201, resultBody);
            results.put(scope, saved);
            return new Response(201, resultBody, false);
        }

        public synchronized int committedOrders() {
            return orderCount;
        }
    }

    public static final class Gateway {
        private final Verifier verifier;
        private final IdempotentOrders orders;

        Gateway(Verifier verifier, IdempotentOrders orders) {
            this.verifier = verifier;
            this.orders = orders;
        }

        Response handle(SignedRequest request) {
            AuthResult auth = verifier.authenticate(request);
            if (auth.status() != AuthStatus.AUTHENTICATED) {
                int status = auth.status() == AuthStatus.UNAVAILABLE ? 503
                        : auth.status() == AuthStatus.BAD_REQUEST ? 400 : 401;
                return new Response(
                        status, "{\"error\":\"authentication_failed\"}", false);
            }
            if (!auth.principal().scopes().contains("orders:create")) {
                return new Response(
                        403, "{\"error\":\"forbidden\"}", false);
            }
            // Only authenticated AND authorized principal reaches store.
            return orders.create(auth.principal(), request);
        }
    }

    private static void expect(
            int status, Response response, String description) {
        if (response.status() != status) {
            throw new AssertionError(description
                    + ": expected " + status + ", got " + response.status());
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] keyA = new byte[32];
        byte[] keyRotated = new byte[32];
        byte[] keyB = new byte[32];
        Arrays.fill(keyA, (byte) 0x4a);
        Arrays.fill(keyRotated, (byte) 0x4b);
        Arrays.fill(keyB, (byte) 0x4c);

        Credential partnerA = new Credential(
                "partner-a-202611", "partner-a", "tenant-42",
                true, AUDIENCE, keyA, Set.of("orders:create"));
        Credential rotatedA = new Credential(
                "partner-a-202702", "partner-a", "tenant-42",
                true, AUDIENCE, keyRotated, Set.of("orders:create"));
        Credential partnerB = new Credential(
                "partner-b-202611", "partner-b", "tenant-99",
                true, AUDIENCE, keyB, Set.of("orders:create"));
        Map<String, Credential> registry = Map.of(
                partnerA.keyId(), partnerA,
                rotatedA.keyId(), rotatedA,
                partnerB.keyId(), partnerB);

        Clock fixed = Clock.fixed(
                Instant.parse("2026-11-28T02:00:30Z"), ZoneOffset.UTC);
        SecureRandom random = new SecureRandom();
        LocalNonceStore nonces = new LocalNonceStore();
        IdempotentOrders business = new IdempotentOrders();
        Gateway gateway = new Gateway(
                new Verifier(registry, nonces, fixed), business);

        byte[] body = "{\"sku\":\"BK-42\",\"quantity\":2}"
                .getBytes(StandardCharsets.UTF_8);
        String timestamp = "2026-11-28T02:00:00Z";
        String intentKey = UUID.randomUUID().toString();

        SignedRequest first = signForTest(
                partnerA, timestamp, newNonce(random), intentKey, body);
        Response committed = gateway.handle(first);
        expect(201, committed, "first attempt");
        if (committed.reused() || business.committedOrders() != 1) {
            throw new AssertionError("Initial commit invariant failed");
        }

        // Simulate lost HTTP response AFTER commit: ignore committed,
        // then send a NEW signed attempt with same business intent key.
        SignedRequest retry = signForTest(
                partnerA, timestamp, newNonce(random), intentKey, body);
        Response cached = gateway.handle(retry);
        expect(201, cached, "retry after lost response");
        if (!cached.reused()
                || !cached.body().equals(committed.body())
                || business.committedOrders() != 1) {
            throw new AssertionError("Retry caused duplicate effect");
        }

        // Replaying the exact same signed request is an AUTH failure.
        expect(401, gateway.handle(first), "same nonce replay");
        if (business.committedOrders() != 1) {
            throw new AssertionError("Replay reached business");
        }

        // Same principal + key but different body must conflict.
        byte[] changed = "{\"sku\":\"BK-42\",\"quantity\":3}"
                .getBytes(StandardCharsets.UTF_8);
        SignedRequest conflict = signForTest(
                partnerA, timestamp, newNonce(random), intentKey, changed);
        expect(409, gateway.handle(conflict), "changed payload");
        if (business.committedOrders() != 1) {
            throw new AssertionError("Key conflict created order");
        }

        // A different authenticated principal has an independent scope.
        SignedRequest otherPrincipal = signForTest(
                partnerB, timestamp, newNonce(random), intentKey, body);
        expect(201, gateway.handle(otherPrincipal), "other principal");
        if (business.committedOrders() != 2) {
            throw new AssertionError("Cross-principal scope failure");
        }

        // Rotation should NOT turn the same principal's intent into
        // a new order when idempotency scope is clientId+tenantId.
        SignedRequest afterRotation = signForTest(
                rotatedA, timestamp, newNonce(random), intentKey, body);
        Response rotatedRetry = gateway.handle(afterRotation);
        expect(201, rotatedRetry, "credential rotation retry");
        if (!rotatedRetry.reused()
                || !rotatedRetry.body().equals(committed.body())
                || business.committedOrders() != 2) {
            throw new AssertionError("Rotation bypassed idempotency");
        }

        // Tamper with signed body while retaining the signature.
        SignedRequest tampered = new SignedRequest(
                first.method(), first.rawTarget(), first.contentType(),
                first.keyId(), first.timestamp(), newNonce(random),
                first.idempotencyKey(), changed, first.signature());
        expect(401, gateway.handle(tampered), "tampered signature");
        if (business.committedOrders() != 2) {
            throw new AssertionError("Tampered request reached business");
        }

        // Nonce store outage => fail closed, before idempotency lookup.
        NonceStore offline = (key, until, now) -> {
            throw new StoreUnavailable();
        };
        Gateway unavailableGateway = new Gateway(
                new Verifier(registry, offline, fixed), business);
        SignedRequest fresh = signForTest(
                partnerA, timestamp, newNonce(random),
                UUID.randomUUID().toString(), body);
        expect(503, unavailableGateway.handle(fresh),
                "nonce storage outage");
        if (business.committedOrders() != 2) {
            throw new AssertionError("Store outage reached business");
        }

        // Concurrent NEW attempts of the SAME business intent:
        // their nonces differ, but the order must be created once.
        String concurrentKey = UUID.randomUUID().toString();
        SignedRequest concurrentA = signForTest(
                partnerA, timestamp, newNonce(random), concurrentKey, body);
        SignedRequest concurrentB = signForTest(
                partnerA, timestamp, newNonce(random), concurrentKey, body);
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch start = new CountDownLatch(1);
        Callable<Response> taskA = () -> {
            start.await();
            return gateway.handle(concurrentA);
        };
        Callable<Response> taskB = () -> {
            start.await();
            return gateway.handle(concurrentB);
        };
        try {
            Future<Response> fa = pool.submit(taskA);
            Future<Response> fb = pool.submit(taskB);
            start.countDown();
            Response ra = fa.get();
            Response rb = fb.get();
            expect(201, ra, "concurrent A");
            expect(201, rb, "concurrent B");
            if (!ra.body().equals(rb.body())
                    || ra.reused() == rb.reused()
                    || business.committedOrders() != 3) {
                throw new AssertionError("Concurrent idempotency failed");
            }
        } finally {
            pool.shutdownNow();
        }

        System.out.println(
                "HMAC, nonce, retry, conflict, rotation, concurrency passed.");
        System.out.println("Business orders committed = "
                + business.committedOrders());
    }
}
```

### Expected Output

```text
HMAC, nonce, retry, conflict, rotation, concurrency passed.
Business orders committed = 3
```

The three orders in the test correspond to: one intent from partner A, one **independent** intent from partner B despite reusing the same key string, and one separate intent sent concurrently by partner A. Retries, conflicts, tampering, replays, and nonce-store outages **create no additional orders**.

### Meaning and Limits of the Example

- `LocalNonceStore` and `IdempotentOrders` use `synchronized` inside a single JVM; this only proves **correctness when requests traverse the same object in one process**.
- `Response.reused` is only an internal test flag. Production wire responses need not include it; this contract requires **status/body** to match the stored record.
- `Gateway.handle` authenticates and authorizes **before** checking/allocating the idempotency record; another principal cannot retrieve cached results.
- `Scope` includes audience + clientId + tenantId + key, rather than key ID. Thus both `ACTIVE` credentials of the same principal during rotation see the same business intent.
- Fingerprint includes method, raw target, content type, SHA-256(raw body). Changing JSON whitespace also changes the fingerprint under the **raw bytes** contract; for semantic JSON equivalence, define a versioned canonical JSON format rather than letting SDKs parse/re-serialize arbitrarily.
- The MAC tampering test shows that **the idempotency cache never returns outcomes before authentication**.
- The lost-response test illustrates server commit followed by client retry **with a fresh attempt**; it does not simulate real networking or crash/persistence.
- The concurrency test proves **one effect within one JVM**. Proving production safety requires multiple processes, real storage, and fault injection.
- Demo HTTP ingress is simulated with `SignedRequest`, so it does not check duplicate headers, HTTP/2 `:path`, path rewrites, content coding, TLS, or framing. That is the role of integration tests.
- `secret` uses dummy bytes for testing; production credentials need a secret manager/HSM, `ACTIVE`/expiry/revocation policies, and never logging secrets.

## 11. Testing Concurrency Properly for Distributed Systems

A test of "two Java threads calling the same synchronized `HashMap`" is helpful for learning, **yet insufficient** to claim idempotency holds across a multi-instance system.

### Designing Multi-Instance Integration Tests

1. Deploy at least **two gateways/verifiers** and **two business instances** sharing the same nonce store / idempotency database matching production topology.
2. Create **one business intent** with a new idempotency key, prepare `N` signed attempts with **distinct nonces**, **valid HMACs**, and the same principal, raw target, and payload.
3. Fire attempts **concurrently** (barrier), distributed through a load balancer or directly across permitted instances/regions.
4. Record `requestId`, verifier node, nonce claim, idempotency reserve outcome, business transaction ID, order ID, outbox ID, and HTTP response.
5. Assert **one side effect** in DB/ledger; remaining attempts wait/get cached/in-progress per contract, with no two owners committing.
6. Repeat with **10, 100, and 1,000** attempts per capacity test plan within safe test-environment bounds.
7. Repeat during rolling deploys, autoscaling, and failovers — **never** mistake passing capacity tests for passing chaos tests.

**Never run heavy mutation loads in production** solely to benchmark concurrency. Use test environments with mock payment/email providers or harmless fixtures, configure cleanup, and cap load.

### Actively Widening Race Windows

To test races reliably, place barriers or fault injection **right after reserve and before commit**, rather than merely launching two requests "roughly at the same time" and hoping they collide.

```text
Worker A: reserve(K,F) -> OWNER
Worker B: reserve(K,F) -> IN_PROGRESS / JOIN
Worker A: BEGIN TRANSACTION
Worker A: INSERT order
Worker A: COMMIT order + idem result
Worker B: GET same completed result
Expected: COMMITTED effects count = 1
```

If you ever observe:

```text
Worker A: reserve(K,F) -> OWNER
Worker B: reserve(K,F) -> OWNER
```

that is a **critical** signal requiring investigation into uniqueness, namespaces, database isolation, or failovers. Before concluding, verify log events truly reflect **two separate claims from different requests**, not duplicate log pipeline emission.

## 12. Testing Network Failures and Crashes at Exact Cut Points

Idempotency must cope with **uncertainty** when client or backend loses connectivity. Use controlled fault injection:

| Breakpoint | Symptom | Invariant to verify |
| --- | --- | --- |
| Before server receives request. | Client connection error. | No side effect; fresh retry can execute for the first time. |
| After HMAC/nonce claim, before reserve. | Attempt failed, nonce consumed. | Retry needs fresh nonce; no order created before reserve. |
| After reserve `IN_PROGRESS`, before DB write. | Owner died / timed out. | Recovery prevents permanent deadlock; verifies uncommitted before continuing. |
| After DB order insert, before DB commit. | Transaction rolls back. | No orphaned committed order if transaction actually rolled back. |
| **After order commit, before saving idempotency `COMPLETED`** if separate transactions. | Inconsistent state. | **Never** blindly re-execute; reconcile by business intent / unique constraints. |
| After **atomic order + idempotency result commit**, before HTTP response. | Client sees timeout while DB committed. | Retry with fresh nonce and same key returns cached result; one order. |
| After DB outbox commit, before external worker sends. | Pending event. | Idempotent consumer or provider dedupe; no double external side effect. |
| After external provider accepts payment, before response/ack. | Provider outcome unclear. | Query provider by idempotency reference; never blindly recharge. |
| Redis/DB failover between two concurrent requests. | Timeout / unknown claim. | Fail closed or recovery protects uniqueness; never two commits. |
| Full service restart while database persists. | In-memory cache empty. | Retries remain idempotent via **durable store**, independent of process memory. |

**The "commit then lost response" test is mandatory.** Clients cannot tell the server committed, so only an idempotency record or business-intent query recovers cleanly.

### Distinguishing the Two TTL Types

- **Nonce TTL:** must last until after the signed timestamp stops being fresh, e.g., `signedTimestamp + allowedPast + safetyMargin`, nearly **600 seconds** from earliest receipt for a ±300s window.
- **Idempotency retention:** business policy, e.g., 24 hours, 7 days, or longer; driven by duplication risk, client retry windows, and data regulations.

Never share one TTL across both mechanisms just because both store keys. A shorter nonce TTL can let **old replays be accepted**; a shorter idempotency TTL than business needs can make **retries create new orders** after record deletion.

## 13. Testing Security Boundaries: HMAC and Authorization Never Bypassed

When implementing idempotency middleware, it is easy to introduce this flaw:

```java
// WRONG: look up cached result BEFORE authentication/authorization.
Response cached = idempotencyCache.get(idempotencyKey);
if (cached != null) {
    return cached;
}
return authenticateAndExecute(request);
```

A caller lacking the shared secret who guesses or learns an idempotency key can fetch another principal's response. This is an **authorization or data-leak vulnerability**, not merely an idempotency bug.

Right order:

```text
HTTP parse + signed fields validation
  → ACTIVE credential lookup + canonical MAC verify
  → timestamp freshness + atomic nonce claim
  → trusted principal
  → authorize method/resource/tenant/scope
  → lookup/reserve (principal-scoped idempotency key)
  → fingerprint match / wait / cached result / execute
```

Special cases to test:

1. **Wrong MAC + real order key:** do not return cached order; authentication fails.
2. **Principal B uses same key as A:** cannot see A's response/data; separate scopes.
3. **Principal A revoked:** cannot keep fetching cached responses with the revoked credential.
4. **Principal A authenticated yet lost `orders:create` scope:** enforce policy before returning cached results; never grant permissions from previously cached results.
5. **Tenant changes across submissions:** verify tenant mapping from registry; if principal/tenant differs, never read old records across scopes.
6. **Credential key rotation A→B:** while principal keeps the same client/tenant, an intent must be recognized as before; never inadvertently scope by key ID.
7. **Gateway injects principal header:** backend must trust context produced by a trusted gateway over a protected internal channel, never trusting an internet-supplied `X-Authenticated-Client`.

**Authorization vs. authentication:** HMAC proves secret possession and signed-field integrity, nonce/timestamp protect freshness, and authorization decides which **resources, tenants, scopes, and fields** the client may act upon. Idempotency only prevents duplicate side effects; it grants zero permissions.

## 14. Key Rotation, Proxies, and HTTP Details to Test

### 14.1. Credential Rotation

During overlap, `partner-a-202611` (secret A) and `partner-a-202702` (secret B) are both `ACTIVE`, both mapping to `clientId=partner-a, tenantId=tenant-42`. If the client creates an order with A and retries with B, the **principal-scoped** idempotency store must still return the old result if that is the contract. A **key-ID-scoped** replay store gives the two nonces distinct scopes — no contradiction, because they guard different layers.

`REVOKED` credentials must still be rejected at authentication **before** querying cached results. Never try old secrets when a MAC fails under a new key ID.

### 14.2. Proxy/Gateway Request Transformations

| Transformation | Test expectation |
| --- | --- |
| HTTP/1.1 → HTTP/2/3 lowercases **header names** only. | Headers retain meaning; MAC unchanged if name canonicalization is right. |
| Gateway alters `Idempotency-Key` or `X-Nonce` **value**. | MAC mismatch; never create a record under the tampered key. |
| Proxy drops one `Idempotency-Key` from duplicate headers. | Ingress rejects duplicates before merging; never "pick first/last." |
| Proxy rewrites raw URI/query. | If method/target are signed raw, MAC mismatches or verify at edge and pass trusted context. |
| Proxy re-serializes JSON / alters UTF-8 or compresses body. | Body digest differs or content-coding policy rejects. |
| CDN auto-retries POST upstream. | No extra side effects whether attempt carries same nonce or fresh nonce. |
| Gateway verifies then routes to backend with mismatched principal/route. | Backend rejects trust mismatch; never reads wrong-tenant cached result. |
| Proxy holds connection while backend resets after commit. | Client may see `502`/`504`; retry with same key returns same business result. |

Never use client-supplied `X-Original-URI`/`X-Forwarded-*` as original proof to "fix signatures." If the gateway verifies before rewriting, bind effective route/resource and pass the authenticated principal over a protected internal channel.

### 14.3. Distinguishing HTTP Statuses

| Outcome | Meaning |
| --- | --- |
| `201 Created` | First creation succeeded; demo returns the same `201` on retry. |
| `200 OK` | Some APIs may choose this status for cached results if published in the contract. |
| `202 Accepted` | Asynchronous task accepted; test status/operation ID. |
| `409 Conflict` | May mean **same key, different fingerprint**, or in-progress per policy; distinguish via error code. |
| `401 Unauthorized` | HMAC/credential/freshness/replay failure; never bypass via cache read. |
| `403 Forbidden` | Authenticated yet lacks permission; never leak cached results. |
| `422 Unprocessable Content` | Syntactically valid payload rejected by business rules; cache policy must be clear. |
| `429`/`503` | Rate limit or temporary service error; retry with backoff, fresh nonce, and idempotency per contract. |

If using `401` for custom HMAC, the API must define an appropriate `WWW-Authenticate` challenge aligning with HTTP authentication semantics and the protocol. Never reply externally with sensitive details like "key B exists yet signature failed at byte 7."

## 15. Testing Retention, Cleanup, and Business Uniqueness

An idempotency record typically contains `principalScope`, `idempotencyKey`, `requestFingerprint`, `state`, `resultReference`, `createdAt`, and `expiresAt`.

### Three Milestones to Check

1. **Before retention expiry:** same key/fingerprint must return the cached result with no new effect.
2. **At the exact expiry boundary:** contract defines boundary clearly; if cleanup runs asynchronously, expiry races must never produce two owners.
3. **After expiry:** if key reuse is allowed, understand the risk of creating a new business intent; for flows that must remain unique for days, add a more durable business key.

**Never equate "24h idempotency cache TTL" with "one order per lifetime."** If business rules require unique `merchantOrderReference`, add a unique constraint or business-level ledger. TTL is an API retry window, not automatically the entire transaction lifecycle.

### Illustrative SQL Schema

```sql
-- DDL pseudocode for a PostgreSQL-style RDBMS.
CREATE TABLE idempotency_records (
    audience          TEXT NOT NULL,
    client_id         TEXT NOT NULL,
    tenant_id         TEXT NOT NULL,
    idem_key          TEXT NOT NULL,
    request_fp        TEXT NOT NULL,
    state             TEXT NOT NULL,
    result_ref        TEXT,
    created_at        TIMESTAMPTZ NOT NULL,
    expires_at        TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (audience, client_id, tenant_id, idem_key)
);

-- Business-level uniqueness must be defined by the domain.
CREATE UNIQUE INDEX uniq_orders_external_reference
    ON orders(tenant_id, merchant_order_reference);
```

The `orders` table is assumed to exist — this is an **architectural pattern**, not a migration runnable verbatim against an empty DB. In practice, design transaction isolation, indexes, cleanup, encryption/PII, and `IN_PROGRESS` ownership/recovery.

### Querying Side-Effect Verification

```sql
-- For an orders schema with idempotency scope or external reference.
SELECT tenant_id, merchant_order_reference, COUNT(*) AS created_count
FROM orders
WHERE merchant_order_reference = 'fixture-order-742'
GROUP BY tenant_id, merchant_order_reference;
```

Test passes when **`count = 1`** for a fixture meant to be unique. If outbox or payment records exist, **also check** event counts or external transaction counts, not just order rows.

## 16. Planning Fault Injection and CI

A multi-tiered strategy:

| Test tier | When run | Priority cases |
| --- | --- | --- |
| Unit | Every commit/PR | Fingerprint, scope, UUID format, key mismatch, state machine, response replay, MAC-signed key. |
| Component | Every PR or nightly | Real DB/Redis test containers, uniqueness, concurrency, TTL, transaction retries. |
| API integration | Every release | HTTPS + HMAC V2 + real gateway/HTTP client; 401/403/409, duplicate headers, proxy behavior. |
| Fault-injection/chaos | Nightly or before infra changes | Kill worker after reserve/commit, drop responses, Redis failover, DB primary switchover, clock skew. |
| Load/soak | Per SLO / periodic | 10–1000 parallel attempts on one intent in test env; leaks/latency/store pressure. |
| Disaster recovery | Before architecture rollout | Store/DB restore, replication lag, retention, and post-restart idempotency. |

### Test Data Must Be Environment-Isolated

- Create dedicated test credentials/secrets; never copy production shared secrets.
- Generate a fresh intent ID/`Idempotency-Key` per test so prior cases do not cross-contaminate tests.
- Within a single intent, keep the key stable **inside the test** and use a fresh nonce per attempt.
- For collision tests, keep the same key, alter exactly one fingerprint field, and re-sign.
- Inject `Clock.fixed` in unit tests; in integration tests, simulate freshness and test NTP/clock drift.
- Reset **only** test fixtures; never wipe production nonce/idempotency stores "to make tests rerun."
- Collect test evidence: request IDs, key fingerprints, principals, HTTP statuses/bodies, order IDs, DB transaction IDs, outbox IDs, claim/reserve outcomes, failure injection points.

**Never use `Thread.sleep(24h)` to test retention.** Use an injectable clock and expiry service in unit/component tests, test boundary conditions, and run one shortened-retention integration test in an isolated environment.

### Invariants Worth Putting into CI

```text
All attempts were authenticated independently.
Every new attempt has a fresh nonce and signature.
Same principal + same key + same fingerprint:
    committedBusinessEffects <= 1
Different fingerprint under same principal + key:
    no additional business commit; explicit conflict
Different authenticated principal:
    cannot read other principal's cached response
Crash after commit + lost response:
    retry cannot create duplicate business effect
Storage unknown:
    fail closed or recover safely; never run blind duplicate
```

Do not claim "exactly once delivery" solely from these invariants; network links and event buses may redeliver messages. The practical contract guarantees **at most one side effect per intent within consistency/retention bounds**, plus the ability to read back outcomes.

## 17. Practical Exercises

### Exercise 1 — Can a Nonce Replace Idempotency-Key?

A client sends a POST, the server commits, and the response drops. The client generates a fresh nonce and re-signs the same body. Is it guaranteed the server will not create a second order?

**Hint:** No. A fresh nonce merely makes a new request attempt that passes authentication. You must retain the same `Idempotency-Key` for the same intent along with backend deduplication/transactions.

### Exercise 2 — Keeping the Old Nonce to Return Cached Responses

Middleware sees a request carrying an old key, skips the nonce check, and returns the cached response directly. Why is this wrong?

**Hint:** Skipping HMAC, freshness, replay, or permissions leaks data and lets attackers replay old requests indefinitely. **Every attempt** must be authenticated/authorized before idempotency lookup.

### Exercise 3 — Same Key, Different Body

Client A sends `{"sku":"BK-42","quantity":2}` with key `K`. Next, A sends `quantity:3` while keeping `K` and signing a valid HMAC. What should the server do?

**Hint:** Compare stored fingerprint; return `409 Conflict` per illustrative contract, neither creating a second order nor silently reusing the key for the new intent.

### Exercise 4 — Race Between Two Instances

Gateways A and B receive two new requests with the same `Idempotency-Key`, distinct nonces, and valid HMACs. Both run `SELECT`, see no record, and run `INSERT order`. Where is the bug?

**Hint:** Check-then-act race in idempotency. Use atomic reserve / unique constraints, transactions, or scoped locks; same fingerprints must join/return stored results and commit only one side effect.

### Exercise 5 — Crash After Commit

Worker A creates the order successfully, then dies before saving `COMPLETED` to the idempotency table. Request B arrives and sees an expired-lease `IN_PROGRESS`. May you delete the entry and re-run?

**Hint:** Never re-run blindly. Reconcile against unique business intent / order transaction / outbox, or persist order + idem record in the same DB transaction to prevent orphaned state.

### Exercise 6 — Rotation and Scope

Client `partner-a` creates an order with credential A and retries with new credential B; same principal/tenant, same `Idempotency-Key` and body. What happens if the idempotency store scopes by key ID?

**Hint:** Two different key IDs will create two records/effects. If the contract requires idempotency across rotation, scope by **authenticated `clientId`/tenant/audience**, never by credential key ID.

### Exercise 7 — 403 Yet Order Exists in Cache

A valid credential lacks `orders:create` permission, yet guesses an `Idempotency-Key` already used by another client. Middleware returns cached `201` before authorization. What went wrong?

**Hint:** Trust boundary violation; idempotency lookup must be scoped by principal/tenant and placed after authentication/authorization. Never expose someone else's order.

### Exercise 8 — What Does TTL Mean?

`Idempotency-Key` is retained for 24 hours and then purged; a client retries 30 hours later and creates a new order. Is this definitely a bug?

**Hint:** Evaluate against the contract; if 24h retention was published, the server may treat the key as new. However, business rules requiring one order per merchant reference need uniqueness/ledgers outlasting TTL.

## 18. Implementation Checklist and Summary

Before marking **idempotency tested**:

- [ ] Explicit versioned contract: key format, principal/tenant/audience scope, fingerprint, conflicts, in-progress, result cache, and retention.
- [ ] `Idempotency-Key` is included in the **canonical HMAC request** with single-header cardinality; never use an older protocol version omitting the key from signatures.
- [ ] Every HTTP attempt authenticates independently with an `ACTIVE` credential, full HMAC tag, signed timestamp, and fresh nonce / atomic claim.
- [ ] Never look up or return cached results **before authentication and authorization**; principal comes from trusted registry, never self-declared headers.
- [ ] Same key/fingerprint returns the exact stored result with no extra side effects, even across lost responses or client retries.
- [ ] Same key with a different fingerprint conflicts, never processing the altered payload.
- [ ] Same key string across different principals/tenants never leaks cache and maintains proper scope; key ID rotation creates no duplicates for the same principal.
- [ ] Reservation and completion use atomic operations or transactional protocols; never check-then-insert.
- [ ] Recovery from crashes between reserve/effect/complete uses reconciliation, DB uniqueness, or outbox—never blind reruns.
- [ ] Outboxes, consumers, and external payments/emails are deduplicated when required; checking order rows alone is insufficient.
- [ ] Nonce TTL and idempotency retention are designed **separately**; clocks/failovers/evictions neither reopen replays nor cause duplicates.
- [ ] Concurrency tests run across at least two service instances and a real database; local synchronized tests cover only demo scope.
- [ ] Fault injection covers **commit then lost response**, crash after reserve, crash after commit, store timeouts, and failovers.
- [ ] HTTP gateway tests cover raw URI, JSON bytes, signed headers, duplicate `Idempotency-Key`, HTTP/1.1↔HTTP/2, and proxy retries.
- [ ] Credential rotation/revocation, audience, tenant, resource, and scopes remain enforced; authentication does not replace authorization.
- [ ] Suitable metrics and audits exist: reserve owner, conflicts, in-progress, cache hits, commit counts, duplicate intents, store errors.
- [ ] Never log secrets, full signatures, sensitive raw bodies, or unnecessary production `Idempotency-Key`s; follow fingerprint/audit policies.
- [ ] CI assertions include both HTTP response assertions and **DB/outbox/business effect assertions**.

**Conclusion:** **Testing idempotency is not testing replay protection.** HMAC protects method, URI, signed headers, and body; timestamp/nonce bounds re-acceptance of **the exact HTTP attempt**; and a signed, principal-scoped `Idempotency-Key` lets the backend recognize **the same business intent** across **fresh valid attempts**. Idempotency can only be trusted once you verify **same key/same fingerprint, conflicts, concurrent races, commit-then-timeout, crashes/failovers, retention, and authorization**, measured by **actual side-effect counts**, not status codes alone.
