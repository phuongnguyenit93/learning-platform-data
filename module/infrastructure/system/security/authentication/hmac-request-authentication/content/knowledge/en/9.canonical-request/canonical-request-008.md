# Canonical Timestamp in HMAC HTTP Request Authentication

An HMAC-signed HTTP request can be captured and replayed without knowing the **shared secret**. If the server verifies HMAC only over the method, URI, headers, and body, the copy's signature remains valid. A **timestamp** lets the server bound the time window during which a signed request is accepted; placing the timestamp inside the **canonical request** prevents an attacker from altering the sending time while keeping the signature valid.

The **Canonical timestamp** lesson belongs to the **Canonical request** chapter of the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module. The module covers designing HTTP request authentication using HMAC with a shared secret and a canonical request containing method, URI, headers, or body per signing contract. This lesson focuses on **byte-exact timestamp formatting**, clock and validity-window checks, pairing timestamps with nonces against replay, managing key rotation, testing across proxies/gateways, and separating authentication from authorization.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Choose a single time format for a signing contract and explain why textual timestamps must be carefully canonicalized.
2. Build a canonical request containing a timestamp alongside method, raw URI, signed headers, and body digest.
3. Validate timestamps that are valid, too old, or from the future using the **server clock** with an explicit time window.
4. Explain why a timestamp **does not prevent replay on its own** without a shared nonce store and atomic claiming.
5. Write Java 17 code to sign and verify timestamps using `Instant`, `Clock`, and `Mac`, tested with a fixed clock.
6. Identify bugs caused by time zones, seconds vs. milliseconds, duplicate headers, proxy rewrites, key rotation, and retries.

## 2. What Is a Timestamp in HMAC Request Authentication?

A timestamp indicates **when the client generated the signature** or a reference point defined by the signing contract. It is not proof that the request traversed the network at that exact instant: clients may send late, requests may sit in queues, or proxies may hold copies and replay them.

Example:

~~~http
POST /v1/payments?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-42
X-Key-Id: key-2026-11
X-Timestamp: {epoch-seconds}
X-Nonce: {32-lowercase-hex-characters}
X-Content-SHA256: {sha256-body-hex}
X-Signature: {base64-hmac-tag}

{"orderId":"ord-123","amount":50000}
~~~

Values in curly braces are **placeholders**, not literal signatures or timestamps. The actual `X-Timestamp` value is generated when the client signs the request. HMAC protects **that exact timestamp string** when placed inside the canonical request.

| Data | Function | Sufficient alone against replay? |
| --- | --- | --- |
| Signed timestamp | Limits how long the server accepts a request | **No**: an attacker can replay within the active validity window. |
| Signed nonce | Distinguishes individual signed requests | **No** unless the server records already-accepted nonces. |
| Atomic nonce store | Detects reused nonces, even for concurrent requests | Together with signed timestamp/nonce, forms a replay defense when paired with HMAC verification. |
| Idempotency key | Identifies one business operation across retries with new nonces | Must be enforced separately for side-effecting operations. |
| HMAC signature | Proves ability to use the secret and protects signed fields | A valid signature can still be replayed verbatim. |

**Key point:** HMAC prevents a secretless proxy from altering the timestamp while preserving the signature, yet does not stop a proxy from forwarding an identical copy before expiration. Server clock, nonce store, and idempotency must be treated as distinct mechanisms.

## 3. Choosing a Timestamp Format: There Must Be One Unique Representation

Multiple time formats represent the exact same instant:

~~~text
2026-11-28T09:00:00+07:00
2026-11-28T02:00:00Z
1795831200            // Example value: Unix seconds
1795831200000         // Example value: Unix milliseconds
~~~

Both ISO-8601 lines denote the same instant yet have **different bytes**. Seconds and milliseconds differ by a factor of **1,000**. If the client signs one representation while the server builds another, HMAC fails; if the server guesses the unit from string length, misinterpretation risk increases.

This lesson selects an illustrative contract with these rules:

- `X-Timestamp` is an **integer Unix epoch seconds**, representing seconds since **1970-01-01T00:00:00Z**; UTC is the reference, requiring **no** manual timezone offsets.
- Uses **ASCII `0–9` digits only**, no `+` sign, no minus sign, no fractional part, no leading/trailing spaces, no thousands separators, and no leading zeros. A valid timestamp must be a canonical decimal positive integer.
- Define length via **64-bit integer parsing rules** and allowed time range—**do not** assume timestamps are always 10 digits, because epoch-second digit count grows over time.
- The verifier must reject missing, duplicate, or malformed headers; **never** reformat and accept as equivalent.
- The canonical value is the **verbatim format-validated ASCII string** received in the server header, not `toString()` on an arbitrarily parsed date-time object.

| `X-Timestamp` form | Under example contract | Reason |
| --- | --- | --- |
| `1795831200` | Syntactically valid | Digits only, no leading zero; still requires time-window check. |
| `01795831200` | **Rejected** | Leading zero, even though numeric parsing gives the same instant. |
| `1795831200.0` | **Rejected** | Contains fractional part. |
| `+1795831200` | **Rejected** | Contains `+` sign. |
| `1795831200000` | Parses yet typically **outside window** | Milliseconds mistaken for seconds. |
| `2026-11-28T02:00:00Z` | **Rejected** | Contract allows epoch seconds only, not ISO-8601. |
| ` 1795831200 ` | **Rejected** | Extra whitespace outside format. |
| Two `X-Timestamp` headers | **Rejected** | Prevents proxy/backend from choosing different values. |

This is a **custom learning contract**, not a mandatory rule for all HTTP signatures. Another system may pick RFC 3339/ISO-8601 fixed to UTC, or millisecond timestamps, provided it defines normalization, precision, timezone, parser, and **one exact byte encoding**. Never mix this contract with another protocol without explicit agreement.

### 3.1. Generating Epoch Seconds in Java

~~~java
import java.time.Clock;
import java.time.Instant;

String timestamp = Long.toString(Instant.now().getEpochSecond());

// Inject Clock to write deterministic tests:
static String canonicalTimestamp(Clock clock) {
    return Long.toString(clock.instant().getEpochSecond());
}
~~~

`Instant.now().getEpochSecond()` returns seconds in UTC. Never convert `LocalDateTime.now()` to epoch using an arbitrary system timezone, never assemble dates/times manually, and never use `System.currentTimeMillis()` forgetting to divide by 1,000 **when** the contract specifies seconds.

**Operational note:** never take time from an untrusted proxy response and treat it as an authenticated clock source. Clients need system clocks synchronized via trusted timekeeping; the server uses its own clock to check freshness. Use `long` instead of `int` to avoid the 32-bit epoch overflow in 2038.

## 4. How Is the Timestamp Included in the Canonical Request?

Suppose the signing contract protects all of the following fields:

~~~text
HMAC-TIMESTAMP-V1
POST
/v1/payments?currency=VND
audience:payments-api
x-client-id:partner-42
x-key-id:key-2026-11
x-timestamp:<epoch-seconds>
x-nonce:<32-lowercase-hex-characters>
content-type:application/json
x-content-sha256:<64-lowercase-hex-characters>
~~~

**HMAC-TIMESTAMP-V1** is a version marker, not a standard imposed by the JDK or HTTP. This contract joins lines with **LF (byte `0A`)**, with **no trailing LF**. All strings convert to **UTF-8** bytes before computing HMAC-SHA256.

~~~text
bodyHash  = lowerHex(SHA256(bodyBytes))
canonical = JoinWithLF(method, rawTarget, signedHeaders, bodyHash)
signature = Base64(HMAC_SHA256(secretBytes, UTF8(canonical)))
~~~

Protection role of each component:

| Component | Source | Purpose |
| --- | --- | --- |
| Method | Received and executed method | Detects switching POST to DELETE or GET. |
| Raw request target | Raw path + raw query per contract | Detects tampering with endpoint, account ID, or query. |
| Audience | Service configuration handling request | Prevents replaying a signature against an out-of-scope service. |
| Client ID and key ID | Validated headers bound to key store | Selects right client secret and key rotation version. |
| **Timestamp** | **Canonical `X-Timestamp` value from request** | Prevents altering signing time while keeping HMAC tag valid. |
| Nonce | Format-validated header value | Enables server replay detection. |
| Content-Type and body hash | Received header and SHA-256 of received body bytes | Protects body interpretation and payload content. |

Suppose a proxy changes `X-Timestamp: 1795831200` to `X-Timestamp: 1795831300`. Because the verifier builds the canonical request from received headers, the **HMAC differs** and the request is rejected. If the client signed only the body hash while omitting the timestamp from the canonical string, the proxy could shift the timestamp forward to extend request lifetime.

Never "fix" signature mismatches by removing the timestamp from signing, normalizing multiple timestamp formats into one number and probing alternatives, or trusting an `X-Verified: true` proxy header. Those workarounds expand external attack surface.

### 4.1. Signed Timestamp vs. HTTP `Date` Header

The HTTP `Date` header or gateway clock **does not substitute** for a signed `X-Timestamp`. If `Date` is signed, the contract must specify the exact HTTP-date format, normalization, and how hops that rewrite `Date` are handled. In this illustrative contract, `X-Timestamp` is the sole freshness field; never infer freshness from an HMAC-unprotected header.

### 4.2. Byte-Level Details That Still Must Align

- Canonical header name is lowercase `x-timestamp`; value is the canonical decimal string without arbitrary trimming or added spaces.
- The `X-Timestamp` header must appear **at most once**; HTTP header names are case-insensitive, so the protocol must reject two differently cased headers naming the same field.
- Forbid CR/LF inside header values to prevent line-boundary ambiguity.
- Raw path, percent-encoding, query ordering, and body encoding follow their own rules. A properly signed timestamp does not rescue omitting query or body from canonical data.
- `X-Signature` carrying the tag is **not** placed inside the data it signs. For a full 32-byte HMAC-SHA256 tag, standard padded Base64 is 44 characters.

## 5. Checking Time: "Too Old" and "Too Early"

The verifier must enforce a **freshness policy**. An illustrative example uses two asymmetric thresholds:

~~~text
pastWindow   = 300 seconds
futureWindow =  60 seconds

accepted if:
    serverNow - 300 <= signedTimestamp <= serverNow + 60
~~~

Interpretation: a request timestamped at most **5 minutes** behind the server clock or at most **1 minute** ahead passes the time check. These thresholds are **application configuration examples**, not mandatory HMAC defaults.

| Relative to server time T | Freshness outcome |
| --- | --- |
| T − 301 seconds | Rejected: too old |
| T − 300 seconds | Passes time check; still requires HMAC/nonce/authorization |
| T | Passes time check |
| T + 60 seconds | Passes time check |
| T + 61 seconds | Rejected: too far in the future |

Never use a client-supplied clock to determine `serverNow`, because clients are untrusted. The server compares its own observed current time against the signed, format-validated timestamp. If verifier nodes drift relative to one another, one node may accept while another rejects; keep cluster clocks synchronized and monitor skew.

**The wider the window**, the longer a signed request can be replayed without a nonce store. **Too narrow a window** causes valid requests to fail due to network latency or clock skew. Balance the window against real latency, retry setup, gateway hops, clock stability, and operation sensitivity.

### 5.1. Why Not Check HMAC Alone?

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Proxy keeping a copy
    participant V as Verifier
    C->>P: POST + timestamp=T + nonce=N + valid HMAC
    P->>V: Forward request
    V-->>P: Verify HMAC and process
    P->>V: Replay identical request within window
    Note over V: Signature still valid, timestamp not expired
    V-->>P: Only the nonce store blocks the replay
~~~

If the server checks only the timestamp without recording nonces, a copy of the request **still has a valid HMAC** on the second attempt. The timestamp merely bounds the attack window; a signed nonce combined with atomic server claiming detects duplicates.

## 6. Timestamp, Nonce, and Replay State Retention

The nonce should be a **fresh random value** generated per signing, e.g., 16 bytes (128 bits) from `SecureRandom` encoded as 32 lowercase hex characters. Protect both `x-timestamp` and `x-nonce` with the same HMAC.

Reference verifier flow:

~~~mermaid
flowchart TD
    A["Receive request at trusted boundary"] --> B["Validate timestamp/nonce format and signed fields"]
    B --> C{"Timestamp within window?"}
    C -->|No| X["Reject"]
    C -->|Yes| D["Select secret by client ID + key ID"]
    D --> E["Build canonical, hash body, recompute HMAC"]
    E --> F{"HMAC valid?"}
    F -->|No| X
    F -->|Yes| G{"Atomic nonce claim?"}
    G -->|Already exists| X
    G -->|Fresh| H["Authorize + idempotency + business logic"]
~~~

**Always claim the nonce after HMAC verification passes.** Recording nonces from unauthenticated forged requests allows attackers to pre-occupy client nonces or exhaust the replay store. Parsing and freshness checks may precede HMAC to save CPU, yet never trust client identity or trigger side effects before verifying HMAC.

### 6.1. Nonce TTL Must Not Be Chosen Arbitrarily

Under the Section 5 policy, a request with timestamp \(S\) remains non-expired while `serverNow` is less than or equal to \(S + 300\) seconds. If the request first arrives when its timestamp is **60 seconds ahead of the server clock**, it can remain within the window for **roughly 360 more seconds**.

Hence storing the nonce for a fixed **60 seconds from receipt** is insufficient. A safer, verifiable rule is:

~~~text
nonceExpiryEpochSeconds = signedTimestamp + pastWindow + safetyMargin

Example:
pastWindow = 300 seconds
futureWindow = 60 seconds
safetyMargin = 30 seconds

Retain nonce until that timestamp exits the acceptance window
plus an operational policy margin.
~~~

If the store takes a relative TTL from claim time, compute remaining seconds from **serverNow** to `nonceExpiryEpochSeconds`, ensuring positive TTL and atomic writes. If using absolute expiry, align time sources and storage expiry semantics. In distributed systems, Redis insert-if-absent commands with appropriate expiry, or a database unique constraint, support atomic claiming. A per-replica in-memory `HashSet` is **insufficient**.

The nonce store key must bind to the authenticated identity, e.g., `(clientId, nonce)`, and policy must define whether nonces may be reused across key versions. Storing `(clientId, keyId, nonce)` lets a client holding two keys replay the same nonce under another key version; for sensitive transactions, consider namespacing nonces by client across active keys, and **always** use idempotency keys to guard business side effects across newly signed requests.

### 6.2. Timestamp Is Not Idempotency

Suppose a client sends a payment POST, the server debits funds, and the connection drops before the response returns. The client generates a **fresh timestamp and fresh nonce** and re-signs the same operation. Both signatures are valid and both nonces are fresh. A replay detector cannot tell this is a **repeated payment intent** without a business-level mechanism.

Use a client-consistent **idempotency key** for the same business intent, bound inside the canonical request and processed atomically by the server per policy. Timestamp/nonce authenticate **each signed transmission**; idempotency key binds **one business operation**.

## 7. Java 17: Signing Canonical Timestamps and Verifying with `Clock`

The following program simulates client and verifier in **one test process** sharing a `SecureRandom` test secret. It builds an `HttpRequest` to illustrate headers without sending over the network. Production HTTP parsing, key stores, nonce TTL eviction, and authorization sit outside the example.

For testability, the program injects `Clock.fixed` instead of depending on wall-clock time. It verifies a fresh request, catches a replay, and rejects out-of-window timestamps.

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Base64;
import java.util.HexFormat;
import java.util.concurrent.ConcurrentHashMap;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class CanonicalTimestampExample {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final String CLIENT_ID = "partner-42";
    private static final String KEY_ID = "key-2026-11";
    private static final String TARGET = "/v1/payments?currency=VND";
    private static final String CONTENT_TYPE = "application/json";
    private static final long PAST_SECONDS = 300L;
    private static final long FUTURE_SECONDS = 60L;
    private static final long NONCE_MARGIN_SECONDS = 30L;

    record SignedRequest(
        String method, String target, String clientId, String keyId,
        String timestamp, String nonce, String bodyHash,
        String signature, byte[] body
    ) {}

    interface NonceStore {
        boolean claim(String clientId, String nonce, long expiresAtEpochSeconds);
    }

    // Single-JVM demo only: does not evict expired TTLs or share across nodes.
    static final class DemoNonceStore implements NonceStore {
        private final ConcurrentHashMap<String, Long> claims =
            new ConcurrentHashMap<>();

        @Override
        public boolean claim(String clientId, String nonce,
                long expiresAtEpochSeconds) {
            return claims.putIfAbsent(
                clientId + ":" + nonce, expiresAtEpochSeconds
            ) == null;
        }
    }

    static SignedRequest sign(byte[] secret, Clock clientClock)
            throws GeneralSecurityException {
        byte[] body = "{\"orderId\":\"ord-123\",\"amount\":50000}"
            .getBytes(StandardCharsets.UTF_8);
        String timestamp = Long.toString(
            clientClock.instant().getEpochSecond()
        );
        byte[] nonceBytes = new byte[16]; // 128 bits
        RANDOM.nextBytes(nonceBytes);
        String nonce = HexFormat.of().formatHex(nonceBytes);
        String bodyHash = sha256Hex(body);

        String canonical = canonical(
            "POST", TARGET, CLIENT_ID, KEY_ID,
            timestamp, nonce, bodyHash
        );
        String signature = Base64.getEncoder().encodeToString(
            hmac(secret, canonical.getBytes(StandardCharsets.UTF_8))
        );
        return new SignedRequest(
            "POST", TARGET, CLIENT_ID, KEY_ID,
            timestamp, nonce, bodyHash, signature, body
        );
    }

    static String canonical(String method, String target, String clientId,
            String keyId, String timestamp, String nonce, String bodyHash) {
        return String.join("\n",
            "HMAC-TIMESTAMP-V1",
            method,
            target,
            "audience:payments-api",
            "x-client-id:" + clientId,
            "x-key-id:" + keyId,
            "x-timestamp:" + timestamp,
            "x-nonce:" + nonce,
            "content-type:" + CONTENT_TYPE,
            "x-content-sha256:" + bodyHash
        );
    }

    static String sha256Hex(byte[] body)
            throws GeneralSecurityException {
        byte[] digest = MessageDigest.getInstance("SHA-256").digest(body);
        return HexFormat.of().formatHex(digest);
    }

    static byte[] hmac(byte[] secret, byte[] message)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(message);
    }

    static boolean verify(SignedRequest req, byte[] secret,
            Clock serverClock, NonceStore nonceStore)
            throws GeneralSecurityException {
        // Production code must read fields from the actual HTTP request, block
        // duplicate headers/CRLF, validate raw target, Content-Type, and audience.
        if (!"POST".equals(req.method()) || !TARGET.equals(req.target()) ||
            !CLIENT_ID.equals(req.clientId()) ||
            !KEY_ID.equals(req.keyId()) ||
            req.timestamp() == null ||
            !req.timestamp().matches("[1-9][0-9]{0,18}") ||
            req.nonce() == null || !req.nonce().matches("[0-9a-f]{32}") ||
            req.bodyHash() == null ||
            !req.bodyHash().matches("[0-9a-f]{64}") ||
            req.signature() == null || req.body() == null) {
            return false;
        }

        final long signedSeconds;
        try {
            signedSeconds = Long.parseLong(req.timestamp());
        } catch (NumberFormatException invalidOrOverflow) {
            return false;
        }

        long serverNow = serverClock.instant().getEpochSecond();
        if (signedSeconds < serverNow - PAST_SECONDS ||
            signedSeconds > serverNow + FUTURE_SECONDS) {
            return false;
        }

        String computedBodyHash = sha256Hex(req.body());
        if (!computedBodyHash.equals(req.bodyHash())) {
            return false;
        }

        final byte[] suppliedTag;
        try {
            suppliedTag = Base64.getDecoder().decode(req.signature());
        } catch (IllegalArgumentException invalidBase64) {
            return false;
        }
        if (suppliedTag.length != 32 ||
            !Base64.getEncoder().encodeToString(suppliedTag)
                .equals(req.signature())) {
            return false;
        }

        String canonical = canonical(
            req.method(), req.target(), req.clientId(), req.keyId(),
            req.timestamp(), req.nonce(), computedBodyHash
        );
        byte[] expectedTag = hmac(
            secret, canonical.getBytes(StandardCharsets.UTF_8)
        );
        if (!MessageDigest.isEqual(expectedTag, suppliedTag)) {
            return false;
        }

        // In real applications this claim must be an atomic insert-if-absent
        // with TTL shared across replicas.
        long expiresAt = signedSeconds +
            PAST_SECONDS + NONCE_MARGIN_SECONDS;
        return nonceStore.claim(req.clientId(), req.nonce(), expiresAt);
    }

    public static void main(String[] args) throws Exception {
        byte[] sharedSecret = new byte[32]; // Test secret; never use in production.
        RANDOM.nextBytes(sharedSecret);
        Clock fixed = Clock.fixed(
            Instant.parse("2026-11-28T09:00:00Z"), ZoneOffset.UTC
        );
        SignedRequest req = sign(sharedSecret, fixed);

        HttpRequest httpRequest = HttpRequest.newBuilder(
                URI.create("https://api.example.test" + req.target()))
            .header("Content-Type", CONTENT_TYPE)
            .header("X-Client-Id", req.clientId())
            .header("X-Key-Id", req.keyId())
            .header("X-Timestamp", req.timestamp())
            .header("X-Nonce", req.nonce())
            .header("X-Content-SHA256", req.bodyHash())
            .header("X-Signature", req.signature())
            .POST(HttpRequest.BodyPublishers.ofByteArray(req.body()))
            .build();

        DemoNonceStore nonceStore = new DemoNonceStore();
        if (!verify(req, sharedSecret, fixed, nonceStore)) {
            throw new AssertionError("Fresh request must be accepted");
        }
        if (verify(req, sharedSecret, fixed, nonceStore)) {
            throw new AssertionError("Replay with same nonce must be rejected");
        }
        Clock late = Clock.offset(fixed, Duration.ofSeconds(301));
        if (verify(req, sharedSecret, late, new DemoNonceStore())) {
            throw new AssertionError("Too-old timestamp must be rejected");
        }
        SignedRequest future = sign(
            sharedSecret, Clock.offset(fixed, Duration.ofSeconds(61))
        );
        if (verify(future, sharedSecret, fixed, new DemoNonceStore())) {
            throw new AssertionError("Too-far-future timestamp must be rejected");
        }

        System.out.println("PASS: " + httpRequest.method()
            + " / canonical timestamp, freshness, nonce");
    }
}
~~~

**Points to understand before integrating:**

- `Clock` allows deterministic testing on both client and server. In production, inject a synchronized system clock—never `Clock.fixed` for live traffic.
- `Instant.getEpochSecond()` produces Unix seconds, avoiding millisecond and timezone mismatches.
- Regex `[1-9][0-9]{0,18}` blocks leading zeros, signs, and decimals; `Long.parseLong` catches `long` overflow. The **freshness check** then rejects values outside the acceptance window.
- The verifier independently computes `SHA-256(body)`, rebuilds the canonical string, and computes HMAC; `MessageDigest.isEqual` compares **tag bytes**. The full 32-byte HMAC-SHA256 tag is strictly Base64-encoded.
- `DemoNonceStore` uses `putIfAbsent` to simulate atomic claiming within **one JVM**; it neither evicts expired TTLs nor protects across replicas. Production requires a shared store with proper TTL/uniqueness.
- `SignedRequest` is a test object, not a safe HTTP parser. Production code must extract method, raw URI, signed headers, and body from the **actually received request**, never trusting a client-passed object directly. Enforce `Content-Type`, signed-header duplication, CR/LF, body size, and audience at the trust boundary.
- The example builds an `HttpRequest` without network transmission; in real traffic, test through the actual HTTP client, proxy, and gateway to ensure **raw request-target** matches the signed representation.

## 8. Retries, Clock Skew, Proxies, and Key Rotation

### 8.1. Clocks and Latency

Clients should capture timestamps **right before signing and sending**, never holding signed requests in long queues. When a request exceeds the window, the client must **generate a new timestamp, new nonce, and re-sign**. A proxy without the shared secret cannot extend validity by editing only the timestamp.

If the server rejects timestamps as out-of-window, check client/server clocks, network latency, timezones, and seconds vs. milliseconds. Never "widen the window indefinitely" to silence errors, as that enlarges the replay window. Monitor drift against trusted clocks and grant exceptions only under controlled policy.

### 8.2. Proxies/Gateways Can Break Canonical Request Consistency

| Scenario | Risk | Countermeasure |
| --- | --- | --- |
| Gateway adds, removes, or overwrites `X-Timestamp` | Signature fails or timestamp source is swapped | Preserve signed fields; never use gateway-modified timestamp as client-signed data. |
| Two differing `X-Timestamp` headers | Gateway takes first value, backend takes last value | Reject duplicate/non-unique headers at a trusted boundary. |
| Proxy turns raw path `%2F` into `/` or sorts query | Canonical differs or route executes differently | Verify before rewrite at trusted ingress or pass original metadata over authenticated channel. |
| HTTP/1.1 over HTTP/2 | Header names, `Host`/`:authority`, `:path` may re-serialize | Specify canonical fields clearly, test on real stack, reject ambiguous fields. |
| Gateway auto-parses ISO dates or trims timestamp | Client and server sign different bytes | Accept only the published canonical format; never auto-normalize variants. |
| Proxy buffers request for several minutes | Timestamp expires | Reject stale requests; client retries with new timestamp/nonce and HMAC. |
| Gateway trusts external `X-Verified: true` | Bypasses real verification | Strip headers at edge; gateway→backend must authenticate and block direct calls. |

A **signed timestamp** cannot fix an **unsigned component**. If body or query affects business logic yet is left out of the canonical string, a proxy can alter them while timestamp and HMAC still verify. The contract must protect every input used by router and backend.

### 8.3. Key Rotation and Timestamps

Client and server must use the exact **secret corresponding to key ID** for signing and verification. Key ID should sit in the canonical string so a proxy cannot swap key selection without breaking the signature. During rotation, the verifier may accept both old and new keys per validity-period policy. **A timestamp does not extend a revoked key's validity**: a fresh-timestamped signature using a revoked key must still be rejected.

A request signed before key expiration yet arriving **after** expiration needs an explicit rule (e.g., key must still be authorized at server verification time, with a controlled grace period). Never arbitrarily accept an old key just because the client declared a timestamp "in the past." Rotation and revocation are governed by **server policy**.

### 8.4. Authentication Differs from Authorization

HMAC and timestamp assure the verifier that signed fields are unmodified, originated from a party able to use the secret, and remain within the time window. They **do not authorize** the client to access arbitrary accounts, tenants, or endpoints. After authentication, the backend must check **authorization** by client identity, scope, action, and resource before running business logic.

## 9. Canonical Timestamp Test Matrix

Build a test signer and verifier sharing a dedicated test secret. Inject a simulated clock to test exact boundaries rather than relying on wall time. Each independent case uses a fresh nonce; replay cases **intentionally reuse the same nonce**.

| Test case | Input / action | Expected outcome |
| --- | --- | --- |
| Valid timestamp | Canonical Unix seconds equal to server clock | Passes freshness check; still needs HMAC, nonce, and permissions. |
| Past boundary | Signed timestamp = T − 300 seconds | Accepted **under example configuration**. |
| Too old | Signed timestamp = T − 301 seconds | Rejected. |
| Future boundary | Signed timestamp = T + 60 seconds | Accepted **under example configuration**. |
| Too far in future | Signed timestamp = T + 61 seconds | Rejected. |
| Seconds vs. milliseconds | Send `System.currentTimeMillis()` in seconds field | Rejected as out-of-window; never auto-divide by 1,000 on server. |
| ISO date instead of epoch seconds | `2026-11-28T09:00:00+07:00` | Rejected for contract format violation. |
| Leading zero, spaces, sign, or decimal | `01795831200`, `+1795831200`, `1795831200.0` | Format rejected; never normalize and verify. |
| Timestamp overflowing `long` | Extremely long digit string | Rejected during format/parse checks without crashing. |
| Timestamp altered post-signing | Change `X-Timestamp`, keep old tag | HMAC fails, rejected. |
| Duplicate headers | Two `X-Timestamp` values with different header-name casing | Ambiguous request rejected before verification. |
| Sequential replay | Resend identical request and nonce within window | Second attempt rejected for claimed nonce. |
| Concurrent replay | Same request hits two replicas simultaneously | At most one atomic claim succeeds. |
| Short nonce TTL | Nonce expires while timestamp remains valid | Test exposes gap; TTL must cover full acceptance window. |
| Client clock drift | Client clock slower or faster than threshold | Safely rejected with error categorization, drift monitoring, and time sync. |
| Retry after lost response | Client re-signs with fresh timestamp/nonce and same idempotency key | HMAC valid; business layer executes transaction only once. |
| Revoked key | Valid timestamp yet revoked key ID | Rejected per key policy. |
| Proxy rewrite | Gateway modifies signed query, path, or Content-Type | Never ignore signature mismatch; verify at proper boundary. |
| Valid signature, missing permission | Client calls another tenant's resource | Authentication PASS, authorization DENY. |

### Self-Check Questions

1. Why can `X-Timestamp: 01795831200` denote the same second as `1795831200` yet be rejected under the sample signing contract?
2. Why must the verifier use the **server clock** instead of trusting client-provided time to judge freshness?
3. Is a 5-minute timestamp sufficient to block a proxy replaying the exact request twice within 10 seconds? What else is needed?
4. When allowing timestamps 60 seconds ahead and up to 300 seconds behind the server, why is a 60-second nonce TTL insufficient?
5. When a client retries a payment POST with a new nonce, why is an idempotency key still required?
6. Can the server modify the timestamp while keeping the old signature so the request passes the time check? Why?
7. If a client validly signs a DELETE request for another tenant, may it execute? Which check decides?

## 10. Implementation Checklist

- [ ] Signing contract specifies **exactly one** timestamp format, unit (seconds/milliseconds), charset, and canonical placement.
- [ ] Timestamp is inside the **HMAC-protected data** alongside method, raw URI, signed headers, and required body bytes/hash.
- [ ] Parser rejects whitespace, signs, leading zeros, decimals, oversized strings, overflow, and duplicate timestamp headers per policy.
- [ ] Client uses UTC/Unix time in the exact unit, generates timestamps close to signing/sending, and syncs clocks reliably.
- [ ] Server uses the **server clock** and checks both **past** and **future** bounds per published limits.
- [ ] Both timestamp and nonce are signed; nonces have sufficient randomness; server claims nonces only after HMAC passes.
- [ ] Nonce store is shared across replicas with atomic insert-if-absent and expiry covering **past the end of the timestamp window** plus safety margin.
- [ ] Retries of side-effecting operations use a **signed idempotency key** and business deduplication.
- [ ] Key ID is signed; key rotation/revocation is server-controlled; a fresh timestamp never rescues a revoked key.
- [ ] Proxies/gateways do not alter signed data; verification runs at a trusted boundary and strips forged forwarded/verified headers.
- [ ] HTTPS, rate limiting, clock-skew monitoring, and authorization are implemented separately; never confuse timestamp/HMAC with authorization.

**Takeaway:** A **canonical timestamp** must be a time value with a **unique byte format, signed by HMAC, and checked by the verifier against the server clock**. It limits request lifetime, yet only an **atomic nonce store** catches replays of unexpired requests, and **idempotency** prevents duplicate side effects on retries. Key rotation, proxies/gateways, and authorization require independent policies aligned with the signing contract.
