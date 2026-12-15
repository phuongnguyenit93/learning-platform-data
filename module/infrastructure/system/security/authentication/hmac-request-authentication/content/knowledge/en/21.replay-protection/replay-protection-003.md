# Timestamp-based replay protection

## 1. What is timestamp-based replay protection?

In **HMAC request authentication**, the client and server use a **shared secret** to sign and verify a **canonical HTTP request**. Signed components typically include the HTTP method, public URI, selected important headers, and a hash of the request body. When the server's recomputed HMAC matches the client's signature, the server knows the signer possesses the corresponding key and the **signed** data has not been tampered with.

However, **HMAC does not automatically remember which requests have been processed**. If an attacker obtains a verbatim signed request and re-sends it, the signature can still be valid. This is a **replay attack** — replaying a previously authenticated message.

**Timestamp-based replay protection** means the client attaches a timestamp to the request, **includes that timestamp inside the HMAC-signed canonical request**, and the server accepts requests only within an **allowed time window**. Timestamps give a signature a **bounded lifetime**, yet **do not by themselves prevent replays within that lifetime**.

This lesson is titled **"Timestamp-based replay protection"** in the **Replay protection** chapter of module **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`**. The module covers designing HTTP request authentication with HMAC and shared secrets over canonical requests containing method, URI, headers, or body; verifying signatures, preventing replay using timestamps/nonces, managing key rotation, testing proxies/gateways, and separating authentication from authorization.

After studying this lesson, learners should be able to:

- Distinguish **request authentication**, **freshness**, and **single-use replay protection**.
- Define a timestamp with **explicit units, syntax, and validity lifetime**.
- Demonstrate why the timestamp must **reside within the HMAC-signed bytes**.
- Configure **past-age window**, **future skew**, server clock checks, and retry bounds.
- Combine timestamps with **nonces** and an **atomic replay store** to block duplicates within the valid window.
- Compute **nonce TTL** so records are not lost while old requests remain eligible for verification.
- Build a Java 17 example, golden HMAC vectors, JUnit tests, and multi-node/gateway tests.
- Distinguish replay protection from **idempotency**, **key rotation**, and **authorization**.

## 2. Replay attack: a valid signature can appear multiple times

Suppose a legitimate client sends a payment request:

```http
POST /v1/payments?merchantId=m-42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: client-42
X-Key-Id: key-demo-01
X-Timestamp: 1795856400
X-Nonce: AAAAAAAAAAAAAAAAAAAAAA
X-Signature: <base64-hmac-sha256>

{"orderId":"O-42","amount":250000,"currency":"VND"}
```

The request above is a **learning fixture**: static timestamp, non-random nonce, and placeholder signature. Do not use these values as real credentials.

When HMAC is present **without a freshness or replay-detection policy**, the scenario can unfold as:

```mermaid
sequenceDiagram
    autonumber
    participant C as Legitimate client
    participant A as Attacker with request copy
    participant S as Server checking HMAC only
    C->>S: POST payment R + signature S1
    S->>S: HMAC matches
    S-->>C: Payment processed
    A->>S: Replays verbatim R + S1
    S->>S: HMAC still matches
    S-->>A: Risks processing payment again
```

The attacker does not need to crack HMAC or guess the secret; they only need **a valid, still-reusable request copy**. The copy may come from logs accidentally capturing signature headers, a compromised device, or an inadequately protected channel.

### 2.1. How does a timestamp change the outcome?

When the server requires a signed timestamp within a window, requests that are **too old** are rejected:

```text
T = time the request was signed

T + 1 second    -> Timestamp may still be valid
T + 30 seconds  -> Timestamp may still be valid
T + 300 seconds -> May be right at the acceptance limit
T + 301 seconds -> Expired under a 300-second past policy
```

However, between `T` and the final deadline, a copy can still pass the **timestamp + HMAC** check. Thus, claiming "we added a timestamp so replay is impossible" is **incorrect** without further guarantees.

### 2.2. What extra conditions are needed to block the second attempt?

A common solution combines:

```text
Valid HMAC
    AND timestamp within window
    AND nonce never accepted before within replay scope
    AND key still active
    AND principal authorized to access resource
```

A **nonce** is a fresh value per request signing. The server must **record it atomically** in a shared replay store. Timestamps alone are **not enough**; nonces without state storage are also **not enough**.

## 3. Threat model: what do timestamps protect against and what do they not?

| Adversary capability | How does a signed timestamp help? | What else is needed? |
| --- | --- | --- |
| Captures a signed request **after it expires** | Server rejects via time window | Reliable clock, fail-closed rejection |
| Replays the request **within the window** | Timestamp is still valid | Nonce + atomic replay store |
| Modifies `X-Timestamp` to refresh an old request | HMAC must fail **if timestamp is signed** | Proper canonical request, never omit signed headers |
| Generates a new timestamp **without the secret** | Cannot compute a new HMAC | Secret management, proper MAC verification |
| Steals the **shared secret** | Can forge new requests with fresh timestamps/nonces/signatures | Key revocation/rotation, compromise investigation, authorization |
| Sends a copy **arriving before the real sender** | Copy may win the first-use nonce race | TLS, protecting logs/credentials, minimizing signed request exposure |
| Replays the same request to **two nodes concurrently** | Both see a valid timestamp | Consistent replay store with atomic insert-if-absent |
| Replays across **two asynchronous regions** | Timestamp does not prevent it | Appropriate consistency/fencing or narrowed advertised guarantees |
| Modifies unsigned resource/path/body | Timestamp does not protect omitted fields | Sign all fields affecting request semantics |
| Valid HMAC client **lacking permission** | Timestamp does not grant permissions | Independent authorization |

**Threat model conclusion:** a timestamp is a **freshness constraint**; it bounds **how long** a signed request can be reused. Single-use replay prevention is a **stateful** property of the system or requires an equivalently designed protocol mechanism.

## 4. Defining timestamps in the HMAC-SHA256-V1 contract

HMAC does not dictate a single timestamp format. Each API must **specify** it rather than guessing.

This lesson uses the illustrative contract **`HMAC-SHA256-V1`**:

| Component | Example contract |
| --- | --- |
| Header | `X-Timestamp`, appears **exactly once** |
| Unit | **Unix epoch seconds** since 1970-01-01T00:00:00Z |
| Syntax | ASCII decimal, no `+`/`-` signs, no fractional part |
| Canonical representation | No leading zeros, except the value `0` |
| Illustrative format limit | `0` or up to 12 digits, fits in `long` |
| Timezone | No timezone text; epoch value is an absolute instant |
| Identifier in canonical | Line `x-timestamp:<seconds>`, fixed lowercase header name |
| Past window | **300 seconds** |
| Future window | **60 seconds** |
| Boundary | **Inclusive** acceptance at both lower and upper bounds |
| Nonce | `X-Nonce`, 16 CSPRNG bytes, 22-char unpadded Base64URL |
| Signature | Full 32-byte HMAC-SHA-256, padded Basic Base64 |
| Other signed fields | Method, public path, raw query, selected headers, raw body hash |
| Bad format, store error, invalid key | **Reject**, do not fall back to unpermitted defaults |

**This is an example contract, not a default of RFC 7230, RFC 9110, or every HMAC API.** Other product contracts may choose milliseconds or RFC 3339 dates, but both sides must agree on **how canonical bytes are built** and how freshness is checked.

### 4.1. Why choose Unix seconds instead of date strings?

Java's `Instant.now().getEpochSecond()` yields seconds since the epoch. It is independent of client timezone formatting. By contrast, `LocalDateTime.now().toString()` can cause ambiguity because local time carries no offset and two machines may have different timezones.

```java
import java.time.Clock;
import java.time.Instant;

Clock clock = Clock.systemUTC();

String timestampHeader =
        Long.toString(Instant.now(clock).getEpochSecond());
```

Never use `System.currentTimeMillis()` directly for a **seconds**-based contract. Never parse a 13-digit string and divide by 1000 as an automatic fallback. The timestamp unit is **part of the signing protocol version**.

### 4.2. The signature must protect the exact timestamp representation

For example, the sender signs:

```text
x-timestamp:1795856400
```

The verifier must not overwrite this line with `x-timestamp:1795856401` just because the server clock ticked forward by one second. The timestamp is verified from the **signed header value in the request**, and then **compared against the server clock** to evaluate freshness.

If one side uses the original decimal string while the other parses it to a `long` and re-formats it with leading zeros, whitespace, or another timezone, the HMAC can diverge. V1 chooses to **reject noncanonical representations** rather than silently fixing inputs.

## 5. Timestamp window: bounding request age with explicit comparisons

Let:

- `s` = signed timestamp (Unix seconds) sent and signed by the client;
- `n` = server timestamp at verification time;
- `P = 300` = maximum allowed past age;
- `F = 60` = maximum amount the client clock may lead the server.

A request is valid in time when:

\[
n-P \le s \le n+F
\]

Or equivalently:

\[
s-F \le n \le s+P
\]

Both forms are equivalent and help catch inverted-sign bugs in tests.

### 5.1. A concrete numerical example

Suppose the server clock is `1795856400`:

| Signed timestamp | Offset from server | **Time check** result |
| --- | ---: | --- |
| `1795856099` | 301 seconds old | **Reject** |
| `1795856100` | Exactly 300 seconds old | Accept |
| `1795856101` | 299 seconds old | Accept |
| `1795856399` | 1 second old | Accept |
| `1795856400` | Equal to server | Accept |
| `1795856401` | 1 second in future | Accept |
| `1795856459` | 59 seconds in future | Accept |
| `1795856460` | Exactly 60 seconds in future | Accept |
| `1795856461` | 61 seconds in future | **Reject** |

"Accept" in this table only means **passing the time window**. A request can still be rejected for a bad signature, duplicate nonce, revoked key, or lack of client authorization.

### 5.2. Should you use a symmetric check `abs(now - s) <= 300`?

No, when the contract defines **two different limits**. Checking `Math.abs(n-s) <= 300` allows clients **up to 300 seconds** in the future, violating a rule that permits only **60 seconds**.

Moreover, subtracting extreme `long` values can **overflow**. Checking both bounds explicitly alongside a format/range policy is easier to reason about and audit.

### 5.3. Is a wider time window safer?

A large window reduces false rejections during slow networks or client clock drift, but extends the duration an attacker can **try using an unreserved copy** and increases nonce storage requirements.

Conversely, too small a window breaks systems with queueing, distant networks, or unsynchronized clocks.

Choose the window based on **network latency distribution**, time sync, endpoint risk, and operational SLAs. Never widen the window indefinitely to mask broken NTP, abnormal delays, or poor retry policies.

## 6. Timestamps must be HMAC-signed, not merely present as a header

If the client sends `X-Timestamp` **without placing it into the canonical request**, an attacker can edit the timestamp and **keep the old signature**.

**Flawed design:**

```text
canonical = method + path + query + bodyHash
signature = HMAC(secret, canonical)

HTTP:
  X-Timestamp: 1795856400  // Unsigned
```

An attacker can replace `X-Timestamp` with a current time while the verifier **still computes the same expected HMAC**. The freshness check then fails to stop signature lifespan extension.

**Correct design:**

```text
canonical = version
          + method
          + public path
          + raw query
          + selected headers
          + "x-timestamp:" + signedTimestamp
          + "x-nonce:" + nonce
          + bodyHash

signature = HMAC(secret, UTF8(canonical))
```

The server reconstructs canonical bytes from the **actual received HTTP request** and compares the HMAC tag. When an attacker alters the timestamp, nonce, or body without the secret to re-sign, the expected raw MAC must change.

### 6.1. Other headers also need consideration

Even if the timestamp is signed properly, leaving **method, URI, or body unsigned** still leaves integrity gaps. For instance, if an attacker edits `merchantId` in the query while the server only verifies timestamp/body hash, the request will be interpreted differently from what the sender intended to protect.

Fields affecting processing semantics — method, public path/query, content type/body bytes, client/key ID, timestamp, nonce, and possibly `Idempotency-Key` — must have an **exact signing contract** or be derived from another trusted boundary.

## 7. Golden vector: shifting timestamp by one second must change the signature

To verify that the **timestamp is inside the signed data**, use an independent fixture.

Illustrative HTTP request:

```http
POST /v1/payments?merchantId=m-42 HTTP/1.1
Content-Type: application/json
X-Client-Id: client-42
X-Key-Id: key-demo-01
X-Timestamp: 1795856400
X-Nonce: AAAAAAAAAAAAAAAAAAAAAA
X-Signature: <base64-hmac-sha256>

{"orderId":"O-42","amount":250000,"currency":"VND"}
```

The test body contains **exactly 51 UTF-8 bytes**, with no trailing newline. SHA-256 of that body in lowercase hex:

```text
ea646bb8b1903a83256034142a633e90ffad35b3a40bb4c5f0e8f1eb4f4f27f9
```

The V1 canonical request is **10 LF-delimited lines**, with no trailing LF:

```text
HMAC-SHA256-V1
POST
/v1/payments
merchantId=m-42
content-type:application/json
x-client-id:client-42
x-key-id:key-demo-01
x-timestamp:1795856400
x-nonce:AAAAAAAAAAAAAAAAAAAAAA
ea646bb8b1903a83256034142a633e90ffad35b3a40bb4c5f0e8f1eb4f4f27f9
```

The canonical request above is **240 UTF-8 bytes** long. **Test-only** secret of 32 ASCII bytes:

```text
0123456789abcdef0123456789abcdef
```

Full HMAC-SHA-256, padded Basic Base64:

```text
GMGNFyHLvQHRH53KE9+jTILR1qc0HauQJiX06bXm1n0=
```

If **only** one line changes to:

```text
x-timestamp:1795856401
```

while keeping the same secret, body, URI, nonce, and remaining headers, the new signature is:

```text
yDUc2xZJMgJ2Gfa0IjTHiw1SFMmL5tMV8YNlPwj6gvk=
```

Both sample signatures were cross-checked via independent HMAC computation in the lab series. If an implementation produces the same signature for both timestamps, check **whether the timestamp is actually included in canonical bytes** or whether a stale timestamp value is being reused during signing.

**Do not use static vectors in production:** the secret is publicly readable, nonce `AAAAAAAAAAAAAAAAAAAAAA` is 16 zero bytes, and a fixed timestamp no longer ensures freshness against a live clock. Golden vectors test only **cryptographic and encoding consistency**; testing the window requires a **mocked server clock**.

### 7.1. Two distinct tests that must be separated

1. **HMAC binding test:** keep the secret/canonical fixture, change `1795856400` to `1795856401`, and verify that the two expected HMACs differ.
2. **Time-window test:** use a fixed server clock `1795856400`, confirm both `1795856400` and `1795856401` fall inside `-300/+60`.

A request having a valid timestamp **does not mean an old signature still works after modifying headers**.

## 8. Java 17: timestamp check and nonce TTL policy

The code below takes a decimal signed timestamp and a server time `nowSeconds`. It restricts the format before parsing, avoids auto-correcting input, and uses overflow-checked addition/subtraction.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.regex.Pattern;

public final class TimestampReplayPolicyV1 {
    public static final long MAX_PAST_SECONDS = 300L;
    public static final long MAX_FUTURE_SECONDS = 60L;

    // Illustrative margin: must be validated for the entire cluster.
    public static final long REPLAY_MARGIN_SECONDS = 60L;

    private static final Pattern CANONICAL_SECONDS =
            Pattern.compile("0|[1-9][0-9]{0,11}");

    private TimestampReplayPolicyV1() {}

    public static boolean isCanonical(String value) {
        return value != null &&
                CANONICAL_SECONDS.matcher(value).matches();
    }

    public static long epochSecond(Clock clock) {
        Objects.requireNonNull(clock, "clock");
        return Instant.now(clock).getEpochSecond();
    }

    public static boolean isFreshAt(
            String signedTimestamp, long nowSeconds) {

        if (!isCanonical(signedTimestamp)) return false;

        try {
            long signed = Long.parseLong(signedTimestamp);
            long min = Math.subtractExact(
                    nowSeconds, MAX_PAST_SECONDS);
            long max = Math.addExact(
                    nowSeconds, MAX_FUTURE_SECONDS);

            return signed >= min && signed <= max;
        } catch (NumberFormatException | ArithmeticException bad) {
            return false;
        }
    }

    // Call ONLY AFTER isFreshAt(...) == true.
    public static long ttlForAccepted(
            String signedTimestamp, long nowSeconds) {

        if (!isFreshAt(signedTimestamp, nowSeconds)) {
            throw new IllegalArgumentException("Expired timestamp");
        }

        long signed = Long.parseLong(signedTimestamp);
        long lastAccept = Math.addExact(
                signed, MAX_PAST_SECONDS);

        long remaining = Math.subtractExact(
                lastAccept, nowSeconds);

        return Math.max(1L,
                Math.addExact(remaining, REPLAY_MARGIN_SECONDS));
    }
}
```

**Boundary notes:**

- `isFreshAt` returns `true` **only for the time condition**. It does not invoke HMAC, write nonces, or grant permissions.
- `nowSeconds` must be captured **once** at verification time for all related window/TTL calculations. Do not read the clock separately across multiple lines to avoid boundary off-by-one bugs.
- `0|[1-9][0-9]{0,11}` is V1 syntax; it rejects `+`, `-`, decimal points, leading zeros, and Unix milliseconds.
- `ttlForAccepted` is based on the **remaining time until the latest moment the request can be accepted**, plus margin; it avoids forcing every nonce to use a flat `MAX_PAST_SECONDS` TTL.
- Time arithmetic uses `long` and `Math.addExact/subtractExact`; on overflow, **reject** rather than skipping checks.
- `REPLAY_MARGIN_SECONDS=60` is an **example assumption**; it does not automatically hold for every production clock-skew profile.

In production, `Clock.systemUTC()` must operate with synchronized clocks. If server clocks drift significantly or jump backward, the effective verification window can become wider than intended.

### 8.1. Why not use a monotonic clock for signed Unix seconds?

Monotonic time (`System.nanoTime()`) is suitable for measuring **durations within the same process**, not tied directly to the UTC epoch. You cannot divide `nanoTime` by one billion and compare it against a client-sent Unix timestamp.

To verify freshness of an **absolute instant**, use a monitored UTC wall clock; to measure latency or internal timeouts, use a suitable monotonic source. The two serve different purposes.

## 9. Java 17: generating timestamp and nonce before signing the request

The sender should freeze **timestamp/nonce/body bytes** before building the canonical request and computing HMAC. For nonces, use a high-entropy CSPRNG:

```java
import java.security.SecureRandom;
import java.time.Clock;
import java.util.Base64;

public final class RequestFreshnessV1 {
    private static final SecureRandom RANDOM = new SecureRandom();

    private RequestFreshnessV1() {}

    public static String freshTimestamp(Clock clock) {
        return Long.toString(
                TimestampReplayPolicyV1.epochSecond(clock));
    }

    public static String freshNonce() {
        byte[] bytes = new byte[16]; // 128 bits
        RANDOM.nextBytes(bytes);

        return Base64.getUrlEncoder()
                .withoutPadding().encodeToString(bytes);
    }

    public static boolean canonicalNonce(String value) {
        if (value == null
                || !value.matches("[A-Za-z0-9_-]{22}")) {
            return false;
        }

        final byte[] decoded;
        try {
            decoded = Base64.getUrlDecoder().decode(value);
        } catch (IllegalArgumentException invalid) {
            return false;
        }

        return decoded.length == 16
                && Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(decoded).equals(value);
    }
}
```

Usage:

```java
java.time.Clock clock = java.time.Clock.systemUTC();

String timestamp = RequestFreshnessV1.freshTimestamp(clock);
String nonce = RequestFreshnessV1.freshNonce();

// These exact two values are inserted into the canonical request,
// then attached as X-Timestamp and X-Nonce on the HTTP request.
```

Do not generate a different nonce after signing, and do not convert timestamps from seconds to milliseconds inside an interceptor. After signing, do not let HTTP clients/proxies mutate HMAC-protected fields without a valid canonicalization rule.

**Note:** valid nonce formatting **does not prove** the value came from a CSPRNG. A test nonce of all `A`s is valid Base64URL, yet fails production randomness requirements.

## 10. Java 17: signer/verifier binding timestamp with HMAC

To clearly show where **timestamps participate in the MAC** and where **timestamps bound replay**, the example below only allows the illustrative endpoint:

```text
POST /v1/payments?merchantId=m-42
Content-Type: application/json
```

A general implementation must normalize request target, query, headers, content coding, and body per **a dedicated contract for the real API**. Do not use this illustrative utility for arbitrary endpoints.

### 10.1. Immutable request model and key/replay dependencies

```java
import java.util.Objects;

public final class ReplayInterfacesV1 {
    private ReplayInterfacesV1() {}

    public record SignedRequest(
            String method,
            String publicRawPath,
            String rawQuery,
            String contentType,
            String clientId,
            String keyId,
            String timestamp,
            String nonce,
            byte[] bodyBytes) {

        public SignedRequest {
            Objects.requireNonNull(bodyBytes, "bodyBytes");
            bodyBytes = bodyBytes.clone();
        }

        @Override
        public byte[] bodyBytes() {
            return bodyBytes.clone();
        }
    }

    public record ActiveKey(
            String authenticatedPrincipal, byte[] secret) {

        public ActiveKey {
            Objects.requireNonNull(
                    authenticatedPrincipal, "authenticatedPrincipal");
            Objects.requireNonNull(secret, "secret");
            if (secret.length == 0) {
                throw new IllegalArgumentException("Empty secret");
            }
            secret = secret.clone();
        }

        @Override
        public byte[] secret() {
            return secret.clone();
        }
    }

    @FunctionalInterface
    public interface KeyResolver {
        // Return only a key belonging to the client/keyId and still active.
        ActiveKey resolveActive(String clientId, String keyId);
    }

    @FunctionalInterface
    public interface ReplayStore {
        // Must be atomic insert-if-absent, with real TTL.
        // Store failures must fail closed, never return true.
        boolean reserveOnce(String authenticatedPrincipal,
                            String nonce, long ttlSeconds);
    }
}
```

`SignedRequest` keeps a snapshot of the body bytes so callers do not accidentally mutate them after preparing to sign. `KeyResolver` and `ReplayStore` are **application interfaces**, not production secret manager/Redis implementations.

### 10.2. Canonical request, signer, and verifier

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Objects;
import java.util.Optional;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class ReplayHmacV1 {
    private ReplayHmacV1() {}

    private static boolean validId(String id) {
        return id != null
                && id.matches("[A-Za-z0-9._-]{1,80}");
    }

    public static String canonical(
            ReplayInterfacesV1.SignedRequest req)
            throws GeneralSecurityException {

        Objects.requireNonNull(req, "request");

        if (!"POST".equals(req.method())
                || !"/v1/payments".equals(req.publicRawPath())
                || !"merchantId=m-42".equals(req.rawQuery())
                || !"application/json".equals(req.contentType())
                || !validId(req.clientId())
                || !validId(req.keyId())
                || !TimestampReplayPolicyV1.isCanonical(
                        req.timestamp())
                || !RequestFreshnessV1.canonicalNonce(
                        req.nonce())) {
            throw new IllegalArgumentException(
                    "Invalid HMAC-SHA256-V1 request");
        }

        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(req.bodyBytes()));

        return String.join("\n",
                "HMAC-SHA256-V1",
                req.method(),
                req.publicRawPath(),
                req.rawQuery(),
                "content-type:" + req.contentType(),
                "x-client-id:" + req.clientId(),
                "x-key-id:" + req.keyId(),
                "x-timestamp:" + req.timestamp(),
                "x-nonce:" + req.nonce(),
                bodyHash);
    }

    private static byte[] mac(byte[] secret, String canonical)
            throws GeneralSecurityException {

        Objects.requireNonNull(secret, "secret");
        if (secret.length == 0) {
            throw new IllegalArgumentException("Empty secret");
        }

        // Mac holds mutable state; instantiate locally per call.
        Mac hmac = Mac.getInstance("HmacSHA256");
        hmac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return hmac.doFinal(
                canonical.getBytes(StandardCharsets.UTF_8));
    }

    public static String sign(
            ReplayInterfacesV1.SignedRequest req,
            byte[] secret) throws GeneralSecurityException {

        return Base64.getEncoder()
                .encodeToString(mac(secret, canonical(req)));
    }

    public static Optional<String> verifyAndReserve(
            ReplayInterfacesV1.SignedRequest req,
            String suppliedSignature,
            Clock serverClock,
            ReplayInterfacesV1.KeyResolver keys,
            ReplayInterfacesV1.ReplayStore replay)
            throws GeneralSecurityException {

        Objects.requireNonNull(req, "request");
        Objects.requireNonNull(serverClock, "serverClock");
        Objects.requireNonNull(keys, "keys");
        Objects.requireNonNull(replay, "replay");

        // Read clock once for both window and TTL.
        long now = TimestampReplayPolicyV1.epochSecond(serverClock);
        if (!TimestampReplayPolicyV1.isFreshAt(
                req.timestamp(), now)) {
            return Optional.empty();
        }

        // Canonicalize/check the actual received body bytes.
        String canonical;
        try {
            canonical = canonical(req);
        } catch (IllegalArgumentException malformed) {
            return Optional.empty();
        }

        // clientId/keyId are only lookup hints before HMAC.
        ReplayInterfacesV1.ActiveKey active =
                keys.resolveActive(req.clientId(), req.keyId());

        if (active == null) {
            return Optional.empty();
        }

        // Full 32-byte HMAC-SHA-256 tag = 44-char padded Base64.
        if (suppliedSignature == null
                || suppliedSignature.length() != 44) {
            return Optional.empty();
        }

        final byte[] supplied;
        try {
            supplied = Base64.getDecoder()
                    .decode(suppliedSignature);
        } catch (IllegalArgumentException invalidBase64) {
            return Optional.empty();
        }

        if (supplied.length != 32
                || !Base64.getEncoder()
                        .encodeToString(supplied)
                        .equals(suppliedSignature)) {
            return Optional.empty();
        }

        byte[] expected = mac(active.secret(), canonical);
        if (!MessageDigest.isEqual(expected, supplied)) {
            return Optional.empty();
        }

        // Record nonce ONLY AFTER valid HMAC.
        long ttl = TimestampReplayPolicyV1.ttlForAccepted(
                req.timestamp(), now);

        if (!replay.reserveOnce(
                active.authenticatedPrincipal(),
                req.nonce(), ttl)) {
            return Optional.empty();
        }

        // Caller must proceed to authorization/idempotency.
        return Optional.of(active.authenticatedPrincipal());
    }
}
```

**Important code limitations:**

1. `canonical` supports only the sample endpoint. In real requests, method/path/query/headers/body must come from the **actual received HTTP request** at the verification point; do not use an arbitrary client-supplied `X-Original-URI`.
2. The HTTP adapter must reject **duplicate signed headers**, enforce size limits, and apply **Content-Encoding policy** before invoking the verifier.
3. `ReplayInterfacesV1.KeyResolver` must enforce **key lifecycle** and return the secret for the true principal; the request's key ID **does not prove identity** until the MAC matches.
4. `verifyAndReserve` returns `Optional<String>` for the authenticated principal only when both **signature and nonce reservation** succeed. It **does not perform authorization**.
5. When the replay store fails, never catch the exception and return a success value. The authentication flow must **fail closed**.
6. Time checks, HMAC, and the nonce store **do not replace** TLS, schema validation, or idempotency.
7. The code uses `MessageDigest.isEqual` over two **32-byte** tags; never let the client specify how many tag bytes to compare.
8. Signing input uses a body hash computed by the server **over raw bytes**, never trusting an unverified sender-declared digest.

## 11. Why can timestamps not replace nonces?

One might try reducing state by using only:

```text
signature = HMAC(secret, method || URI || timestamp || bodyHash)
accept if HMAC valid and timestamp within 300 seconds
```

However, this **cannot distinguish** two submissions of the exact same request within that window. Both carry a valid timestamp and the same valid signature.

If the security requirement is "each signed request **is accepted at most once**," you typically need:

- A **signed** nonce or attempt identifier.
- A shared replay store scoped by **authenticated principal**.
- An **atomic check-and-insert** operation.
- A TTL lasting until the timestamp can certainly no longer be accepted.
- Fail-closed behavior when reservation cannot be guaranteed.
- Retry and business idempotency policies.

### 11.1. Which fields should form the replay key?

With a **single-use nonce across the client**:

```text
replayKey = "hmac-replay:v1:"
          + encode(authenticatedPrincipalId)
          + ":"
          + nonce
```

The **authenticated principal** is known only after the HMAC matches an active key's secret. Never trust an unauthenticated `X-Client-Id`.

**It is not strictly necessary to include key ID in the replay key.** If a principal switches from `key-A` to `key-B` during key rotation, both keys represent the same client; choosing `(principal,nonce)` avoids inadvertently allowing the same nonce to be accepted again when rotating keys.

Replay keys need safe delimiting/encoding, character restrictions, and length bounds; never concatenate arbitrary identifiers in ways that create collisions.

### 11.2. Atomicity: checking then setting separately is wrong

```text
Instance A: exists(key) = false
Instance B: exists(key) = false
Instance A: set(key) and accept
Instance B: set(key) and accept
=> replay can be processed twice
```

The primitive must be **atomic insert-if-absent**. For example, a Redis command on a primary:

```redis
SET hmac-replay:v1:client-42:AAAAAAAAAAAAAAAAAAAAAA 1 NX EX 420
```

`NX` ensures writing only if absent; `EX 420` sets the lifetime. **420 seconds is only an example**, depending on timestamp policy and clock assumptions.

**Do not equate** atomicity of a single command on a Redis primary with absolute durability/consistency across failover or multi-region setups. If a system replicates replay records asynchronously and can lose records during primary failover, old requests can be accepted again. Production designs must analyze recovery/fencing/replication and actual guarantee levels.

## 12. Replay record TTL must exceed the timestamp's valid lifetime

This is a very easy mistake to make with timestamp-based replay protection.

Under policy:

\[
n-300 \le s \le n+60
\]

A request with signed timestamp `s` remains eligible by time **until** server time reaches:

\[
n_{\text{last}} = s + 300
\]

Suppose initially the server is at `n=1000` and the request carries future timestamp `s=1060`. The request is accepted because `s=n+60`.

```text
First time:
  now = 1000
  signedTimestamp = 1060
  maxFuture = 60
  maxPast = 300

Latest still-valid time:
  1060 + 300 = 1360

Remaining span at reservation time:
  1360 - 1000 = 360 seconds
```

If the nonce is stored for **only 300 seconds from the first time**, the record can expire at `n=1300` while the request is **still valid until `n=1360`**. An attacker re-sending a copy after record deletion can pass the nonce check again.

One calculation approach:

\[
\text{remaining}(s,n) = (s+P)-n
\]

\[
\text{replayTTL}(s,n) = \max(1,\text{remaining}(s,n)+M)
\]

Where `M` is an operationally justified safety margin: **maximum clock skew between verifier instances**, latency, and store uncertainties.

With `P=300, F=60, M=60`, the case `s=n+60` gives `TTL=420` seconds.

### 12.1. Why care about clock skew between nodes?

If node A has a **fast** clock and node B has a **slow** clock, a record may be written at A and then replayed to B. B may still consider the timestamp valid after the record's TTL has already expired under A's time/rules.

Systems must **monitor clock offsets**, synchronize time, and choose margins covering **every verifier that can accept the request**. No finite TTL can compensate for arbitrary clocks or replay records evicted prematurely due to cache eviction.

### 12.2. Never turn an already rejected nonce into "accepted"

If a request has an expired timestamp, never **renew** the timestamp using current server time to "help the client":

```text
Wrong:
  if request expired:
      signedTimestamp = now
      continue verification

Right:
  if request expired:
      reject; sender must make a new signed request
```

Modifying the timestamp after client signing means HMAC no longer protects the same bytes; if the server ignores this error, replay protection is broken.

## 13. Distinguishing legitimate retries, replay attacks, and idempotency

In payments, a sender may retry after a timeout. Scenario:

```mermaid
sequenceDiagram
    autonumber
    participant C as Sender
    participant V as HMAC verifier
    participant R as Replay store
    participant B as Business/idempotency DB
    C->>V: POST T1,N1,S1 with Idempotency-Key PAY-O42
    V->>R: Reserve principal,N1
    R-->>V: First-use accepted
    V->>B: Create payment PAY-O42
    B-->>V: Transaction committed
    Note over C,V: Response lost
    C->>C: Get T2, generate N2, compute S2
    C->>V: POST T2,N2,S2 same intent PAY-O42
    V->>R: Reserve principal,N2
    R-->>V: First-use accepted
    V->>B: Check idempotency key
    B-->>C: Return previous transaction state
```

An **intentional retry** requires a **new timestamp, new nonce, and new signature**, while keeping the **idempotency key** of the same business intent.

| Scenario | Timestamp | Nonce | Signature | Idempotency key |
| --- | --- | --- | --- | --- |
| First send | `T1` | `N1` | `S1` | `PAY-O42` |
| Attacker replays verbatim request | `T1` | `N1` | `S1` | `PAY-O42` |
| Legitimate client retry | `T2` | `N2` | `S2` | **`PAY-O42`** |
| Different transaction | `T3` | `N3` | `S3` | `PAY-O43` |

The replay store does not know whether a transaction committed. If the server **successfully reserves a nonce but crashes before processing**, the nonce may still be consumed. That is why nonces must not serve as **idempotency keys** or promise "exactly-once business effects."

If `Idempotency-Key` governs business behavior, the signing contract must **protect that header** or bind it via another trusted source. Never rely on an unsigned value that an attacker could modify to alter the meaning of a verified request.

### 13.1. Request stolen before its first send

If an attacker captures a validly signed request and **submits it before the real sender**, the attacker can win the **first-use reserve** operation. The system will block the second copy arriving later, without knowing which first request came from the "rightful" party.

Therefore, **TLS**, safeguarding request logs/traces, protecting secrets, rate limiting, authorization, and business constraints remain necessary. Timestamps/nonces are neither content encryption nor proof of device identity.

## 14. Java 17 and JUnit 5: testing freshness, signatures, and replay

### 14.1. Testing time boundaries with `Clock.fixed`

With timestamp `1795856400` and a fixed server clock, test both boundaries:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class TimestampReplayPolicyV1Test {
    private static final long NOW = 1795856400L;
    private static final Clock FIXED = Clock.fixed(
            Instant.ofEpochSecond(NOW), ZoneOffset.UTC);

    @Test
    void acceptedInclusiveBoundaries() {
        assertTrue(TimestampReplayPolicyV1.isFreshAt(
                "1795856100", TimestampReplayPolicyV1.epochSecond(FIXED)));
        assertTrue(TimestampReplayPolicyV1.isFreshAt(
                "1795856400", NOW));
        assertTrue(TimestampReplayPolicyV1.isFreshAt(
                "1795856460", NOW));
    }

    @Test
    void rejectedOutsideBoundaries() {
        assertFalse(TimestampReplayPolicyV1.isFreshAt(
                "1795856099", NOW));
        assertFalse(TimestampReplayPolicyV1.isFreshAt(
                "1795856461", NOW));
    }

    @Test
    void rejectsMalformedTimestamps() {
        String[] bad = {
                null, "", " 1795856400", "01795856400",
                "+1795856400", "-1795856400",
                "1795856400.0", "1795856400000",
                "1795856400\n", "invalid"
        };

        for (String value : bad) {
            assertFalse(
                    TimestampReplayPolicyV1.isFreshAt(value, NOW),
                    "Rejected input=" + value);
        }
    }

    @Test
    void futureBoundaryNeedsFullReplayTtl() {
        assertEquals(420,
                TimestampReplayPolicyV1.ttlForAccepted(
                        "1795856460", NOW));
    }
}
```

These tests use **virtual time**, avoiding `Thread.sleep(300_000)`. Never compare a golden vector's static timestamp against real `Instant.now()` in unit tests, or tests will expire based on the CI execution date.

### 14.2. Independent signature test with timestamp

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class ReplayHmacV1Test {

    private static final byte[] SECRET = (
            "0123456789abcdef0123456789abcdef"
    ).getBytes(StandardCharsets.US_ASCII);

    private static ReplayInterfacesV1.SignedRequest sample(
            String timestamp, String nonce) {

        byte[] rawBody = (
                "{\"orderId\":\"O-42\",\"amount\":250000,"
              + "\"currency\":\"VND\"}"
        ).getBytes(StandardCharsets.UTF_8);

        return new ReplayInterfacesV1.SignedRequest(
                "POST", "/v1/payments", "merchantId=m-42",
                "application/json", "client-42", "key-demo-01",
                timestamp, nonce, rawBody);
    }

    @Test
    void signatureBindsTimestamp() throws Exception {
        var first = sample(
                "1795856400", "AAAAAAAAAAAAAAAAAAAAAA");
        var oneSecondLater = sample(
                "1795856401", "AAAAAAAAAAAAAAAAAAAAAA");

        assertEquals(
                "GMGNFyHLvQHRH53KE9+jTILR1qc0HauQJiX06bXm1n0=",
                ReplayHmacV1.sign(first, SECRET));
        assertEquals(
                "yDUc2xZJMgJ2Gfa0IjTHiw1SFMmL5tMV8YNlPwj6gvk=",
                ReplayHmacV1.sign(oneSecondLater, SECRET));

        assertNotEquals(
                ReplayHmacV1.sign(first, SECRET),
                ReplayHmacV1.sign(oneSecondLater, SECRET));
    }

    @Test
    void firstUseAcceptsButExactReplayRejects() throws Exception {
        var req = sample(
                "1795856400", "AAAAAAAAAAAAAAAAAAAAAA");

        String tag = ReplayHmacV1.sign(req, SECRET);

        // Test double: valid ONLY for concurrency in a single JVM;
        // does not replace real Redis/DB store in multi-node deployments.
        var seen = new java.util.concurrent.ConcurrentHashMap<
                String, Boolean>();

        ReplayInterfacesV1.ReplayStore store =
                (principal, nonce, ttl) ->
                    seen.putIfAbsent(
                        principal + ":" + nonce, true) == null;

        ReplayInterfacesV1.KeyResolver resolver =
                (clientId, keyId) -> {
                    if (!"client-42".equals(clientId)
                            || !"key-demo-01".equals(keyId)) {
                        return null;
                    }
                    return new ReplayInterfacesV1.ActiveKey(
                            "client-42", SECRET);
                };

        var fixed = java.time.Clock.fixed(
                java.time.Instant.ofEpochSecond(1795856400L),
                java.time.ZoneOffset.UTC);

        assertTrue(ReplayHmacV1.verifyAndReserve(
                req, tag, fixed, resolver, store).isPresent());

        assertTrue(ReplayHmacV1.verifyAndReserve(
                req, tag, fixed, resolver, store).isEmpty());
    }
}
```

The tests above are **JUnit 5 examples**, requiring the appropriate project dependency to run. This lesson does not execute Gradle or perform Content QA verification; executing them in a project environment belongs to subsequent verification.

### 14.3. Testing "altered timestamp with old signature" does not reserve nonce

When a client changes `X-Timestamp` without generating a new HMAC, the verifier must **reject before recording the nonce**. Tests should use a `ReplayStore` counting invocations:

```java
var reserveCount = new java.util.concurrent.atomic.AtomicInteger();

ReplayInterfacesV1.ReplayStore store =
        (principal, nonce, ttl) -> {
            reserveCount.incrementAndGet();
            return true;
        };

// Create signature for timestamp T, then invoke verifier with
// request using T+1 and old signature. HMAC must fail.
// Afterward assertEquals(0, reserveCount.get()).
```

If the replay store is called when the MAC fails, the code is **recording data from an unauthenticated request**. That violates verification order and can enable DoS.

## 15. Clocks, proxies/gateways, and distributed systems

In multi-tier infrastructure, the timestamp is signed by the client backend and evaluated at a specific verification point. Any layer modifying the timestamp **after signing** can break the HMAC; any verifier with significant clock drift can misjudge request freshness.

```text
Signed request from client
    |
    v
Load balancer / CDN / WAF
    |
    v
API gateway (may verify HMAC)
    |
    v
Backend verifier
    |
    v
Replay store + authorization
    |
    v
Business handler
```

| Scenario | Consequence | Test or mitigation |
| --- | --- | --- |
| Client uses milliseconds instead of seconds | Timestamp far in the future | Reject via format/window |
| Different client timezone | Epoch seconds unchanged if calculated properly | Test UTC/Asia/Ho_Chi_Minh with same `Instant` |
| Node A clock 120s fast | Request may appear too old | Monitor NTP/clock offset |
| Node B clock 120s slow | Request may appear too far in the future | Unify window/clock policy |
| Gateway rewrites `X-Timestamp` | Canonical HMAC differs | Do not mutate signed headers |
| Gateway modifies URI/body while preserving timestamp | HMAC may fail due to other components | Verify exact public canonical target |
| Gateway verifies + backend reserves same nonce again | Backend treats valid request as replay | Pick one reservation point or hop-specific scope |
| Each API node has its own replay cache | Same request accepted on another node | Shared/consistent store |
| Multi-region eventual replication | Two regions may both reserve before syncing | Design appropriate consistency/fencing |
| Store eviction or failover loses nonce | Old request can be accepted again | Capacity, durability, fail-closed policy |
| Queue delay exceeds 300 seconds | Stale timestamp, request expired | Sign close to actual dispatch time |
| Proxy alters `Content-Encoding`/body bytes | Content hash/HMAC no longer valid | Lock down raw-body/decoded-body contract |

### 15.1. Clock skew is no excuse to skip verification

If nodes A and B have different clocks, never resolve it by "accepting all timestamps when NTP fails." When reliable time cannot be determined, the system must **monitor, alert, and fail closed** for sensitive endpoints based on product risk.

The server timestamp must come from a **trusted clock at the verification point**, not from `X-Forwarded-Date` or headers sent by an Internet client. Gateway metadata may only be used if trust boundaries are clearly designed and protected.

### 15.2. Beware of double verification

If the gateway already checks HMAC and **reserves the nonce**, the backend must not **reserve the same replay key again** in the same scope; otherwise the backend will reject internal forwards of that very request.

Options:

1. Verify + reserve **once at the gateway**, then pass the principal over a trusted internal channel and let the backend check authorization.
2. Or have the gateway skip reservation while the backend handles verify + reserve over preserved request data.
3. Or design **hop-specific authentication** with separate nonces/keys/scopes, with full threat modeling and testing.

Never accidentally share the same replay store between two tiers without an explicit agreement.

## 16. Test matrix: proving timestamp-based replay protection actually works

| ID | Input/scenario | Expectation |
| --- | --- | --- |
| R01 | Canonical decimal Unix seconds timestamp | Parses cleanly |
| R02 | Milliseconds-formatted timestamp | Reject |
| R03 | Has `+`, `-`, or leading zero | Reject |
| R04 | Timestamp contains space/tab/CRLF | Reject |
| R05 | Overlong or overflowing timestamp | Reject, never skip check |
| R06 | `X-Timestamp` header appears twice | Reject at HTTP adapter |
| R07 | `s=n-300` | Passes time window |
| R08 | `s=n-301` | Reject |
| R09 | `s=n+60` | Passes time window |
| R10 | `s=n+61` | Reject |
| R11 | Changed timestamp with old signature kept | HMAC mismatch |
| R12 | Two golden vectors `T` and `T+1` | Different signatures matching fixtures |
| R13 | Timestamp sent **unsigned** | Security test catches tampering risk |
| R14 | Same request replayed after expiration | Time window rejects |
| R15 | Same request replayed **within** window | Replay store rejects |
| R16 | Wrong HMAC yet fresh nonce | Must not reserve nonce |
| R17 | Modified nonce with old signature kept | HMAC mismatch |
| R18 | Malformed 128-bit Base64URL nonce | Reject |
| R19 | Two concurrent requests with same nonce | At most one reservation succeeds |
| R20 | Replay of same nonce across two API nodes | Second copy rejected |
| R21 | Replay after key rotation for same principal | Old nonce still cannot be reused |
| R22 | Replay across two regions | Test consistency; never advertise guarantees beyond store capability |
| R23 | Nonce TTL exactly 300s, timestamp at future bound | Test exposes **replay gap** |
| R24 | TTL computed as `s+P-n` + margin | Nonce survives until request is no longer valid |
| R25 | Store timeout/unavailable | Fail closed, do not run business logic |
| R26 | Revoked key, timestamp still valid | Key resolver rejects |
| R27 | Client uses wrong key ID or wrong secret | HMAC rejects |
| R28 | Proxy alters signed `X-Timestamp` | HMAC rejects |
| R29 | Proxy alters signed URI/body | HMAC rejects |
| R30 | Both gateway and backend reserve nonce | Test catches double-verification flaw |
| R31 | Retry with fresh `T2,N2,S2` | Treated as a new send attempt if other steps pass |
| R32 | Retry with same idempotency key | Business logic produces no duplicate side effects |
| R33 | Valid HMAC/time/nonce, client lacks permission | Authorization rejects |
| R34 | Tests use static timestamp with `Clock.fixed` | Independent of CI run date |
| R35 | Node clock jumps forward/backward | Does not bypass window/replay |
| R36 | Client request copied before first use | Evaluate nonce limitations, protect TLS/logs |

**Testing layers to combine:**

- **Unit:** syntax, time-window, TTL calculation, canonicalization, HMAC golden vectors.
- **Property-based:** all inputs in/out of window, monotonic expiration under advancing server time, fuzzing timestamps.
- **Integration:** HTTP adapter, duplicate headers, proxy rewrites, content coding, key resolver.
- **Concurrency:** multiple JVMs reserving nonces concurrently, not just fake `ConcurrentHashMap`.
- **Failure injection:** Redis timeout/failover/eviction, node clock drift, queue delays.
- **Business/security:** authorization, idempotency, and zero side effects on verifier rejection.

### 16.1. Properties to verify via property-based tests

For fixed `s` and steadily increasing server time:

```text
n < s - 60           -> reject (too far in future)
s - 60 <= n <= s+300 -> accept in time
n > s + 300          -> reject (too old)
```

A request must never **become valid again** as server time advances without backward clock jumps. On malformed timestamp inputs, the parser must never throw an exception causing the system to **fail open**.

### 16.2. Failover/durability tests cannot be replaced by unit tests

`ConcurrentHashMap.putIfAbsent` proves atomicity **within one JVM**, not that a production replay store preserves records during replica failover or concurrent multi-region arrivals.

If a sensitive API requires **strict cross-node single-use**, integration tests must prove it using the **actual store configuration**, including concurrency and relevant failure modes.

## 17. Common design mistakes and how to fix them

| Mistake | Why is it dangerous? | Fix |
| --- | --- | --- |
| "Having a timestamp prevents replay" | Copies can still be used within the window | Sign nonce + replay store |
| Timestamp only in header, unsigned | Attacker can refresh old signatures | Include timestamp in canonical request |
| Using milliseconds for a seconds contract | Broken freshness checks | Standardize Unix seconds |
| Normalizing timestamps via `trim`/fallback | Ambiguous representations | Reject noncanonical formats |
| Using `Math.abs(now-s)` for asymmetric window | Allows future timestamps beyond policy | Check both bounds separately |
| Not injecting clock in unit tests | Tests flake depending on run date | `Clock.fixed/offset` |
| Nonce without a store | Server forgets used nonces | Stateful replay store |
| Recording nonce before valid HMAC | Forged requests occupy nonces causing DoS | Verify MAC before reserving |
| `GET` then `SET` on cache | Two nodes both win race | Atomic insert-if-absent |
| Nonce TTL = past window | Misses future skew | TTL until `s+P` + margin |
| Replay cache evicts prematurely | Old requests accepted again | Protect capacity, durability |
| Allowing request when store fails | Bypasses anti-replay | Fail closed |
| Replay key includes key ID instead of principal | Allows nonce reuse across rotation | Scope by principal |
| Retrying verbatim old request/signature | Blocked by anti-replay | Re-sign with fresh timestamp/nonce |
| Retrying with a new idempotency key | Can create duplicate business effects | Keep intent key and sign when needed |
| Gateway modifies timestamp/body/URI | HMAC no longer binds real data | Choose trust boundary and verify before rewrite |
| Key revoked while timestamp is fresh | Key policy bypassed | Resolver supplies only active keys |
| Skipping authorization because HMAC is valid | Client escalates across scopes/tenants | Independent authorization after HMAC |

### 17.1. Observing the system without leaking signed requests

In **test** environments, you can log canonical bytes as hex dumps using dummy data for comparison. In production, avoid logging secrets, sensitive request bodies, or **complete payloads including still-valid signatures and timestamps** — such copies can be used to race the first-use nonce.

Monitor:

- Rates of `expired_timestamp`, `future_timestamp`, `malformed_timestamp`.
- Skew between signed timestamps and server clock (aggregated with privacy controls).
- Rates of `invalid_mac`, `nonce_replayed`, `replay_store_unavailable`.
- Clock offset/NTP health across verifier nodes.
- Live replay record count, memory pressure, evictions, and store latency.
- Retry/idempotency outcomes and permission denials.

Do not create an overly detailed **oracle** for adversaries by publicly returning internal key/secret/replay-store state. Specific HTTP status codes depend on the API contract, yet every error path must prevent side effects from proceeding.

## 18. When can alternatives to timestamp + nonce be used?

Timestamp + nonce + store is a common model, though not the only possibility. **Pin down product requirements** before choosing:

| Option | Mechanism | Trade-off |
| --- | --- | --- |
| Timestamp-only | Sign timestamp, reject when expired | Stateless, simple; **does not block replay inside window** |
| Timestamp + nonce store | Signed timestamp + single-use nonce | Blocks repeated replays in window; needs consistent store, TTL, availability |
| Signed sequence number | Monotonically increasing counter per client | Can detect old requests; hard with concurrency/out-of-order and sharding |
| Unique request ID + durable ledger | Store processed request IDs | Tied to business logic, higher storage/capacity cost |
| Server-issued challenge | Server issues one-time challenges | Adds round trip, server manages challenges; suits some interactions |
| TLS channel/session binding | Binds request to protected channel per custom design | Limited across proxies/termination, does not replace idempotency |
| Idempotency ledger | Collapses repeats of same business intent | Blocks duplicate effects, **does not replace authentication and replay checks** |

Never claim a timestamp-only protocol is "replay-proof." It only limits **request age**. If a business operation is genuinely idempotent and the threat model accepts repeats within the window, state that **explicitly** rather than masking it as "nonce-free replay protection."

## 19. Practice exercise: designing replay protection for a payment API

A Java application sends:

```http
POST /v1/payments?merchantId=m-42 HTTP/1.1
Content-Type: application/json
X-Client-Id: client-42
X-Key-Id: key-demo-01
X-Timestamp: <unix-seconds>
X-Nonce: <fresh-base64url-nonce>
X-Signature: <base64-hmac>
```

The server uses a window of **300 seconds past and 60 seconds future**, multiple API instances, an atomic replay store, and rotatable secrets.

**Tasks:**

1. Why does the HMAC remain valid when an attacker replays the verbatim request?
2. If only a signed timestamp is added, can a copy sent **10 seconds after the first** pass freshness verification?
3. What happens if the timestamp header is sent yet omitted from the canonical string?
4. Choose a concrete timestamp format. Why should you not auto-guess seconds vs. milliseconds?
5. Given server time `1795856400`, classify `1795856099`, `1795856100`, `1795856460`, and `1795856461`.
6. Why must `nowSeconds` be captured once when evaluating both the window and TTL?
7. Which source must generate the nonce, how many bytes should it have, and where must it be signed?
8. If someone changes the nonce while keeping the old signature, which step must block it?
9. Why must you not reserve the nonce before HMAC succeeds?
10. Two API nodes receive the same request simultaneously: if the replay store runs `exists` then `put` separately, what can happen?
11. A request with `s=1060` is received at `n=1000`. With past=300/future=60, what are the latest valid timestamp and minimum policy TTL without margin? What with margin=60?
12. Client retries after timeout: which fields must change and which should stay the same for the same payment intent?
13. Replay store returns timeout after possibly writing the nonce. Should the verifier let the request proceed?
14. Client switches to another key ID yet reuses an old nonce. How should the replay key be scoped?
15. An attacker captures a signed request and sends it **before the sender**. Does the nonce store guarantee only the real sender is processed?
16. If HMAC, timestamp, and nonce are all valid, yet the principal lacks access to `merchantId=m-99`, which step blocks it?
17. When a gateway rewrites the public path after the sender signs, why is the error not necessarily timestamp-related?
18. In CI, which tests can run with `Clock.fixed` and which require a real multi-node replay store?

### Suggested answers

1. MAC signs **content** rather than remembering prior request appearances.
2. Yes, while within the window; a nonce store is needed to catch reuse.
3. Attacker can edit the timestamp to extend request lifetime without re-signing.
4. Canonical decimal Unix epoch seconds; guessing units creates protocol ambiguity.
5. `6099` rejected, `6100` accepted, `6460` accepted, `6461` rejected by time window.
6. Avoids boundary discrepancies if the clock ticks between steps and keeps decision consistency.
7. CSPRNG such as `SecureRandom`, 16 bytes/128 bits, unpadded Base64URL, signed via line `x-nonce:<nonce>`.
8. Expected HMAC must differ because nonce is a signed field.
9. Forged requests could pre-occupy nonces and deny the legitimate sender.
10. A race allows both to accept; atomic insert-if-absent is required.
11. Accepted until `n=1360`; 360 seconds remaining at reservation, plus 60s margin makes TTL 420 seconds.
12. New timestamp, nonce, signature; keep the idempotency key for the same intent.
13. No. Fail closed; the sender can retry with a new signature.
14. Scope by authenticated principal if the contract requires single-use nonces per client, not only per key ID.
15. No; the stolen copy can win first-use. TLS, log/secret protection, and authorization are required.
16. Independent authorization.
17. HMAC protects the URI and all other signed fields; verify the exact public request target.
18. Window/canonical/HMAC/TTL unit tests use a fixed clock; multi-node concurrency/failover require integration tests on real infrastructure.

## 20. Summary

**Timestamp-based replay protection does not mean timestamps alone stop all replays.** An **HMAC-signed** timestamp helps the server bound signed request age, narrowing the window during which a copy remains usable. Under the illustrative contract, `X-Timestamp` is canonical decimal **Unix epoch seconds**, accepted when:

\[
\text{serverNow} - 300 \le \text{signedTimestamp}
\le \text{serverNow} + 60
\]

To block copies **within the valid window**, you need a **signed nonce**, a shared replay store with **atomic insert-if-absent**, replay keys scoped by **authenticated principal**, and TTLs covering **the entire timestamp acceptance span** plus operational margin. Record the nonce **after valid HMAC**, and **fail closed** if reservation cannot be guaranteed.

When retrying, the sender generates a fresh timestamp, nonce, and signature while preserving the idempotency key for the same intent. Through proxies/gateways, sender and verifier must operate on **the same canonical HTTP request**. Key rotation, TLS, log protection, schema validation, and **authorization** remain independent layers.

Real-world assurance comes not from a single header, but from **byte-exact HMAC + freshness window + atomic replay state + clock synchronization + end-to-end tests + idempotency/authorization**. Keeping these layers sharply separated is the foundation for designing and evaluating reliable HMAC request authentication systems.
