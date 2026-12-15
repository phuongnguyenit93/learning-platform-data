# Request Timestamp: Binding Time to the HMAC Signature of an HTTP Request

An HTTP request with a **valid HMAC** can still be unsafe to execute: an observer who captures a valid request can resend the **exact same method, URI, headers, body, and signature**. Because HMAC is a deterministic computation, the server will recompute the same MAC. A **request timestamp** helps the server set a limit on when a signed request is still accepted; when paired with a **single-use nonce**, it becomes an essential part of the anti-replay mechanism.

In module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, we design HTTP request authentication using a **shared secret** and a **canonical request** consisting of method, URI, headers, or body according to a signing contract; practice signature verification, anti-replay using timestamp/nonce, key rotation management, proxy/gateway testing, and distinguish **authentication** from **authorization**. This lesson belongs to the **Timestamp** chapter, focusing on **the time value attached to the request by the client, protected by HMAC, and verified by the server**.

## 1. Learning Objectives

After this lesson, you can:

1. State the purpose of a request timestamp in HMAC authentication; distinguish **freshness** from a **non-replay** guarantee.
2. Choose a **versioned UTC** time format and explain the risks of timezones, milliseconds/seconds, text formatting, leap seconds, and clock skew.
3. Include the timestamp in the **signed canonical request**, without trusting a client-declared timestamp outside the signature.
4. Build an **acceptance window** policy with clear past/future bounds, using the server clock and testing boundaries accurately.
5. Combine the timestamp with a random nonce, atomic claim, and a **sufficiently long nonce TTL** in a multi-node system.
6. Write a Java 17 example using `Instant`, `Clock`, `DateTimeFormatter`/`ChronoUnit`, `SecureRandom`, `Mac`, and `MessageDigest.isEqual`.
7. Diagnose timestamp errors as distinct from HMAC errors, key rotation, gateway errors, 401, and authorization 403 errors.

## 2. What is a Request Timestamp?

A **request timestamp** is a time value attached to an HTTP request by the **sender** when preparing/sending it, for example:

```http
POST /v1/orders?channel=partner HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-202611
X-Timestamp: 2026-11-28T02:00:00Z
X-Nonce: Zq8DxKtUokcwPGNj3d_yvQ
X-Signature: v1=<BASE64_FULL_HMAC_SHA256>

{"sku":"BK-42","quantity":2}
```

`X-Timestamp` is **a signed header** in the illustrative contract. The value `2026-11-28T02:00:00Z` means **02:00 UTC**, equivalent to **09:00 UTC+07:00** on the same day; the letter `Z` indicates UTC. This is the time **declared** by the client, not inherently trustworthy on its own. The server must only use it to evaluate freshness **after ensuring the value belongs to the signed data and the MAC matches**.

Distinguish three types of timestamps:

| Value | Who provides it? | Purpose | Is it trustworthy for authentication? |
| --- | --- | --- | --- |
| **Request timestamp** (`X-Timestamp`) | Client | Binds request age and limits the replay window. | Only after a **valid HMAC** over the signed value. |
| **Server receive time** (`Instant.now(clock)`) | Server/verifier | Trusted reference to check whether the request is too old or too far in the future. | Must rely on a properly configured/synchronized clock. |
| **Business timestamp** (`createdAt`, `paidAt`) | Backend/database or business system | Records when an event occurred in the domain. | Does not inherently replace a request timestamp or nonce. |

**Do not treat the request timestamp as the actual time the request was received by the server.** A client with the secret can generate a timestamp slightly in the future within policy limits. An order's `createdAt` record should use a time issued by a trusted backend, not take `X-Timestamp` directly as the business time source.

## 3. Why Must the Timestamp Be Inside the HMAC Data?

If the server checks the timestamp but **does not sign the timestamp**, an intermediary can alter the time value while keeping the signature of the method/URI/body unchanged. Then an old request can have its `X-Timestamp` modified to a new time while the MAC still matches.

**Insecure** example:

```text
canonical = method + "\n" + path + "\n" + SHA256(body)
# X-Timestamp is not signed
```

A replayer can replace the `X-Timestamp` header on a captured request. The server assumes the request was just created because the timestamp is new, even though nobody who knew the secret re-signed the MAC.

**Secure contract**:

```text
HMAC-SHA256-V1
orders-api-prod
POST
/v1/orders?channel=partner
content-type:application/json
x-key-id:partner-a-202611
x-timestamp:2026-11-28T02:00:00Z
x-nonce:Zq8DxKtUokcwPGNj3d_yvQ
sha256:<LOWERCASE_HEX_OF_SHA256_RAW_BODY>
```

Strings inside `<...>` are only **placeholders**, not usable digests. When any character in `x-timestamp:...` changes, the **canonical bytes change** and the HMAC computed over the old string no longer matches.

HMAC must include **both timestamp and nonce together**. The timestamp limits request age, while the nonce prevents **repetition within the valid window itself**. Signing the timestamp while omitting the nonce still allows replaying the exact same request for several minutes.

## 4. Choosing an Unambiguous Timestamp Format

There are multiple ways to represent time: ISO 8601/RFC 3339, Unix epoch seconds, Unix epoch milliseconds, or HTTP-date. There is no single mandatory format across all HMAC APIs; **the client and server must publish the same format**, and then sign the exact bytes of that value.

### 4.1. Lesson V1: UTC to Second Precision

Illustrative convention:

```text
YYYY-MM-DDTHH:mm:ssZ
Example: 2026-11-28T02:00:00Z
```

- Always use **UTC**, uppercase letter `Z`.
- Mandatory two digits for month, day, hour, minute, second; the date must be valid.
- **Disallow** fractional seconds such as `.123Z` in V1.
- Disallow `+00:00` or `+07:00` even though they may describe the **same instant**.
- Do not use region timezone names like `Asia/Ho_Chi_Minh` in the header.
- The parser must reject invalid values; it can parse `Instant` and then **format it back and compare strictly with the input** to reject non-canonical forms.

Two strings describing the same instant:

```text
2026-11-28T02:00:00Z
2026-11-28T09:00:00+07:00
```

If the client signs the first string but the server **replaces the value with the second string before building the canonical request**, the HMAC will differ. Do not confuse "same instant" with "same signed bytes". V1 chooses the first form and rejects the latter rather than auto-normalizing the value.

### 4.2. What if Unix Epoch Is Chosen?

Another protocol might use `X-Timestamp: 1795831200` as **epoch seconds**. For a system using milliseconds, `1795831200000` is a number representing the same instant but with a different unit and length. A unit mismatch can make a request look "tens of thousands of years in the future" or "too old".

If choosing epoch, the contract must specify:

1. **Unit**: seconds or milliseconds?
2. ASCII decimal format without a `+` sign, without leading zeros, or commas/spaces?
3. Are negative values accepted?
4. Width, year range, and overflow handling.
5. **Inclusive/exclusive** window comparison and clock skew policy.

This lesson chooses UTC text to make learning and reading test vectors easier; do not mix epoch into the same signature version.

### 4.3. Which Java Time API Should Be Used?

| API | Purpose | Warning |
| --- | --- | --- |
| `Instant.now(clock)` | Absolute point in time; allows injecting `Clock` for testing. | Requires the server clock to be synchronized. |
| `Instant.parse(text)` | Parses ISO-8601 UTC instant according to Java's profile. | May accept more forms than V1 policy; must also check **canonical form**. |
| `Instant.truncatedTo(ChronoUnit.SECONDS)` | Removes sub-second parts deterministically. | Use before the client sends; must not silently round a signed timestamp on the server. |
| `Clock.fixed(instant, ZoneOffset.UTC)` | Deterministic boundary testing. | Only use in tests; do not hardcode a clock in production. |
| `LocalDateTime.now()` | Calendar time in the configured timezone. | Do **not** use as a signed absolute timestamp when lacking zone/offset. |
| `System.nanoTime()` | Measures relative elapsed duration within one JVM. | **Not** a UTC timestamp to send over the network. |

## 5. Freshness Window: When Is a Request Accepted?

Suppose the server receives a request at `now = 2026-11-28T02:00:30Z` with a **±300 seconds** policy. The V1 rule is:

\[
\mathrm{fresh} \iff
(\mathrm{now}-300\,s \leq \mathrm{timestamp}
\leq \mathrm{now}+300\,s)
\]

That means **both bounds are inclusive** in the example. Reject if the timestamp is **less than** the past bound or **greater than** the future bound.

**Examples at the same server time 02:00:30Z:**

| Signed timestamp | Offset from server | V1 Freshness |
| --- | ---: | --- |
| `2026-11-28T01:55:29Z` | −301 seconds | **Rejected: too old**. |
| `2026-11-28T01:55:30Z` | −300 seconds | **Accepted for age** (exact boundary). |
| `2026-11-28T02:00:00Z` | −30 seconds | **Accepted for age**. |
| `2026-11-28T02:00:30Z` | 0 seconds | **Accepted for age**. |
| `2026-11-28T02:05:30Z` | +300 seconds | **Accepted for age** (exact boundary). |
| `2026-11-28T02:05:31Z` | +301 seconds | **Rejected: too far in the future**. |

**"Accepted for age" does not mean authenticated**: the request still needs an ACTIVE credential, valid HMAC, unused nonce, endpoint policy, and other authentication conditions.

### Why Allow a Slightly Future Timestamp?

Client and server clocks can skew due to configuration, NTP, latency, or time synchronization mechanisms. Allowing a future margin reduces false-negative errors for clients running ahead of the server. However, the wider the window, the longer a valid request can be replayed **if a nonce is missing**. Therefore, the ±5-minute choice is only an example, **not a mandatory recommendation** for every environment.

A policy can use two different widths, for example allowing only 60 seconds ahead while accepting 300 seconds in the past:

```text
now - allowedPast <= timestamp <= now + allowedFuture
```

In that case, the nonce TTL must be calculated based on **allowedPast** and the time the timestamp was signed, not derived from allowedFuture alone.

### Where to Check in the Pipeline?

Timestamp validation has two parts:

- **Format check**: can be performed early at low cost to avoid parsing malformed requests.
- **Freshness decision**: should be performed on the **HMAC-protected timestamp** and trusted server clock; do not claim the nonce before the MAC is valid.

Each server instance needs to use an accurate clock. If a server's clock steps backward or jumps forward suddenly, freshness decisions can change. Time should be synchronized, clock drift monitored, and a fail-closed/alert policy chosen for high-reliability systems.

## 6. Timestamp Alone Is Not Enough to Prevent Replay Within the Window

Consider a request with a valid HMAC:

```text
timestamp = 2026-11-28T02:00:00Z
nonce     = Zq8DxKtUokcwPGNj3d_yvQ
signature = v1=<VALID_MAC>
```

An attacker captures the request and resends it at `02:00:20Z`. The server computes a valid HMAC, and the timestamp is still within ±300 seconds. With only a timestamp, **both attempts** could pass the authentication layer.

**Nonce** solves the remaining part:

1. The client generates a random `nonce` using a **CSPRNG**; each new request uses a new nonce.
2. HMAC signs both `timestamp` and `nonce`, so an attacker cannot change them while keeping the signature.
3. After checking the credential, MAC, and freshness, the server **claims** the key `(audience, keyId, nonce)` using an **atomic** operation.
4. Only if the first claim succeeds does the request produce a successful authentication result.
5. If the key already exists, return a replay error **even though the HMAC signature is still valid**.

```mermaid
sequenceDiagram
    participant C as HMAC Client
    participant V as Gateway/Verifier
    participant N as Shared Nonce Store
    participant B as Backend
    C->>V: Signed request (timestamp T, nonce N)
    V->>V: Credential + canonical HMAC + freshness
    V->>N: Atomic claim (audience,keyId,N), expire at T+window+margin
    N-->>V: Claimed
    V->>B: Authenticated principal; authorization proceeds
    C->>V: Replay exact request with old T and N
    V->>V: Valid HMAC, T still fresh
    V->>N: Atomic claim same key
    N-->>V: Already exists
    V-->>C: Reject replay, do not call backend
```

The nonce store must be **shared across instances**: using a separate `HashSet` per gateway is insufficient. Keys must be bound to the audience/credential, network partitions handled, atomic claims with TTL used, and races between existence check and insert avoided.

### Crucial Detail: Nonce TTL

With a ±300-second window, a request **with a timestamp 300 seconds in the future** can be accepted at the earliest moment:

```text
Signed timestamp:       02:05:30Z
Server first receives:  02:00:30Z    (T - 300 s)
Server still accepts:   02:10:30Z    (T + 300 s)
```

If the nonce store deletes the entry after only **300 seconds from first receipt**, an attacker can replay at `02:05:31Z`, when the timestamp is still valid. The span from the **earliest receipt** to the **latest receipt** is up to **600 seconds**.

Therefore with V1:

```text
nonceExpiresAt = signedTimestamp + 300 seconds + safetyMargin
```

At claim time, ensure `expiresAt` is still in the future, and the store retains the key **at least until that instant**. For systems using relative TTL, compute TTL from `expiresAt - now` and ensure it does not round down to 0 prematurely. Add a safety margin for inter-node skew, store latency, and processing time. If the store is unavailable, endpoints requiring anti-replay must **fail closed**.

This is a **per-credential, per-window** anti-replay rule; it does not replace **business idempotency** for a newly signed request with a different nonce.

## 7. Canonical Request HMAC-SHA256-V1 Containing Timestamp

Illustrative contract for service `orders-api-prod`:

| Component | V1 Rule |
| --- | --- |
| Method | `POST` exact case. |
| Raw request target | Exactly `/v1/orders?channel=partner` in the example. |
| Audience | Fixed line `orders-api-prod` to limit cross-service replay. |
| `Content-Type` | Exactly `application/json`, single occurrence only. |
| `Content-Encoding` | Absent; only accepts uncompressed raw JSON body. |
| `X-Key-Id` | Credential identifier, signed, looks up the matching ACTIVE secret. |
| **`X-Timestamp`** | UTC `YYYY-MM-DDTHH:mm:ssZ`, signed value must remain intact. |
| `X-Nonce` | 16 CSPRNG bytes, unpadded Base64URL; signed, single-use. |
| Body | SHA-256 of raw content bytes, 64 lowercase hex characters. |
| Canonical lines | UTF-8, LF between lines, no trailing LF. |
| Tag | Full 32-byte HMAC-SHA256, standard Base64 with padding and `v1=` prefix. |

Canonical example:

```text
HMAC-SHA256-V1
orders-api-prod
POST
/v1/orders?channel=partner
content-type:application/json
x-key-id:partner-a-202611
x-timestamp:2026-11-28T02:00:00Z
x-nonce:Zq8DxKtUokcwPGNj3d_yvQ
sha256:<LOWERCASE_HEX_OF_SHA256_RAW_BODY>
```

Where `<LOWERCASE_HEX_OF_SHA256_RAW_BODY>` is a placeholder. After filling in the actual digest:

\[
\begin{aligned}
D &= \operatorname{SHA256}(\mathrm{rawBodyBytes}),\\
C &= \operatorname{UTF8}(\mathrm{canonicalString\ containing\ hex}(D)),\\
S &= \texttt{v1=} \Vert \operatorname{Base64}\big(
  \operatorname{HMAC}_{\mathrm{SHA256}}(K,C)\big).
\end{aligned}
\]

The `X-Signature` header **is not included in its own signed data**. The timestamp is signed, whereas the HTTP response `Date`, `createdAt` in JSON, or the server clock **do not** replace the request's `X-Timestamp` value.

### Do Not Auto-Normalize the Timestamp Value After Receipt

If the client signs `2026-11-28T02:00:00Z`, the server must use the **exact format-validated value** when building the canonical request. Do not parse the timestamp and then format it as `2026-11-28T02:00:00.000Z` or convert it to another offset before computing the MAC. V1 rejects other format representations rather than trying to make the signature match.

## 8. Java 17: Verifying Request Time Together with Signature and Nonce

The following example is a self-contained Java 17 program with these parts:

- Test client generates timestamp using `Clock`, truncated down to seconds; nonce from `SecureRandom`.
- Verifier class looks up an ACTIVE credential with matching audience, builds the canonical request, and compares full HMAC-SHA256.
- `parseTimestampStrict` uses `Instant.parse` and then **formats back to canonical form** to reject non-V1 time formats.
- Compares timestamp against server `Clock` with **inclusive ±300-second bounds**.
- In-memory nonce store performs `synchronized` claims with expiry at `timestamp + window + margin`.
- Authentication result returns a principal only when MAC, freshness, and nonce all pass.
- `Clock.fixed` accurately tests past, future, boundary, and replay cases without depending on the machine clock.

**Limitations:** the local nonce store and credential map are for demo purposes only. Production requires a secret manager, distributed atomic nonce store, HTTP adapter, and parser/gateway protections.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;
import java.time.format.DateTimeParseException;
import java.util.Arrays;
import java.util.Base64;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.Map;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class TimestampRequestHmacV1 {
    private static final String VERSION = "HMAC-SHA256-V1";
    private static final String AUDIENCE = "orders-api-prod";
    private static final String TARGET = "/v1/orders?channel=partner";
    private static final String MEDIA_TYPE = "application/json";
    private static final String SIGNATURE_PREFIX = "v1=";
    private static final long WINDOW_SECONDS = 300;
    private static final long NONCE_MARGIN_SECONDS = 30;

    private TimestampRequestHmacV1() {}

    public enum Status {
        AUTHENTICATED, BAD_REQUEST, INVALID_CREDENTIAL,
        INVALID_SIGNATURE, EXPIRED, TOO_EARLY,
        REPLAY, UNAVAILABLE
    }

    public record Result(Status status, String clientId) {
        public static Result rejected(Status status) {
            return new Result(status, null);
        }
        public static Result accepted(String clientId) {
            return new Result(Status.AUTHENTICATED, clientId);
        }
    }

    public record Credential(
            String keyId, String clientId, String audience,
            boolean active, byte[] secret) {
        public Credential {
            secret = secret.clone();
        }
        @Override
        public byte[] secret() {
            return secret.clone();
        }
    }

    public record SignedRequest(
            String method, String rawTarget,
            String contentType, boolean contentEncodingPresent,
            String keyId, String timestamp, String nonce,
            byte[] body, String signature) {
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

    public interface NonceStore {
        boolean claim(String key, Instant expiresAt, Instant now)
                throws StoreUnavailable;
    }

    public static final class StoreUnavailable extends Exception {}

    /** Test store: atomic within one JVM, not for production. */
    public static final class InMemoryNonceStore implements NonceStore {
        private final Map<String, Instant> expiries = new HashMap<>();

        @Override
        public synchronized boolean claim(
                String key, Instant expiresAt, Instant now) {
            if (!expiresAt.isAfter(now)) {
                return false;
            }
            expiries.entrySet().removeIf(
                    e -> !e.getValue().isAfter(now));
            if (expiries.containsKey(key)) {
                return false;
            }
            expiries.put(key, expiresAt);
            return true;
        }
    }

    /** V1 only accepts UTC with seconds, no other offset/fraction. */
    public static Instant parseTimestampStrict(String text) {
        if (text == null || !text.matches(
                "[0-9]{4}-[0-9]{2}-[0-9]{2}T"
                + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z")) {
            throw new IllegalArgumentException("Invalid timestamp format");
        }
        try {
            Instant parsed = Instant.parse(text);
            String normalized = parsed.truncatedTo(
                    ChronoUnit.SECONDS).toString();
            if (!normalized.equals(text)) {
                throw new IllegalArgumentException(
                        "Noncanonical timestamp");
            }
            return parsed;
        } catch (DateTimeParseException ex) {
            throw new IllegalArgumentException(
                    "Invalid timestamp value", ex);
        }
    }

    private static boolean validNonce(String text) {
        if (text == null || text.length() != 22) {
            return false;
        }
        try {
            byte[] bytes = Base64.getUrlDecoder().decode(text);
            return bytes.length == 16
                    && Base64.getUrlEncoder().withoutPadding()
                            .encodeToString(bytes).equals(text);
        } catch (IllegalArgumentException ex) {
            return false;
        }
    }

    private static boolean validShape(SignedRequest r) {
        if (r == null || !"POST".equals(r.method())
                || !TARGET.equals(r.rawTarget())
                || !MEDIA_TYPE.equals(r.contentType())
                || r.contentEncodingPresent()
                || r.keyId() == null
                || !r.keyId().matches("[A-Za-z0-9_-]{1,80}")
                || !validNonce(r.nonce())
                || r.body() == null || r.body().length > 8192) {
            return false;
        }
        try {
            parseTimestampStrict(r.timestamp());
            return true;
        } catch (IllegalArgumentException malformed) {
            return false;
        }
    }

    private static byte[] canonicalBytes(SignedRequest r)
            throws GeneralSecurityException {
        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(r.body()));
        String canonical = String.join("\n",
                VERSION, AUDIENCE, r.method(), r.rawTarget(),
                "content-type:" + r.contentType(),
                "x-key-id:" + r.keyId(),
                "x-timestamp:" + r.timestamp(),
                "x-nonce:" + r.nonce(),
                "sha256:" + bodyHash);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmac(byte[] secret, byte[] message)
            throws GeneralSecurityException {
        // This is an example provisioning policy, not a JCA limit.
        if (secret == null || secret.length < 32) {
            throw new GeneralSecurityException("Invalid credential key");
        }
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(message);
    }

    private static byte[] decodeSignature(String header) {
        if (header == null || header.length() != 47
                || !header.startsWith(SIGNATURE_PREFIX)) {
            return null;
        }
        String b64 = header.substring(SIGNATURE_PREFIX.length());
        if (!b64.matches("[A-Za-z0-9+/]{43}=")) {
            return null;
        }
        try {
            byte[] supplied = Base64.getDecoder().decode(b64);
            return supplied.length == 32
                    && Base64.getEncoder().encodeToString(supplied)
                            .equals(b64)
                    ? supplied : null;
        } catch (IllegalArgumentException ex) {
            return null;
        }
    }

    /** Verification core; HTTP parser/adapter must reject duplicates beforehand. */
    public static Result verify(
            SignedRequest r, Map<String, Credential> registry,
            NonceStore nonceStore, Clock clock) {
        if (!validShape(r)) {
            return Result.rejected(Status.BAD_REQUEST);
        }
        Credential credential = registry.get(r.keyId());
        if (credential == null || !credential.active()
                || !AUDIENCE.equals(credential.audience())
                || !credential.keyId().equals(r.keyId())) {
            return Result.rejected(Status.INVALID_CREDENTIAL);
        }
        byte[] supplied = decodeSignature(r.signature());
        if (supplied == null) {
            return Result.rejected(Status.INVALID_SIGNATURE);
        }

        // MAC before freshness/replay: timestamp value is signed.
        try {
            byte[] expected = hmac(
                    credential.secret(), canonicalBytes(r));
            if (!MessageDigest.isEqual(expected, supplied)) {
                return Result.rejected(Status.INVALID_SIGNATURE);
            }
        } catch (GeneralSecurityException providerFailure) {
            return Result.rejected(Status.UNAVAILABLE);
        }

        Instant now = clock.instant();
        Instant signedTime = parseTimestampStrict(r.timestamp());
        if (signedTime.isBefore(now.minusSeconds(WINDOW_SECONDS))) {
            return Result.rejected(Status.EXPIRED);
        }
        if (signedTime.isAfter(now.plusSeconds(WINDOW_SECONDS))) {
            return Result.rejected(Status.TOO_EARLY);
        }

        Instant expiresAt = signedTime.plusSeconds(
                WINDOW_SECONDS + NONCE_MARGIN_SECONDS);
        String nonceKey = AUDIENCE + ":" + r.keyId() + ":" + r.nonce();
        try {
            if (!nonceStore.claim(nonceKey, expiresAt, now)) {
                return Result.rejected(Status.REPLAY);
            }
        } catch (StoreUnavailable unavailable) {
            return Result.rejected(Status.UNAVAILABLE);
        }
        return Result.accepted(credential.clientId());
    }

    public static SignedRequest signForTest(
            Credential credential, String timestamp,
            String nonce, byte[] body) throws GeneralSecurityException {
        SignedRequest unsigned = new SignedRequest(
                "POST", TARGET, MEDIA_TYPE, false, credential.keyId(),
                timestamp, nonce, body, null);
        if (!validShape(unsigned)) {
            throw new IllegalArgumentException("Invalid outgoing request");
        }
        String signature = SIGNATURE_PREFIX
                + Base64.getEncoder().encodeToString(
                    hmac(credential.secret(), canonicalBytes(unsigned)));
        return new SignedRequest(
                unsigned.method(), unsigned.rawTarget(),
                unsigned.contentType(), false, unsigned.keyId(),
                timestamp, nonce, body, signature);
    }

    public static String freshTimestamp(Clock clock) {
        return clock.instant().truncatedTo(
                ChronoUnit.SECONDS).toString();
    }

    public static String freshNonce(SecureRandom random) {
        byte[] bytes = new byte[16];
        random.nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(bytes);
    }

    private static void expect(Status expected, Result actual) {
        if (actual.status() != expected) {
            throw new AssertionError(
                    "Expected " + expected + ", got " + actual.status());
        }
        if (expected != Status.AUTHENTICATED
                && actual.clientId() != null) {
            throw new AssertionError("Principal leaked on failure");
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] secret = new byte[32]; // Dummy key for test use only.
        Arrays.fill(secret, (byte) 0x59);
        Credential credential = new Credential(
                "partner-a-202611", "partner-a",
                AUDIENCE, true, secret);
        Map<String, Credential> registry =
                Map.of(credential.keyId(), credential);

        Clock fixed = Clock.fixed(
                Instant.parse("2026-11-28T02:00:30Z"), ZoneOffset.UTC);
        SecureRandom random = new SecureRandom();
        byte[] body = "{\"sku\":\"BK-42\",\"quantity\":2}"
                .getBytes(StandardCharsets.UTF_8);

        SignedRequest valid = signForTest(
                credential, "2026-11-28T02:00:00Z",
                freshNonce(random), body);
        InMemoryNonceStore store = new InMemoryNonceStore();
        Result accepted = verify(valid, registry, store, fixed);
        expect(Status.AUTHENTICATED, accepted);
        if (!"partner-a".equals(accepted.clientId())) {
            throw new AssertionError("Wrong authenticated principal");
        }

        // HMAC is still valid, but the nonce has already been claimed.
        expect(Status.REPLAY, verify(valid, registry, store, fixed));

        // Change timestamp while keeping signature -> invalid MAC, not refreshed.
        SignedRequest changedTime = new SignedRequest(
                valid.method(), valid.rawTarget(), valid.contentType(),
                false, valid.keyId(), "2026-11-28T02:00:01Z",
                valid.nonce(), body, valid.signature());
        expect(Status.INVALID_SIGNATURE,
                verify(changedTime, registry,
                        new InMemoryNonceStore(), fixed));

        // Valid MAC, but older than 300 seconds.
        SignedRequest old = signForTest(
                credential, "2026-11-28T01:55:29Z",
                freshNonce(random), body);
        expect(Status.EXPIRED, verify(
                old, registry, new InMemoryNonceStore(), fixed));

        // Valid MAC, but too far in the future (> 300 seconds).
        SignedRequest future = signForTest(
                credential, "2026-11-28T02:05:31Z",
                freshNonce(random), body);
        expect(Status.TOO_EARLY, verify(
                future, registry, new InMemoryNonceStore(), fixed));

        // Inclusive bounds: exact +/- 300 seconds are accepted.
        SignedRequest pastBoundary = signForTest(
                credential, "2026-11-28T01:55:30Z",
                freshNonce(random), body);
        expect(Status.AUTHENTICATED, verify(
                pastBoundary, registry, new InMemoryNonceStore(), fixed));
        SignedRequest futureBoundary = signForTest(
                credential, "2026-11-28T02:05:30Z",
                freshNonce(random), body);
        expect(Status.AUTHENTICATED, verify(
                futureBoundary, registry, new InMemoryNonceStore(), fixed));

        NonceStore brokenStore = (key, expiresAt, now) -> {
            throw new StoreUnavailable();
        };
        SignedRequest fresh = signForTest(
                credential, freshTimestamp(fixed),
                freshNonce(random), body);
        expect(Status.UNAVAILABLE,
                verify(fresh, registry, brokenStore, fixed));

        if (!freshTimestamp(fixed)
                .equals("2026-11-28T02:00:30Z")) {
            throw new AssertionError("Unexpected UTC timestamp");
        }
        System.out.println("Signed timestamp + replay checks passed.");
    }
}
```

### How to Read the Example

- **`freshTimestamp`** produces a UTC string with second precision; the client uses `Clock.systemUTC()` in production and the timestamp must be generated close to send time.
- **`parseTimestampStrict`** accepts the exact V1 format and rejects UTC forms representing the same instant with different representations, such as `+00:00` or fractional seconds. Checking canonical text after parsing avoids silently accepting normalized forms.
- **`Clock.fixed`** makes boundary tests repeatable. Production must never use a fixed clock.
- **`Status.EXPIRED` and `Status.TOO_EARLY`** separate two types of time skew for internal observability. Internet-facing responses can be a generic authentication error to limit information disclosure.
- **`Status.UNAVAILABLE`** indicates a failure preventing verification from completing; it must **not** be treated as authenticated. Return a service error and trigger operational alerts.
- **`Result.clientId`** is non-null only when `AUTHENTICATED`; do not use an unverified `X-Key-Id` as the principal.
- **`InMemoryNonceStore`** is synchronized only within one process. Production must use atomic claim, expiry, and a store shared across multiple nodes.
- **Both timestamp and nonce are signed**, yet having a valid HMAC does not mean permission to execute `POST`; authorization is still performed separately.

**Academic limitation:** The illustrative program only implements the verification core, not production HTTP middleware. It lacks an HTTP parser, duplicate header detection, a real credential registry/secret manager, quota/rate limiting, networking/TLS, auditing, clock health checks, and authorization. Do not run this code directly on a public endpoint.

## 9. Clock Skew: Common Operational Failures

Timestamps are not solely a code issue. When client and server clocks diverge, a brand-new request can be rejected.

### Three Common Skew Patterns

| Scenario | Symptom | Remediation |
| --- | --- | --- |
| Client is 7 minutes ahead of server. | `TOO_EARLY` even though the client just signed it. | Fix UTC time sync on the client; do not blindly widen the entire system to ±15 minutes. |
| Client is 6 minutes behind server. | `EXPIRED`, occurring when many valid requests are rejected. | Synchronize clocks; record controlled metrics on time offset. |
| One gateway's clock is skewed by 2 minutes from another gateway. | Requests with the same timestamp yield inconsistent results across instances. | NTP/chrony, clock skew alerts, inspect cluster time source. |
| Excessive network/queue delay. | Timestamp was fresh when signed, but expired upon reaching the verifier. | Check signing time and queueing; design appropriate deadlines/retries. |
| Server clock jumps backward after receiving a nonce. | An old timestamp may fall back inside the window. | Nonce store must retain full expiry; monitor abnormal clock jumps. |

**Avoid auto-correcting clocks by adopting the client-declared timestamp as server time.** The request timestamp itself is untrusted data controlled by the secret holder within policy bounds. The server needs an independent, trusted time source.

### When to Capture `now`?

A gateway may determine "server receive time" at the start of the security filter or at the verification point after the body is read. Choose a **consistent definition** and use the same `now` value for both the freshness check and calculating expiry during nonce claim. If reading the body stream takes a long time, the timestamp might expire mid-processing; enforce policies for timeouts, body size limits, and published validity timing. Do not call `Instant.now()` multiple times unchecked for the two bounds and create asymmetric boundary behavior.

## 10. Retry, Idempotency, and Re-Signing the Timestamp

A network error does not mean the server **has not processed** the request. With a `POST` creating an order, a timeout can occur **after the server commits** but **before the client receives the response**.

| Scenario | Timestamp/nonce for next attempt | How to avoid duplicate side effects |
| --- | --- | --- |
| Invalid signature because client sent wrong canonical bytes. | Fix the contract, generate a new timestamp + nonce, and re-sign. | Do not try multiple normalizations on the server. |
| Timestamp too old. | Sync clock; generate a new timestamp, new nonce, and new signature. | Check if the previous request was already processed if it is a mutation. |
| Request flagged as replay due to duplicate nonce. | Do not reuse the nonce; a new request must be re-signed. | Inspect nonce generation and idempotency logic. |
| Timeout after sending POST. | On retry, timestamp/nonce/signature are all new. | Use an **idempotency key** or status lookup before retrying. |
| PATCH with `If-Match` and stale ETag. | After `412`, fetch the new version; build a new request and signature. | Do not blindly re-apply changes on top of the new state. |
| Server returns `429`/`503` with `Retry-After`. | Follow backoff schedule to create a new request within the window. | Still requires idempotency for mutations. |

**Distinction:** the nonce must **differ between two HTTP attempts**, whereas `Idempotency-Key` (if supported by the API) must typically **remain the same for the same business intent** across retries. If this header controls deduplication, include it in **signed headers** and bind it to the principal, method, URI, and payload fingerprint per the appropriate versioned contract.

With HTTP clients supporting **automatic redirect or automatic retry**, control them carefully because an old HTTP request object might be replayed with an old timestamp/nonce, or change method/URI after signing. It is best to ensure every intentional resend uses **the same business object but a newly signed HTTP request**, without enabling unobservable retry mechanisms on mutations.

## 11. Key Rotation and Timestamp: Two Independent Verification Axes

During a key transition window, a client may have two valid credentials:

| Key ID | Client | Secret | Status |
| --- | --- | --- | --- |
| `partner-a-202611` | `partner-a` | Secret A | ACTIVE during overlap. |
| `partner-a-202702` | `partner-a` | Independent Secret B | New ACTIVE. |
| `partner-a-202608` | `partner-a` | Revoked | REVOKED. |

**A timestamp does not revive a revoked credential.** The server must verify key ACTIVE/audience/expiry status before accepting the MAC, even if the timestamp is very fresh and the nonce is unused. Conversely, an ACTIVE key and valid signature are still rejected if the timestamp is too old.

For a single signing operation, the client must select a consistent **`(keyId, secret)` pair**. Do not switch `X-Key-Id` to the new ID while still signing with the old secret, or intentionally alter the timestamp of an old signature after rotation. Any modification to a signed header requires recomputing HMAC.

If the key registry's clock affects credential validity intervals, clearly separate **credential validity lifetime** from **HTTP request freshness window**. A credential that is expired at verification time does not automatically become valid just because the client signed the request before expiration, unless the API has a special policy defined and proven secure.

## 12. Proxies/Gateways and Timestamps in Transit

| Intermediary transformation or bug | Consequence | Testing/defense solution |
| --- | --- | --- |
| Proxy adds/modifies `X-Timestamp` after client signs. | MAC mismatch because timestamp is signed. | Keep signed header value intact; verify placement before rewrite. |
| HTTP/1.1 → HTTP/2 converts `X-Timestamp` name to `x-timestamp`. | Same header field per HTTP; should not change MAC. | Lowercase the **name**, not the **value**, in the canonical request. |
| `X-Timestamp` header appears twice with different casing. | Gateway/backend may pick first or last. | Reject duplicates at ingress before merging. |
| Gateway rewrites URI, query, or method. | Different HMAC even when timestamp and secret are valid. | Verify at trusted boundary; ensure consistent canonical target. |
| Proxy parses/re-serializes JSON body. | Different SHA-256(body); different HMAC. | Hash raw content bytes; do not normalize payload outside contract. |
| Each gateway has a different system clock. | Same request may receive `EXPIRED` or `TOO_EARLY` inconsistently. | Monitor NTP/clock, inject `Clock` in tests, enforce clock skew SLOs. |
| Both gateway and backend claim the nonce independently. | Inconsistent replay policy or valid request flagged as replay. | Establish **a single point of ownership** for replay claim or explicit atomic coordination contract. |
| Gateway authenticates and client self-declares `X-Authenticated-Client`. | Impersonation possible if backend trusts external headers. | Strip client headers, pass principal over a trusted channel. |

Do not replace `X-Timestamp` in the gateway and then "recompute HMAC on behalf of the client" using the client's secret. The gateway should only **verify** requests from the client; if a new request must be signed between services, that belongs to a **different credential and trust boundary** with separate audience/keys, not masking rewrites of the original request.

### Distinguishing Clock Errors from Canonicalization Errors

Invalid signature caused by a proxy changing the URI or a signed header: MAC error **before** the freshness step. Conversely, a valid HMAC on a stale timestamp: freshness error, which **cannot be fixed** by changing header capitalization or Base64 encoding. Separating internal cause codes helps accurate debugging, while external responses should avoid leaking secret/registry details.

## 13. Authentication Does Not Replace Authorization

Suppose a request has:

- Correct shared secret for credential `partner-a-202611`.
- Properly signed method, URI, signed headers, and body digest.
- Fresh timestamp and previously unseen nonce.
- Matching full HMAC.

The server can produce a **successful authentication result** for `clientId=partner-a`. That **does not mean** the client is allowed to call `POST /v1/orders` for any tenant or modify a `totalAmount` field.

| Step | Conclusion | Control |
| --- | --- | --- |
| **Authentication** | Request came from a party holding a valid credential, signed data is unmodified, fresh, and not replayed. | Credential registry, HMAC, timestamp, nonce. |
| **Authorization** | Is the principal permitted to invoke this method/resource/tenant/scope? | Roles/scopes, resource ownership, field-level permissions. |
| **Business validation** | Do data and business state permit execution? | Validation, ETag, quotas, transactions. |

An authenticated client that only holds the `orders:read` scope must be denied `POST` order creation, typically with **403 Forbidden** per API policy. Do not turn this case into "invalid HMAC", nor "release" a claimed nonce because downstream authorization or validation failed.

## 14. Handling Time Errors and Secure Observability

| Status | Reason | Handling |
| --- | --- | --- |
| Malformed, non-canonical, or invalid calendar date timestamp | Format error. | Reject request; client fixes format. |
| Invalid MAC despite plausible-looking timestamp | Secret/canonical bytes mismatch. | Debug with non-sensitive test vectors; do not adjust server clock to let it pass. |
| `EXPIRED` after valid MAC | Timestamp too old relative to now. | Sync clocks or fix send pipeline; do not reuse old requests. |
| `TOO_EARLY` after valid MAC | Timestamp too far in the future. | Check client/server instance clocks. |
| `REPLAY` after valid MAC and fresh timestamp | Nonce already claimed. | Reject; new request needs a new nonce and signature. |
| Nonce store/secret manager/JCA provider failure | Unable to complete authentication. | **Fail closed**, service error, operational alert. |
| Valid HMAC + timestamp + nonce, but insufficient permissions | Authorization failure. | Reject at authorization layer; do not call it a time error. |

For custom HMAC APIs, `401 Unauthorized` is a common authentication error code, though using `401` carries HTTP `WWW-Authenticate` challenge rules; design responses according to the specific scheme/contract. Infrastructure failures such as an unavailable nonce store are usually suited to `5xx` errors; do not report "client signed incorrectly" when the verifier could not perform the check.

**Safe logging:** log only request ID, internal error code, policy/window name, server clock source, filtered key ID, and time-skew statistics if needed. Do not log shared secrets, full production signatures, canonical requests containing private data, or sensitive raw bodies. Also avoid exposing metrics that allow outsiders to enumerate which key IDs exist.

## 15. Request Timestamp Test Matrix

| Test case | Expected result |
| --- | --- |
| Valid UTC timestamp `YYYY-MM-DDTHH:mm:ssZ`, valid HMAC and nonce. | Passes timestamp authentication. |
| Timestamp `2026-11-28T09:00:00+07:00` instead of Z form, despite same instant. | V1 rejects format; no auto-normalization. |
| Timestamp with fractional seconds `.000Z`. | V1 rejects format. |
| Invalid calendar date (`2026-02-30T...`). | Rejected by parse/format validation. |
| Leap-second timestamp `...:60Z`. | Rejected if parsed normalization differs from V1 canonical format. |
| Timestamp 301 seconds before past bound. | `EXPIRED`. |
| Timestamp exactly at 300-second past bound. | Fresh for age, still must pass nonce check. |
| Timestamp equals server now. | Fresh for age. |
| Timestamp exactly at 300-second future bound. | Fresh for age, nonce TTL based on signed time. |
| Timestamp 301 seconds in the future. | `TOO_EARLY`. |
| Keep HMAC, modify timestamp by +1 second. | MAC mismatch, does not "refresh" request. |
| New timestamp, but reuse old nonce and signature. | If timestamp changed, invalid MAC; if exact request replayed, nonce replay. |
| Valid signature, fresh timestamp, but nonce already claimed. | `REPLAY`; no second execution. |
| Two gateways claim the same nonce concurrently. | At most one claim succeeds in the shared store. |
| Keep nonce TTL 300 seconds from earliest receipt in ±300 policy. | **Negative test**: too-short TTL can reopen the replay window. |
| Nonce store unavailable. | **Fail closed**; do not produce an authenticated principal. |
| Timestamp still fresh, but key is REVOKED. | Rejected by credential policy. |
| Client signs epoch milliseconds while server parses epoch seconds. | Rejected for invalid format/unit; no guessing. |
| Gateway changes `X-Timestamp` or raw URI after signing. | MAC mismatch. |
| Authenticated, but lacks resource permission. | Rejected by authorization; not a timestamp error. |

Tests should use `Clock.fixed` or a controllably movable mock clock, not `Thread.sleep` to wait 300 seconds. Cross-language test vectors should store **exact timestamp bytes**, canonical UTF-8 bytes, raw hex/Base64 HMAC, server now, offset, nonce key/expiry, and expected status. Clock drift, HTTP/1.1 ↔ HTTP/2 gateways, and nonce store failover can be tested at the integration layer.

## 16. Practice Exercises

### Exercise 1 — Does Signing Only the Timestamp Prevent Replay?

A client sends a valid request with a timestamp in the current minute; an attacker replays it verbatim after 20 seconds, while the server allows a ±300-second window. Is the signature invalid? Is the request blocked?

**Hint:** The MAC is still valid because the data did not change. The timestamp is still fresh; **without a nonce store**, the request could be accepted again. A signed nonce and atomic claim are required.

### Exercise 2 — Keeping the Timestamp Outside the Signature

A client signs method/URI/body but omits `X-Timestamp` from the canonical request. A proxy replaces the old timestamp with the current time. Does HMAC detect it?

**Hint:** No; HMAC only protects the signed data. The timestamp must be signed per an unambiguous contract, and the server builds the canonical request from the received fields.

### Exercise 3 — Nonce TTL Shorter Than the Window

A timestamp of `02:05:30Z` is first received by the server at `02:00:30Z` with a ±5-minute window. What happens if the nonce store deletes the entry at `02:05:30Z`?

**Hint:** The request remains within the window until `02:10:30Z`. Deleting the nonce early creates a replay opportunity. It must be retained until `timestamp + allowedPastWindow + margin`.

### Exercise 4 — Same Instant, Different Signature

A client sends timestamp `2026-11-28T09:00:00+07:00`, while the server canonicalizes it to `2026-11-28T02:00:00Z`. They describe the same instant; is the HMAC guaranteed to match?

**Hint:** No; the text bytes differ. In V1, the client must send exact UTC `Z` with seconds; the server rejects instead of auto-correcting the value.

### Exercise 5 — Client Clock Skewed by 8 Minutes

A client just signed a request, yet the server returns a future timestamp error while key ID and HMAC look right. Should this be fixed by expanding the window to ±30 minutes?

**Hint:** Do not widen the window just to mask clock drift. Check NTP, timezone/UTC, epoch unit, where the timestamp is generated, and latency; choose the window based on real security requirements alongside a nonce store with sufficient TTL.

### Exercise 6 — POST Retry After Timeout

A client sends a POST to create an order; the server commits, but the response is lost. The client re-signs with a new timestamp/nonce and resends. Could a duplicate order be created?

**Hint:** Yes. A new timestamp/nonce allows authenticating a new attempt; **idempotency** must be handled separately. Use a signed Idempotency-Key per the corresponding contract and/or status lookup.

### Exercise 7 — Timestamp and Resource Permissions

A credential has a valid HMAC, fresh timestamp, and new nonce, yet the principal only has read permission on orders. The request is a `PATCH` modifying price. Should the server return an authentication failure or an authorization failure?

**Hint:** Authentication can succeed; **authorization must deny** (typically 403). Do not treat a fresh timestamp as granting edit permission.

## 17. Implementation Checklist and Summary

Before deploying signed timestamps to production:

- [ ] Contract specifies **a single timestamp format**: UTC/epoch, unit, precision, offset, leading zeros, and canonical representation.
- [ ] Timestamp appears exactly once in the security header and is **HMAC-signed**, not taken from another client header to "fix" the request.
- [ ] Verifier has a **trusted server clock**, NTP/chrony sync, skew metrics, and policy for abnormal clocks.
- [ ] Freshness window is explicitly published (allowedPast/allowedFuture, inclusive/exclusive) and tested at boundaries.
- [ ] Canonical string preserves exact timestamp bytes, along with method/raw URI, signed headers, body digest, audience, key ID, and nonce.
- [ ] Full HMAC-SHA256 tag is verified using the secret for the ACTIVE key ID; do not brute-force secrets, algorithms, or URIs.
- [ ] Nonce is generated via CSPRNG, signed, and atomically claimed **after HMAC/freshness and before side effects**.
- [ ] Nonce TTL is computed until **signedTimestamp + allowedPast + margin**, never fixed shorter than the request lifetime.
- [ ] Nonce store is shared across nodes with atomic insert-if-absent; store failures **fail closed**.
- [ ] Gateway does not alter signed timestamp, raw URI, header values, or body after signing; duplicate headers are blocked at ingress.
- [ ] HTTP/1.1–HTTP/2/3, reverse proxies, and retry middleware are tested with clock injection and signed test vectors.
- [ ] Mutation retries always re-sign with a new timestamp/nonce, while using idempotency to avoid duplicate business side effects.
- [ ] Key rotation/revocation and audience are enforced independently of freshness; expired credentials are never accepted simply because the request is recent.
- [ ] Principal is created only after authentication; backend still enforces **authorization by resource, tenant, method, and scope**.
- [ ] Error handling does not leak secrets, full signatures, or registry details; distinguish input errors, HMAC errors, replay, and infrastructure errors.

**Conclusion:** **A request timestamp bounds the validity period of a signed HTTP request, not a complete anti-replay mechanism.** Sign a **canonically formatted** timestamp, check it against the server clock within a clear window, and combine it with an **atomically claimed nonce with sufficient TTL**. Then HMAC protects the request against timestamp tampering, freshness rejects too-old/too-future requests, and the nonce prevents repetition within the valid window. Even after passing all of these steps, a request still requires **authorization and business validation** before causing side effects.