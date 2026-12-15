# Re-signing on Retry in HMAC Request Authentication

## Learning objectives

In the **Signing Requests** chapter, the **Re-signing on Retry** lesson addresses a common failure mode: a client sends an HMAC-signed HTTP request, yet receives no response due to a dropped connection, timeout, transient gateway error, or server overload. The client may need to retry the request; however, **re-sending the exact signed request** will be rejected by anti-replay controls, while **creating a brand-new signed request** risks executing the business operation **twice**.

This material belongs to the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module: designing HTTP request authentication using a **shared secret** and a canonical request covering method, URI, headers, or body per signing contract; practicing signature verification, replay protection via timestamp/nonce, key rotation management, proxy/gateway testing, and distinguishing **authentication** from **authorization**.

After this lesson, learners can:

- Distinguish **network retry**, **replay attack**, **idempotent HTTP methods**, and **business idempotency**.
- Explain why retrying an HMAC request requires a **fresh timestamp, fresh nonce, and fresh signature**, while **keeping the same Idempotency-Key** for a single business operation.
- Lock down which fields stay **invariant** across attempts and which **change per attempt** in the canonical request.
- Design an HMAC-SHA256 contract incorporating a **signed Idempotency-Key**, body hash, method/URI, timestamp, nonce, and key ID.
- Write a Java 17 program simulating **the server processing the first request while the client loses the response**, then re-signing and receiving the stored outcome without creating a second transaction.
- Apply conditional retry policies, attempt caps, exponential backoff, jitter, `Retry-After`, timeout budgets, key rotation, proxy/gateway handling, and authorization.
- Test nonce replays, intentional operation retries, post-retry payload changes, and uncertain-outcome scenarios.

## 1. What is a retry, and why does HMAC make retries harder?

A signed request is sent as follows:

```http
POST /v1/payouts?tenant=merchant-42 HTTP/1.1
Host: payments.example.test
Content-Type: application/json
X-Client-Id: payout-worker-prod
X-Key-Id: key-2026-11
Idempotency-Key: <stable-operation-id>
X-Timestamp: <epoch-seconds>
X-Nonce: <random-nonce>
X-Content-SHA256: <body-hash>
X-Signature: <hmac-signature>

{"amount":120000,"currency":"VND"}
```

The client sends the request, and a timeout occurs. At least three possibilities exist:

1. **Request never reached the server:** the client can retry to complete the operation.
2. **Request reached the server but was not executed:** the client can retry once the service recovers.
3. **Server executed successfully, yet the response was lost:** the client **cannot be sure** of the outcome, and retrying could create a second transaction unless the backend has duplicate-execution protection.

Under HMAC authentication, clients must never treat a signed request as a "multi-use ticket." The server enforces **signed timestamps and nonces** to cap request age and reject requests already accepted. Thus, distinguish two actions:

- **Replay:** re-sending the **same attempt** with unchanged method/URI/body, timestamp, nonce, and signature. With an effective nonce store, subsequent attempts are blocked.
- **Legitimate retry:** building a **new attempt** for the same business operation using a fresh nonce and re-signing the entire canonical request. This clears replay checks, yet the backend must still prevent duplicate business execution.

**Key conclusion:** HMAC and nonces solve **message authentication/integrity and message replay**; Idempotency-Key plus result persistence solve **at-most-once execution of the defined business effect**. They complement rather than replace each other.

### 1.1. Why does reusing the old signature usually fail?

Suppose the first request passes authentication and its nonce is claimed:

```text
Attempt 1:
  timestamp = 1795800000
  nonce     = N1
  signature = HMAC(secret, canonical(..., N1, timestamp1))
  outcome   = server processes; client loses response

Wrong retry:
  timestamp = 1795800000
  nonce     = N1
  signature = signature1
  outcome   = server rejects because nonce N1 was already used
```

Even if the nonce was never claimed, the old signature may **expire** once the timestamp falls outside the allowed window. Therefore, never implement retries by caching and re-transmitting the exact old signature.

### 1.2. Is merely swapping the nonce enough?

A fresh random nonce changes the canonical bytes and the HMAC. Still, a safe contract specifies that **each new attempt captures the current timestamp and a fresh nonce**, then re-signs:

```text
Attempt 1: businessId = OP-1, timestamp = T1, nonce = N1, MAC = M1
Attempt 2: businessId = OP-1, timestamp = T2, nonce = N2, MAC = M2
                         ^ same operation          ^ fresh signature
```

`T1` and `T2` **may fall in the same second** if the retry occurs immediately; that is completely normal. **The nonce must differ** so the HMAC input differs. Never artificially increment timestamps per retry or tamper with system clocks to "avoid replays." Use a synchronized clock for real time and `SecureRandom` for strong nonces.

## 2. Distinguishing retry, replay, and idempotency

| Mechanism | Key / primary input | Problem it solves | Limitation |
| --- | --- | --- | --- |
| **HMAC authentication** | Shared secret + canonical request | Verifies signed data and credential | Proves no permissions; does not stop new requests for the same business action. |
| **Timestamp freshness** | Signed epoch seconds | Rejects requests outside time window | Cannot tell two requests inside the same window apart. |
| **Nonce replay store** | Signed nonce scoped to credential/audience | Blocks reuse of a claimed attempt | A retry carrying a **fresh** nonce passes this check. |
| **HTTP idempotency** | Method semantics like GET/PUT/DELETE | Multiple identical requests share the same **intended** standard effect | Does not guarantee identical side effects or status codes; does not replace nonces. |
| **Business idempotency** | Idempotency-Key + scope + operation fingerprint | Identifies the **same operation** across attempts | Requires result storage/sync, race handling, TTL policy, and payload conflict checks. |
| **Authorization** | Principal, tenant, resource, action | Decides whether the operation is allowed | Valid HMAC or valid Idempotency-Key grants no permissions. |

### 2.1. Why does HTTP POST require special care?

`POST` is not guaranteed to be idempotent by HTTP semantics. Two identical `POST /v1/payouts` requests can create **two separate payouts**, even when the server validates HMAC and nonces on both.

For transaction-creating APIs, a client-generated **Idempotency-Key** for a logical operation lets the server return the **exact same stored result** when receiving a retry with matching payload and scope instead of creating a second transaction. That key must be protected by HMAC (or an equivalent trusted binding).

For GET/HEAD, requests are defined as safe; for PUT/DELETE, the intended effect is idempotent. Even so, they may still need timestamps/nonces to protect the API, throttle traffic, prevent repeated audit/side effects, or keep policy uniform. Using Idempotency-Key on those methods depends on business requirements, **not an HTTP mandate**.

### 2.2. Do not confuse *at-most-once attempt* with *exactly-once business effect*

The nonce store does one job well: **claiming a nonce at most once**. Two attempts with different nonces are two separate messages.

To prevent duplicated business effects, the server typically must **bind the idempotency record to the database transaction**, unique constraint, atomic claim/commit, or transactional outbox depending on architecture. Never claim system-wide "exactly once" semantics merely because a `ConcurrentHashMap`, Redis cache, or Idempotency-Key header is present.

## 3. On retry: what stays the same, and what changes?

Separate the **logical operation** (*unit of work*) from a **signed attempt** (*one network transmission*).

| Component | Across retries of the **same operation** | Reason |
| --- | --- | --- |
| `Idempotency-Key` | **Unchanged** | Server identifies the same logical operation. |
| HTTP method | **Unchanged** | Changing POST to PUT/GET changes the operation. |
| Raw URI/path/query | **Unchanged** | Changing tenant, ID, query, or target changes the resource or effect. |
| Content-Type and semantic headers | **Unchanged** | Prevents interpreting the body differently under the same key. |
| Exact body bytes | **Unchanged** | Fingerprint and MAC must bind identical content. |
| Body hash | **Unchanged** | SHA-256 of identical bytes must match. |
| Target audience/API | **Unchanged** | Never carry an Idempotency-Key/credential to another service. |
| Client principal | **Unchanged** | Idempotency is scoped to a trusted client identity. |
| Timestamp | **Refreshed from clock for new attempt** | Prevents expired signatures; may share the same second if very fast. |
| Nonce | **Freshly generated via CSPRNG** | Prevents replay and distinguishes each attempt. |
| Signature | **Recomputed** | Canonical bytes change whenever nonce/timestamp change. |
| Key ID / shared secret | Usually kept; **may change** upon valid rotation | Retries use a currently valid credential; client identity/business scope stays unchanged. |
| Correlation/trace ID | Per tracing policy; **never substitute for Idempotency-Key** | Trace IDs can vary per attempt; business operation ID must stay stable. |

**Never alter the payload after a timeout and reuse the same Idempotency-Key.** If the content or intended effect truly changes, that is a **new operation** requiring a new key, or a dedicated update API. The server must reject **same key with a different fingerprint**.

### 3.1. When must policy avoid pinning key ID in idempotency scope?

If the idempotency store scopes keys by `(clientId, keyId, operationKey)`, key rotation can cause a retry to be treated as a brand-new operation. A better design usually scopes idempotency by **stable principal/client identity, audience, and operation key**, **not by key ID alone**; authenticating each attempt still uses the declared key ID and checks key status.

Even when storing outcomes by principal, the server must still enforce **authorization for the current request** before returning potentially sensitive stored results; an old key having permission does not entitle a newly scoped key to read those results if policy forbids it.

## 4. HMAC contract with a signed Idempotency-Key

There is no universal HMAC canonical request format across all services. The `retry-v1` example below intentionally has **12 fields** because it adds Idempotency-Key to the protected components.

Suppose the API receives:

```http
POST /v1/payouts?tenant=merchant-42 HTTP/1.1
Host: payments.example.test
Content-Type: application/json
X-Client-Id: payout-worker-prod
X-Key-Id: key-2026-11
Idempotency-Key: <stable-22-char-operation-id>
X-Timestamp: 1795800000
X-Nonce: <fresh-22-char-nonce>
X-Content-SHA256: <sha256-body-base64url>
X-Signature: <hmac-base64url>

{"amount":120000,"currency":"VND"}
```

All `<...>` values are placeholders only. The fixed timestamp is illustrative and must not be transmitted live once outside the acceptance window.

### 4.1. Canonical request `retry-v1` — 12 lines, UTF-8

```text
HMAC-SHA256
retry-v1
payments-api-prod
payout-worker-prod
key-2026-11
POST
/v1/payouts?tenant=merchant-42
application/json
<sha256-body-base64url>
<stable-22-char-operation-id>
1795800000
<fresh-22-char-nonce>
```

| Line | Component | Rule |
| --- | --- | --- |
| 1 | `HMAC-SHA256` | Contract's HMAC algorithm label; Java JCA uses `HmacSHA256`. |
| 2 | `retry-v1` | Fixed version of signing and retry rules. |
| 3 | `payments-api-prod` | Server-configured audience verified in registry. |
| 4 | Client ID | `X-Client-Id`; signed, trusted only after HMAC/credential pass. |
| 5 | Key ID | `X-Key-Id`; looks up credential for that client, signed. |
| 6 | `POST` | Actual received method; method override disallowed in sample API. |
| 7 | Raw request-target | Exact `/v1/payouts?tenant={id}` sent by client and received by verifier. |
| 8 | `application/json` | Exact Content-Type permitted by contract. |
| 9 | Body SHA-256 | Unpadded Base64URL of exact HTTP body bytes. |
| **10** | **Idempotency-Key** | 16 CSPRNG bytes, unpadded Base64URL to **22 chars**, **unchanged** across retries. |
| 11 | Timestamp | Unix epoch in seconds; refreshed per attempt. |
| 12 | Nonce | 16 random bytes, 22-char Base64URL; **fresh per attempt**. |

**Byte layout:** Each line is one text field; join lines with exact `LF (\n)` and **no trailing LF**. Client-controlled fields must match allowlists and contain no CR/LF; the MAC algorithm consumes **UTF-8** bytes of the 12-line string.

```text
bodyHashText = Base64URL_NoPadding(SHA256(exactBodyBytes))
canonical    = join(LF, 12 fields above)
macBytes     = HMAC_SHA256(sharedSecretBytes, UTF8(canonical))
signature    = Base64URL_NoPadding(macBytes)
```

HMAC-SHA256 produces a **32-byte MAC**, encoded into **43 characters** of unpadded Base64URL. Nonce and Idempotency-Key derive from 16 random bytes, so each is **22 characters**. They serve **different purposes** and must be generated independently.

### 4.2. Why sign Idempotency-Key?

Because the server uses this header to decide **whether the operation was already processed**, it directly alters business semantics. If left unsigned, an intermediary could change or strip Idempotency-Key while **HMAC over all other fields still passes**, causing the server to run a duplicate transaction or return the wrong operation's result.

HMAC only binds the Idempotency-Key value to the request; the server must still define **storage scope**, **lifetime**, **fingerprint**, and **return payload**. Never treat a client-declared key as proof of authorization.

### 4.3. Sample endpoint grammar

- Accept only exact `POST` method and raw target `/v1/payouts?tenant=[A-Za-z0-9_-]{1,64}`. Reject duplicate query keys, ambiguous percent-encoding, unknown params, or out-of-contract path rewrites.
- Exact Content-Type `application/json`, body as **actually received bytes**; Content-Encoding must be absent or `identity`. Enforce body size cap, e.g., 1 MiB.
- Client ID and key ID match `[A-Za-z0-9_-]{1,64}`.
- Idempotency-Key and nonce use **unpadded Base64URL** of 16 bytes: 22 chars in `[A-Za-z0-9_-]`, decoding to 16 bytes and re-encoding identically.
- Timestamp is decimal epoch seconds verified within a window such as `±300 seconds`; reject CR/LF or locale-formatted timestamps.
- Signed headers appear **once**, with no coalescing of duplicates or post-verification additions.
- Server verifies with the secret looked up by `(clientId, keyId)` and audience; never accept a secret from the request.

### 4.4. Business fingerprint must exclude per-attempt fields

The server must bind Idempotency-Key to the **operation's content**, not the attempt's HMAC. An illustrative fingerprint:

```text
operationFingerprint = SHA256(UTF8(join(LF, [
  "payout-operation-v1",
  "payments-api-prod",
  clientId,
  method,
  rawTarget,
  contentType,
  bodyHashText
])))
```

Intentionally **omit** timestamp, nonce, signature, and key ID from the fingerprint: they can change across retries of the same operation. The fingerprint must be versioned and cover **every input affecting the business outcome**; if signed currency headers, request options, or expected amounts exist, bind them per contract as well.

The server stores a record keyed like `(audience, authenticatedClientId, idempotencyKey)` holding the fingerprint, `IN_PROGRESS`/`COMPLETED` status, and returnable result. **Same key + different fingerprint → conflict**, never re-executing. Record lifetime must cover the **retry horizon and business obligations**, typically much longer than the nonce TTL per API specification; never default idempotency TTL to a ~610-second nonce TTL.

## 5. Practical flow: lost response after successful execution

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as API gateway
    participant A as HMAC verifier
    participant N as Shared nonce store
    participant I as Idempotency registry
    participant D as Business DB
    C->>G: POST attempt 1 (ID=K, TS=T1, nonce=N1, MAC=M1)
    G->>A: Forward request with exact signed bytes
    A->>A: Verify method/target/body + key + HMAC + timestamp
    A->>N: Atomic claim nonce N1
    N-->>A: Unseen
    A->>I: Atomic reserve key K + fingerprint F
    I-->>A: New operation
    A->>D: Commit payout + result in transaction
    D-->>I: COMPLETED, stored result
    A--x C: Response lost after commit
    Note over C: Unsure whether server committed
    C->>C: Backoff; keep K/F, fresh N2, capture T2, sign M2
    C->>G: POST attempt 2 (ID=K, TS=T2, nonce=N2, MAC=M2)
    G->>A: Re-verify new attempt
    A->>N: Atomic claim nonce N2
    N-->>A: Unseen
    A->>I: Lookup K + fingerprint F
    I-->>A: COMPLETED, stored outcome
    A-->>C: Return identical business result, no second payout
```

**Decision point:** The client **does not know** that a lost response means the server did not execute. Retries must be designed for the case where the server **already committed successfully**.

If the first request is still `IN_PROGRESS`, the server can report processing in progress, expose a pollable status, or guide controlled retries per API contract. **Never let two instances both "see no record" and both create payouts.** Real systems need atomic reservation, unique constraints, transactions, or outbox patterns to safeguard side effects.

### 5.1. Questions to answer before enabling automatic retries

1. Which **methods and operations** permit retries? POST is not automatically idempotent.
2. Which statuses, network errors, or timeouts count as **transient** per API contract?
3. How are uncertain outcomes (lost response after commit) resolved via Idempotency-Key or a status-lookup API?
4. Is the credential still valid and scoped to the right audience? If a key was revoked, retries must never silently downgrade.
5. Can the HTTP client preserve **exact body bytes** across multiple transmissions? One-shot streams need a snapshot/spool or safe re-open mechanism.
6. How are backoff, attempt caps, total deadline, and `Retry-After` enforced to avoid retry storms?
7. Does the gateway rewrite method/URI/body/headers between client and verifier?
8. Is reading a stored result from the idempotency store protected by **current principal and authorization**?

## 6. Java 17: simulating re-signing after a lost response

The **`RetrySigningDemo.java`** program below uses JDK 17+ only. It executes:

1. Client creates **an immutable Operation**: fixed method/URI/body, client/key ID, and one random Idempotency-Key kept across attempts.
2. Client builds **SignedAttempt 1** with its own timestamp and nonce, and sends it to `MockServer`.
3. Server verifies HMAC, timestamp, and nonce, checks tenant authorization, and stores a result record for the Idempotency-Key.
4. The program **intentionally discards attempt 1's response**, simulating a network drop after server execution.
5. Client re-signs the same Operation into **SignedAttempt 2** with a fresh nonce and fresh MAC.
6. Server accepts the new signature, recognizes the **old Idempotency-Key + fingerprint**, and returns the stored outcome **without creating a second transaction**.
7. The program tests **replaying attempt 1** and **reusing the same Idempotency-Key with a different body** to contrast the two failure modes.

`MockServer` uses an in-memory cache to demonstrate logic; it is **not a production implementation**. Production needs a nonce store with TTL, cross-node atomic claims, and an idempotency/result store tied to durable business transactions.

### 6.1. Complete program

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.util.Base64;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class RetrySigningDemo {
    private static final String AUDIENCE = "payments-api-prod";
    private static final String CLIENT_ID = "payout-worker-prod";
    private static final String KEY_ID = "key-2026-11";

    private static final Pattern RAW_TARGET = Pattern.compile(
            "/v1/payouts\\?tenant=[A-Za-z0-9_-]{1,64}");
    private static final Pattern IDENTIFIER = Pattern.compile(
            "[A-Za-z0-9_-]{1,64}");
    private static final Pattern TIMESTAMP = Pattern.compile(
            "[1-9][0-9]{0,18}");
    private static final Pattern SIGNATURE = Pattern.compile(
            "[A-Za-z0-9_-]{43}");
    private static final Pattern SHORT_TOKEN = Pattern.compile(
            "[A-Za-z0-9_-]{22}");

    private static final Base64.Encoder ENCODE =
            Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder DECODE =
            Base64.getUrlDecoder();

    private RetrySigningDemo() {}

    record Operation(
            String clientId, String keyId, String method,
            String rawTarget, String contentType,
            byte[] body, String idempotencyKey) {
        Operation {
            body = Objects.requireNonNull(body, "body").clone();
        }

        @Override public byte[] body() {
            return body.clone();
        }
    }

    record SignedAttempt(
            Operation operation, String timestamp, String nonce,
            String bodyHash, String signature) {}

    record Reply(int status, String businessResult, boolean fromCache) {}

    record StoredResult(String fingerprint, String result, int status) {}

    private static String randomToken(SecureRandom rng) {
        byte[] randomBytes = new byte[16];
        rng.nextBytes(randomBytes);
        return ENCODE.encodeToString(randomBytes);
    }

    private static byte[] strictDecode(
            String text, int expectedTextLength, int expectedByteLength) {
        if (text == null || text.length() != expectedTextLength
                || !text.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException("Invalid Base64URL syntax");
        }
        byte[] bytes = DECODE.decode(text);
        if (bytes.length != expectedByteLength
                || !ENCODE.encodeToString(bytes).equals(text)) {
            throw new IllegalArgumentException("Noncanonical Base64URL");
        }
        return bytes;
    }

    private static void validateOperation(Operation op) {
        if (!"POST".equals(op.method())
                || !"application/json".equals(op.contentType())) {
            throw new IllegalArgumentException("Unexpected method/type");
        }
        if (op.rawTarget() == null
                || !RAW_TARGET.matcher(op.rawTarget()).matches()) {
            throw new IllegalArgumentException("Invalid raw target");
        }
        if (op.clientId() == null
                || !IDENTIFIER.matcher(op.clientId()).matches()
                || op.keyId() == null
                || !IDENTIFIER.matcher(op.keyId()).matches()) {
            throw new IllegalArgumentException("Invalid client/key ID");
        }
        if (op.body().length == 0 || op.body().length > 1_048_576) {
            throw new IllegalArgumentException("Body size invalid");
        }
        if (op.idempotencyKey() == null
                || !SHORT_TOKEN.matcher(op.idempotencyKey()).matches()) {
            throw new IllegalArgumentException("Invalid operation token");
        }
        strictDecode(op.idempotencyKey(), 22, 16);
    }

    private static String sha256Base64Url(byte[] bytes)
            throws GeneralSecurityException {
        return ENCODE.encodeToString(
                MessageDigest.getInstance("SHA-256").digest(bytes));
    }

    private static String canonical(SignedAttempt attempt) {
        Operation op = attempt.operation();
        validateOperation(op);
        if (attempt.timestamp() == null
                || !TIMESTAMP.matcher(attempt.timestamp()).matches()) {
            throw new IllegalArgumentException("Invalid timestamp");
        }
        if (attempt.nonce() == null
                || !SHORT_TOKEN.matcher(attempt.nonce()).matches()) {
            throw new IllegalArgumentException("Invalid nonce");
        }
        strictDecode(attempt.nonce(), 22, 16);

        return String.join("\n",
                "HMAC-SHA256", "retry-v1", AUDIENCE,
                op.clientId(), op.keyId(), op.method(),
                op.rawTarget(), op.contentType(), attempt.bodyHash(),
                op.idempotencyKey(), attempt.timestamp(), attempt.nonce());
        // 12 UTF-8 lines, LF separated, no trailing LF.
    }

    private static byte[] hmac(byte[] secret, String canonical)
            throws GeneralSecurityException {
        Mac engine = Mac.getInstance("HmacSHA256");
        engine.init(new SecretKeySpec(secret, "HmacSHA256"));
        return engine.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
    }

    static SignedAttempt sign(
            Operation op, byte[] secret, Clock clock, SecureRandom rng)
            throws GeneralSecurityException {
        String timestamp =
                Long.toString(Instant.now(clock).getEpochSecond());
        String nonce = randomToken(rng); // DISTINCT from Idempotency-Key.
        String bodyHash = sha256Base64Url(op.body());
        SignedAttempt unsigned = new SignedAttempt(
                op, timestamp, nonce, bodyHash, "");
        String signature = ENCODE.encodeToString(
                hmac(secret, canonical(unsigned)));
        return new SignedAttempt(
                op, timestamp, nonce, bodyHash, signature);
    }

    static boolean verifySignature(
            SignedAttempt received, byte[] registeredSecret)
            throws GeneralSecurityException {
        if (received == null || received.operation() == null
                || received.bodyHash() == null
                || received.signature() == null) {
            return false;
        }
        try {
            String actualHash =
                    sha256Base64Url(received.operation().body());
            if (!actualHash.equals(received.bodyHash())) {
                return false;
            }
            if (!SIGNATURE.matcher(received.signature()).matches()) {
                return false;
            }
            byte[] supplied = strictDecode(received.signature(), 43, 32);
            byte[] expected = hmac(
                    registeredSecret, canonical(received));
            return MessageDigest.isEqual(expected, supplied);
        } catch (IllegalArgumentException ex) {
            return false;
        }
    }

    static String fingerprint(Operation op, String bodyHash)
            throws GeneralSecurityException {
        // Excludes timestamp, nonce, MAC, and keyId.
        String stable = String.join("\n",
                "payout-operation-v1", AUDIENCE, op.clientId(),
                op.method(), op.rawTarget(), op.contentType(), bodyHash);
        return sha256Base64Url(
                stable.getBytes(StandardCharsets.UTF_8));
    }

    static final class MockServer {
        private final byte[] registeredSecret;
        // Illustrative in-memory store, no TTL/persistence.
        private final Set<String> seenNonces =
                ConcurrentHashMap.newKeySet();
        private final ConcurrentMap<String, StoredResult> completed =
                new ConcurrentHashMap<>();
        private final AtomicInteger commits = new AtomicInteger();
        private final Clock clock;

        MockServer(byte[] secret, Clock clock) {
            this.registeredSecret = secret.clone();
            this.clock = clock;
        }

        Reply handle(SignedAttempt attempt)
                throws GeneralSecurityException {
            Operation op = attempt.operation();
            // Mock registry: single client and single ACTIVE key.
            if (!CLIENT_ID.equals(op.clientId())
                    || !KEY_ID.equals(op.keyId())
                    || !verifySignature(attempt, registeredSecret)) {
                return new Reply(401, "invalid-auth", false);
            }

            long timestamp;
            try {
                timestamp = Long.parseLong(attempt.timestamp());
            } catch (NumberFormatException ex) {
                return new Reply(401, "invalid-time", false);
            }
            long now = Instant.now(clock).getEpochSecond();
            if (Math.abs(now - timestamp) > 300) {
                return new Reply(401, "expired-request", false);
            }

            String nonceKey = AUDIENCE + "|" + op.clientId()
                    + "|" + op.keyId() + "|" + attempt.nonce();
            if (!seenNonces.add(nonceKey)) {
                return new Reply(401, "replayed-nonce", false);
            }

            // Mock policy: client may only pay out for merchant-42.
            if (!op.rawTarget().equals(
                    "/v1/payouts?tenant=merchant-42")) {
                return new Reply(403, "forbidden-tenant", false);
            }

            String fp = fingerprint(op, attempt.bodyHash());
            // Scoped by principal+audience; excludes keyId.
            String opKey = AUDIENCE + "|" + op.clientId()
                    + "|" + op.idempotencyKey();

            AtomicBoolean firstExecution = new AtomicBoolean(false);
            StoredResult stored = completed.computeIfAbsent(opKey, ignored -> {
                firstExecution.set(true);
                // Simulated in-memory side effect only.
                int sequence = commits.incrementAndGet();
                return new StoredResult(fp, "payout-" + sequence, 201);
            });
            if (!stored.fingerprint().equals(fp)) {
                return new Reply(409, "idempotency-conflict", false);
            }

            return new Reply(stored.status(), stored.result(),
                    !firstExecution.get());
        }

        int createdPayoutCount() {
            return commits.get();
        }
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        SecureRandom random = new SecureRandom();
        Clock clock = Clock.systemUTC();
        byte[] secret = new byte[32];
        random.nextBytes(secret);

        // GENERATED ONCE per logical operation; never regenerated on retry.
        String operationId = randomToken(random);
        Operation operation = new Operation(
                CLIENT_ID, KEY_ID, "POST",
                "/v1/payouts?tenant=merchant-42",
                "application/json",
                "{\"amount\":120000,\"currency\":\"VND\"}"
                        .getBytes(StandardCharsets.UTF_8),
                operationId);

        MockServer server = new MockServer(secret, clock);

        SignedAttempt first = sign(operation, secret, clock, random);
        Reply lostResponse = server.handle(first);
        // Simulate lost response: client DOES NOT consume lostResponse.
        System.out.println("Server processed first attempt: "
                + (lostResponse.status() == 201));

        // After backoff, client keeps Operation and signs a NEW attempt.
        SignedAttempt second = sign(operation, secret, clock, random);
        Reply received = server.handle(second);
        System.out.println("New nonce on retry: "
                + !first.nonce().equals(second.nonce()));
        System.out.println("New MAC on retry: "
                + !first.signature().equals(second.signature()));
        System.out.println("Same logical operation: "
                + first.operation().idempotencyKey()
                    .equals(second.operation().idempotencyKey()));
        System.out.println("Retry reused stored outcome: "
                + received.fromCache());
        System.out.println("Payout commits: "
                + server.createdPayoutCount());

        // Replay exact first attempt -> nonce already used.
        System.out.println("Old attempt replay rejected: "
                + (server.handle(first).status() == 401));

        // Same Idempotency-Key with altered body -> 409.
        Operation changed = new Operation(
                CLIENT_ID, KEY_ID, operation.method(),
                operation.rawTarget(), operation.contentType(),
                "{\"amount\":240000,\"currency\":\"VND\"}"
                        .getBytes(StandardCharsets.UTF_8),
                operation.idempotencyKey());
        SignedAttempt changedSigned =
                sign(changed, secret, clock, random);
        System.out.println("Different payload with same key rejected: "
                + (server.handle(changedSigned).status() == 409));

        java.util.Arrays.fill(secret, (byte) 0);
    }
}
```

Typical output:

```text
Server processed first attempt: true
New nonce on retry: true
New MAC on retry: true
Same logical operation: true
Retry reused stored outcome: true
Payout commits: 1
Old attempt replay rejected: true
Different payload with same key rejected: true
```

Specific ID and MAC strings are randomly generated and vary per run. Probabilistically, two independent 128-bit nonces colliding is **vanishingly unlikely**, yet never strictly impossible; production must still rely on the nonce store to detect duplicates.

### 6.2. Analyzing key parts of the code

**`Operation` holds immutable business data:** the constructor clones `body[]` and the getter returns a copy so the payload cannot be accidentally mutated after creating the first attempt. For very large bodies or file streams, use a controlled snapshot/spool to avoid `hashing bytes A while sending bytes B`.

**`sign(...)` is called anew for each attempt:** it captures the timestamp right before sending, generates a fresh nonce, hashes body bytes, assembles the 12-line canonical string, and computes a fresh HMAC. Never cache and reuse the previous `X-Signature` header.

**`verifySignature(...)` never trusts a client-sent canonical string:** it independently builds the canonical string from `SignedAttempt` representing the received request, hashes the body itself, strictly decodes the Base64URL MAC, and compares using `MessageDigest.isEqual`.

**`seenNonces` is a simulation only:** `ConcurrentHashMap.newKeySet()` lacks TTL, durability, and cross-node sharing. Production needs a shared store with atomic claims, a TTL matching the replay window, and fail-closed behavior. Never use an in-JVM set as a distributed anti-replay solution.

**`completed.computeIfAbsent(...)` simulates result persistence only:** inside the program, the side effect merely increments an in-memory counter and stores the result. Never assume wrapping DB or network calls inside `computeIfAbsent` forms an atomic transaction; real applications need unique constraints, transactions, `IN_PROGRESS` handling, and consistency between payout commits and idempotency records.

**`403` and `409` are two distinct decisions:** reusing the same Idempotency-Key for a different body is caught by the fingerprint; client authorization on the tenant must still be checked **independently**. Serving cached results from the idempotency store must also obey current authz, never returning potentially sensitive outcomes to a caller whose permissions were revoked.

### 6.3. Connecting to a real HTTP client

`MockServer` is a simulation to observe behavior and performs no HTTP I/O. In applications using Java `HttpClient`, the crucial rule governs **when the request is constructed for each attempt**:

```java
// Structural retry pseudocode; sender/policy methods are application-defined.
Operation stableOperation = /* single body snapshot + idempotency key */;
for (int attemptNumber = 1; attemptNumber <= maxAttempts; attemptNumber++) {
    if (attemptNumber > 1) {
        waitWithBoundedBackoffAndJitter(attemptNumber); // Wait BEFORE signing.
    }

    SignedAttempt signed = sign(
            stableOperation, secretForCurrentActiveKey(), clock, secureRandom);
    // Create a NEW HttpRequest: stable method/URI/body/Idempotency-Key,
    // fresh X-Timestamp/X-Nonce/X-Signature from the current signed attempt.
    HttpResponse<byte[]> response = sendFreshHttpRequest(signed);

    if (isTerminalOrSuccess(response)) return response;
    if (!retryPolicyAllows(response, attemptNumber)) return response;
}
```

This is **pseudocode**, not a claim that `RetrySigningDemo` provides `waitWithBoundedBackoffAndJitter` or `sendFreshHttpRequest`. Real deployments must implement retry policies, HTTP client setup, redirect handling, timeouts, network error handling, body publishers, credential management, and logging.

**Sign after waiting:** If a client signs before backoff or before waiting out a long `Retry-After`, the timestamp and nonce may already be stale by the time the request goes out. Build the **signed attempt immediately before sending** and ensure the HTTP client does not silently retry the exact old signed HTTP message at a lower layer without application awareness.

### 6.4. Normalizing signature and key material

The contract specifies:

```java
byte[] rawSecret = /* secret bytes provisioned from registry/config */;
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(rawSecret, "HmacSHA256"));

byte[] rawMac = mac.doFinal(
        canonical.getBytes(StandardCharsets.UTF_8));
String text = Base64.getUrlEncoder()
        .withoutPadding().encodeToString(rawMac);
```

Never use `new String(rawMac, UTF_8)` to transmit signatures; never feed UTF-8 bytes of a **Base64 secret string** as the HMAC key when the secret was provisioned as Base64URL. Before initializing `SecretKeySpec`, the secret must be the **exact raw bytes**. Signature formatting must match the verifier and golden test vectors.

## 7. When to retry, and when to stop

**Never blindly auto-retry every request or every error.** Policies must reflect whether the operation has side effects, the API contract, whether Idempotency-Key is genuinely supported by the server, and the caller's time budget.

| Situation after attempt | Auto-retry? | Appropriate action |
| --- | --- | --- |
| Connect timeout **before sending request bytes** | Usually yes, within policy caps | Create a fresh signed attempt; even though unsent, re-sign cleanly. |
| Timeout/disconnect **after sending part or all of request** | **Only with uncertain-outcome handling** | Same Idempotency-Key, old body snapshot, fresh nonce/timestamp/MAC; or poll status. |
| Lost response after server commit | Needs idempotency or reconciliation | Never assume failure; controlled retry to retrieve stored result. |
| `408 Request Timeout` | Possible per contract | Create fresh attempt; side-effecting POSTs need idempotency. |
| `429 Too Many Requests` | Usually yes after waiting | Honor `Retry-After` and rate limits; avoid retry storms. |
| `502 Bad Gateway`, `503 Service Unavailable`, `504 Gateway Timeout` | Possible per policy | Back off and re-sign; do not assume the first attempt went unprocessed. |
| `500 Internal Server Error` | Only if API documents retry safety | `500` can happen **after** side effects; needs Idempotency-Key/reconciliation. |
| `401 Unauthorized` | Normally **do not** auto-retry as transient | Inspect credentials, clock skew, key status, and MAC safely; never try random keys/algorithms. |
| `403 Forbidden` | No | Client lacks permissions; re-signing does not grant access. |
| `400 Bad Request` or malformed body/schema | No | Fix request; changing semantics requires a new operation and new key. |
| `404 Not Found`, `412 Precondition Failed` | Normally no | Check resource/preconditions; not a transient network glitch. |
| `409 Conflict` from **same Idempotency-Key, different fingerprint** | **No** | Key misuse bug; never retry endlessly. |
| `409` or `202` for **operation still in progress** | Depends on contract | Wait `Retry-After` or poll status via an authorized endpoint; do not spawn a new operation. |
| Redirect `307` or `308` | **Do not treat as a normal retry** | If destination is allowed, build a new request with right URI/audience and re-sign; preserve method/body per redirect semantics. |
| Redirect `303` | Distinct follow-up operation | Switches to GET; **never reuse POST signature** or leak secret to foreign host. |

In standard HTTP, `401` carries authentication scheme challenge semantics; custom HMAC systems should publish clear error schemas rather than assuming every HTTP client knows how to recover. Even when the transport reports a closed connection, the client **cannot know for sure** how far the server got once bytes may have left the machine.

### 7.1. Exponential backoff and jitter

An example retry policy might allow **up to 3 attempts** total (1 initial + 2 retries), starting with a 200 ms base backoff capped at 2 s using **full jitter**:

```text
base = 200 milliseconds
cap = 2000 milliseconds

for retryNumber = 1, 2:
    backoffCap = min(cap, base * 2^(retryNumber-1))
    delay = random duration within [0, backoffCap]

    wait(delay)
    newTimestamp = clock.nowSeconds()
    newNonce = secureRandom(16 bytes)
    newSignature = HMAC(secret, canonical(... newTimestamp, newNonce))
    sendFreshAttempt()
```

This is a **policy illustration**, not a mandatory HTTP formula. Every operation must also respect the caller's **overall deadline** (e.g., 10 s), request timeouts, connect timeouts, global retry budgets, and cancellation signals.

When a server sends `Retry-After` (either **delta-seconds** or an **HTTP-date**), parse it per HTTP semantics and **respect the minimum wait** up to the caller's deadline. If waiting would exceed the deadline, **stop or report an uncertain outcome**, never issuing extra attempts past the deadline.

### 7.2. Place signing after the backoff wait

Wrong:

```text
build and sign retry attempt -> sleep 5 minutes -> send old signed attempt
```

Right:

```text
detect retryable condition -> choose delay -> wait -> obtain active key
    -> capture current timestamp -> generate fresh nonce
    -> rebuild canonical + HMAC -> send immediately
```

Clients must also check whether the HTTP library or proxy performs **silent retries** by resending the old raw request, especially on broken sockets. If transport retries invisibly behind the app's back, it can resend the **exact same nonce** and get rejected. For endpoints requiring fresh attempts, keep retry control near the signer or use a re-signing hook invoked on every transmission.

### 7.3. When the server does not support Idempotency-Key

Merely attaching an `Idempotency-Key` header to an arbitrary API **does not make that API idempotent**. The server must implement deduplication and document its semantics. If a transaction-creating API **supports neither idempotency nor status lookup**, the client cannot make post-timeout POST retries safe on its own.

Mitigations include **looking up by business reference**, reconciling against the source of truth, or requiring operator confirmation before issuing a new command. Never mint a fresh key and keep retrying a payment "until 2xx."

## 8. Designing an idempotency store for signed retries

Production implementations typically persist a **state machine** for each logical operation:

```mermaid
stateDiagram-v2
    [*] --> NEW: Receive new Idempotency-Key
    NEW --> IN_PROGRESS: Atomic reserve key + fingerprint
    IN_PROGRESS --> COMPLETED: Business commit and save result
    IN_PROGRESS --> FAILED_FINAL: Terminal error per API policy
    IN_PROGRESS --> RECOVERY: Timeout/crash, reconcile needed
    RECOVERY --> IN_PROGRESS: Safe transaction-backed resume
    RECOVERY --> COMPLETED: Found already-succeeded commit
    COMPLETED --> COMPLETED: Retry with same fingerprint -> return stored result
    FAILED_FINAL --> FAILED_FINAL: Return finalized error per policy
```

The `NEW` → `IN_PROGRESS` transition must prevent two workers from executing concurrently. `IN_PROGRESS` needs lease expirations, recovery jobs, or crash-recovery hooks—**never leave a key stuck returning "in progress" forever**.

### 8.1. Storage key and fingerprint

Suggested idempotency key:

```text
storeKey = (audience, authenticatedClientId, idempotencyKey)
```

Suggested record fields:

```text
fingerprint = SHA256(versioned stable operation fields)
status = NEW | IN_PROGRESS | COMPLETED | FAILED_FINAL
resultStatus = HTTP status per contract
resultBody = allowed stored/returnable outcome
createdAt, expiresAt, operationReference, transactionReference
```

On matching key with a different fingerprint, return a contract-defined conflict error (typically `409 Conflict`). On matching key and fingerprint:

- `COMPLETED`: return the stored outcome after **current authentication and authorization**.
- `IN_PROGRESS`: do not execute again; report in-progress or direct to authorized polling.
- `FAILED_FINAL`: depending on contract, return the finalized error to preserve semantics; never blindly cache transient 5xx failures.
- `RECOVERY`: reconcile against business state before ever re-creating a payout.

Keys should have high entropy and be unguessable, yet **never treat Idempotency-Key as a secret or credential**. Scoping by principal prevents another client from reading results even if it happens to guess or observe a key.

### 8.2. Transactions and side effects must be bound together

Anti-pattern:

```text
if (!cache.contains(key)) {
    insertPayout();     // Transaction may commit here.
    cache.put(key);     // Server may crash before this line.
}
```

Two concurrent requests can both miss the cache, and crashing between `insertPayout` and `cache.put` causes a duplicate payout on retry.

Designs need **unique constraints / atomic reservation and transactions** (or carefully modeled outbox/worker/reconciliation pipelines). For instance, persist a record keyed uniquely on `(clientId, audience, idempotencyKey)` inside the same transaction as the payout or under a single business operation ID. Across multiple distributed services, **no local transaction spans everything atomically**; design explicit recovery states and make each downstream effect idempotent.

**Never conflate nonce TTL with idempotency TTL.** Nonces cover a short authentication window, typically minutes. Idempotency records may need to live for hours, days, or longer depending on business policy, retry/reconciliation horizons, retention, and regulatory rules.

### 8.3. Authorize before returning stored results

Even when the server finds that key `K` previously completed a payout, the incoming request must still:

1. Carry a valid, non-revoked HMAC credential with a fresh timestamp/nonce.
2. Belong to the **exact same authenticated principal** and permitted audience.
3. Be **authorized** to read that status/outcome under current policy.

Never treat possessing an Idempotency-Key as authorization to view another tenant's payout. If a client's permissions were revoked between attempts, the server must not skip authorization just because a `COMPLETED` record exists.

## 9. Key rotation and re-signing on retry

A retry may happen right while a secret/key ID is rotating.

Example:

```text
Attempt 1:
  clientId = payout-worker-prod
  keyId = key-A  (ACTIVE at signing)
  nonce = N1
  signature = HMAC(secret-A, canonical with key-A)
  Idempotency-Key = K

Attempt 2 after rotation:
  clientId = payout-worker-prod
  keyId = key-B  (ACTIVE)
  nonce = N2
  signature = HMAC(secret-B, canonical with key-B)
  Idempotency-Key = K   # Business operation stays identical.
```

If the client receives a new key through trusted key management, retries may sign with the new key ID and secret **when allowed by the server**, provided principal, audience, and operation stay identical. The server validates the key ID against the registry, `ACTIVE`/`RETIRING`/`REVOKED` state, and client scope.

**Never iterate through a list of secrets/algorithms on MAC failure.** Never reuse a `REVOKED` key just because an earlier attempt succeeded with it. If credentials become invalid, fail cleanly or wait for trusted re-provisioning instead of retrying endlessly.

### 9.1. Idempotency scope across rotation

If the server scopes idempotency by `(clientId, keyId, idempotencyKey)`, an attempt signed with key-B would create a **new record** and duplicate side effects performed under key-A. Avoid that by scoping on **stable client principal** (plus audience and operation), recording key ID for audit logs while **not using key ID alone to separate logical operations**.

Naturally, when switching to a genuinely different principal or tenant, an Idempotency-Key must never be reused to read the previous identity's results.

## 10. Proxies, gateways, redirects, and body streams

### 10.1. Does the gateway verify before or after rewrites?

```text
Client signs:
POST /public/v1/payouts?tenant=merchant-42

Gateway rewrites:
POST /internal/v1/payouts?tenant=merchant-42
```

If the verifier computes HMAC over the **post-rewrite** URI while the client signed the **pre-rewrite** URI, signatures fail regardless of fresh nonces and valid keys. Every retry will keep failing with every new signature.

Two common patterns:

- **Verify at the gateway before rewrites**, passing authenticated principal/operation to the backend over a protected internal link while stripping spoofed Internet principal headers.
- **Verify at the backend using the trusted original raw target**, preserved by the gateway or sent via tamper-protected internal metadata tied to the request. Never trust Internet-supplied `X-Original-URI` unless the edge strips and sets it.

When the backend runs, the executed operation must match the signed method, target, tenant, and body. Valid HMAC at the gateway never authorizes the backend to execute a different operation.

### 10.2. Redirects are not "identical resends"

- `307` and `308` preserve method per redirect semantics, yet the target URI changes; the client must **validate the allowed destination**, verify audience/credentials apply, and **re-sign the new raw target** if following is permitted.
- `303` normally switches to `GET` to fetch a result; that is no longer the transaction-creating POST. Never reuse the POST signature or Idempotency-Key as if retrying the POST.
- For `301`/`302`, historical clients vary on rewriting `POST` to `GET`. With HMAC, **disable automatic redirects** or handle them explicitly under tested policy.

Never forward shared secrets, internal headers, or signatures to a host outside the audience. Changing destinations can alter the **logical operation**, requiring reconsideration of Idempotency-Key rather than treating every redirect as a retry of the original target.

### 10.3. Retrying streamed request bodies

An HTTP client cannot replay an exhausted `InputStream`. If the client reads a file or stream once to hash and again to send and the file changed in between, **the body hash/ID fingerprint and actual bytes diverge**.

Options:

- For small bodies: keep an **immutable `byte[]` snapshot** across attempts, creating a fresh body publisher from those exact bytes each time.
- For large files: use a bounded snapshot/spool file, verify size/digest, and reopen the exact content version.
- For unrepeatable one-shot streams: **do not auto-retry** after timeouts; use a chunked/session upload API or an explicitly designed replayable body mechanism.

Never persist permanent files, emit events, or trigger business side effects **before** HMAC/nonce authentication and authorization complete. If a server must stream a large body before seeing the full MAC, spool temporarily under strict quotas and commit only the verified snapshot.

## 11. Test matrix for re-signing on retry

| Test case | Condition | Expected outcome |
| --- | --- | --- |
| First attempt succeeds, response received | Terminal success status | Client **does not** retry. |
| Timeout before sending | No request reached server | May sign fresh attempt per policy and send once. |
| Timeout after send, server committed | Response lost | Retry with fresh nonce/MAC, **same Idempotency-Key**, receive stored result; single commit. |
| Retry copying old request verbatim | Same timestamp, nonce, MAC | Nonce store rejects replay; no re-execution. |
| Re-signed retry within the same second | Identical timestamp, fresh nonce | Different MAC; fresh request may succeed. |
| Retry after signature expiration | Wait past time window | Capture current time and fresh nonce, sign if within retry budget. |
| Retry with same key and different body | Alter amount from 120000 → 240000 | New HMAC may pass, yet **idempotency fingerprint mismatch → conflict**. |
| Retry with a brand-new Idempotency-Key | Same POST/body | Server treats as new logical operation and may create a second payout; client must prevent this. |
| Two concurrent retries, same logical key | Distinct nonces on two nodes | Both may authenticate, yet **only one business operation** commits. |
| Two concurrent requests, same nonce | Signature from same attempt | Atomic nonce store allows at most one claim. |
| Operation still `IN_PROGRESS` | Result not yet finalized | Per API contract: 202/poll/retry-after; never create a second payout. |
| Crash between business commit and idempotency result | Uncertain state | Needs transaction/recovery/reconciliation; never blindly re-create transaction. |
| `429` with `Retry-After` | Rate limited | Wait per cap/delay, then sign fresh attempt; avoid retry storms. |
| Transient `503` | Service unavailable | Backoff+jitter, deadline, policy; do not assume first attempt went unprocessed. |
| `401` from revoked key | Credential revoked | Stop retrying with old key; never downgrade algorithms. |
| Rotation between attempts | Key A → key B, same principal | Authenticates under active key; idempotency scope still links same operation. |
| Client loses permissions after first attempt | Principal loses scope | Never return sensitive stored result merely because a record exists. |
| Gateway rewrites URI | Signer raw URI differs from verifier | Verify at right boundary; re-signing retries cannot cure URI mismatches. |
| Body stream mutated | Transmitted bytes differ from hashed bytes | MAC/body hash fails or server catches fingerprint conflict. |
| Redirect to foreign host | Different audience | Never forward secret/signature; reject per policy. |
| Retry POST when server lacks idempotency | Uncertain outcome | Cannot guarantee safety; query/reconcile before retrying. |

### 11.1. Cross-SDK test vectors

Publish a test vector bundle containing a **test-only** secret, client ID/key ID, audience, method, raw target, Content-Type, exact body bytes, body SHA-256, **Idempotency-Key K**, two distinct timestamps/nonces, canonical bytes for **each attempt**, and two expected Base64URL MACs.

Verification assertions:

- **Same logical operation K** produces two distinct signatures when nonces differ.
- Both attempts yield the identical business fingerprint because method/URI/body/headers remain stable.
- Replaying the **same nonce** is blocked, while retrying with a fresh nonce passes anti-replay and hits the same idempotency record.
- Mutating body/URI while keeping K produces a **potentially valid fresh signature**, yet the idempotency store must report a conflict without starting a new operation.
- Key rotation updates the HMAC key ID without altering the business operation ID or authenticated principal.

## 12. Practice lab

Design a mock client and server for `POST /v1/payouts?tenant=merchant-42`:

1. **Provision credentials:** generate a 32-byte secret with `SecureRandom`; store in registry by `(clientId, keyId)` with audience, scopes/tenant, and key status. Keep secrets out of logs and headers.
2. **Create logical operation:** preserve exact JSON body bytes, fixed method/URI/Content-Type; generate **one Idempotency-Key** from 16 CSPRNG bytes as unpadded Base64URL.
3. **Write canonical builder:** 12-line `retry-v1` including algorithm/version/audience/client/key/method/target/type/body hash/Idempotency-Key/timestamp/nonce; UTF-8, LF, no trailing LF.
4. **Write per-attempt signer:** each call captures current timestamp, fresh 128-bit nonce, body hash, and HMAC-SHA256; never reuse old signatures.
5. **Write server verifier:** inspect actually received request, check duplicate headers/framing/body, look up key, strictly decode signature, compare MAC bytes; ±300s timestamp and atomic nonce store with TTL covering the window.
6. **Write idempotency registry:** unique key on authenticated client/audience/operation key with stable fingerprint; matching key+fingerprint returns stored outcome, mismatched fingerprint returns conflict. Support `IN_PROGRESS` and recovery.
7. **Simulate lost response:** server commits yet client receives no response. Client waits backoff, re-signs with fresh nonce keeping K; confirm only one business commit occurs.
8. **Test duplicate delivery:** two instances receive two distinct nonces for the same K nearly simultaneously; transaction/unique constraint prevents double payout.
9. **Test 429/503 and timeout budget:** apply exponential backoff, jitter, `Retry-After`, max attempts, and deadline. Sign **after waiting**.
10. **Test rotation:** old and new keys valid for the same principal during overlap; after revocation, re-sign with the new trusted credential while keeping K for the same logical operation.
11. **Test proxy/gateway:** URI rewrites, query reordering, Content-Type mutations, HTTP client auto-retries; verify signer and verifier see identical canonical fields.
12. **Test authorization:** client holds valid HMAC yet lacks `payouts:create` or targets another tenant; request is denied, never leaking sensitive results merely because Idempotency-Key exists.

**Self-assessment questions:**

- Why does keeping the old `X-Signature`/nonce on retry not count as a "valid retry"?
- Why can a retry with a fresh nonce and fresh HMAC still create two payouts without business idempotency?
- When retrying within the same second, must the timestamp differ from the first attempt?
- Why must Idempotency-Key be among the HMAC-protected fields?
- Why should the **business fingerprint** exclude timestamp, nonce, and key ID?
- If a response drops after commit, can the client prove from the network error alone that the server never executed?
- Why must altering the body while keeping the same Idempotency-Key be rejected rather than treated as a retry?
- When key rotation happens between attempts, what bug occurs if the server scopes idempotency by key ID?
- Why should 401/403 and redirects not be treated like transient 503 errors?
- If the request body is an un-reopenable `InputStream`, what must the client do before allowing retries?

## 13. References

- **RFC 9110 — HTTP Semantics:** safe/idempotent methods, retries, HTTP status codes, `Retry-After`, and redirect semantics.
- **RFC 6585 — Additional HTTP Status Codes:** `429 Too Many Requests`.
- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication:** shared-secret MAC construction.
- **RFC 4648 — Base Encodings:** Base64URL used for nonces, operation keys, body hashes, and signatures.
- **Java SE API — `javax.crypto.Mac`, `javax.crypto.spec.SecretKeySpec`, `java.security.MessageDigest`, `java.security.SecureRandom`, `java.net.http.HttpClient`:** signing, MAC comparison, and sending HTTP requests.
- **Documentation for your integrated API/SDK:** actual Idempotency-Key policies, retention, in-progress behavior, retryable errors, and timeout budgets can **differ across providers**; verify against the real API contract rather than treating `retry-v1` as universal.

**Conclusion:** Re-signing on retry is never "re-sending the old signature." Every attempt requires a **valid timestamp/nonce and a fresh MAC** over the request actually transmitted; meanwhile, the fields identifying the **same logical operation**—especially a **signed Idempotency-Key**, method, URI, body bytes, and semantic headers—must remain immutable. The server must block nonce replays, manage credential/key rotation, deduplicate via atomic business state, and enforce independent authorization. Only when all of those layers work together can an HMAC request be retried safely when the previous attempt's outcome is unknown.
