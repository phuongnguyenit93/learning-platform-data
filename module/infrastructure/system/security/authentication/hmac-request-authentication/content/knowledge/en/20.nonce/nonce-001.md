# What is a Nonce? Preventing Replay of HMAC-Signed HTTP Requests

An HTTP request with a **valid HMAC-SHA256** does not mean it was sent only **once**. If someone captures the entire request—including method, URL, headers, body, and signature—and resends it before the signature expires, the server's HMAC computation can still produce a matching result. To limit that risk, authentication protocols typically pair a **timestamp** with a **nonce**.

**Nonce** stands for *number used once*: a value designed **not to be reused within a defined scope**. In HMAC request authentication, the client sends a fresh nonce with each request, **includes the nonce in the canonical request to be signed**, and the server records accepted nonces via an **atomic** operation. When the server sees the same nonce again within the anti-replay scope, it rejects the request even if the MAC is still valid.

The lesson **What is a Nonce** belongs to the **Nonce** chapter in the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. This module teaches how to design HTTP authentication using **HMAC with a shared secret** and a **canonical request** binding the method, URI, signed headers, or body; verify signatures; prevent replay with timestamps/nonces; manage key rotation; test proxies/gateways; and **separate authentication from authorization**. The focus of this lesson is understanding nonces accurately at the protocol level, generating and storing nonces safely, and integrating them into a real HTTP verifier.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **what a nonce is**, and why a valid HMAC and a fresh timestamp alone do not prevent replay within the window.
2. Distinguish **nonce**, timestamp, idempotency key, session identifier, CSRF token, salt, and AEAD IV/nonce.
3. Generate client nonces using a **CSPRNG**, choose a uniqueness scope and unambiguous encoding, and understand collision probability when using 128-bit random nonces.
4. Include `X-Nonce` in the **signed canonical request** alongside method, raw URI, body digest, key ID, timestamp, and audience.
5. Design **atomic claim-if-absent**, key namespacing, nonce retention TTL, and a **fail-closed** policy when the store errors.
6. Write a Java 17 demo that generates nonces, signs with HMAC-SHA256, verifies requests, detects replay, and tests bad MAC, expired timestamp, and nonce store unavailability.
7. Define boundaries with retries, key rotation, proxies/gateways, authorization, and business idempotency.

## 2. What is a Nonce and What Problem Does It Solve?

In the context of request authentication, a nonce is a **value that distinguishes a request attempt**. It is neither a secret nor a signature. An API may require clients to send:

```http
POST /v1/orders?channel=partner HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-202611
X-Timestamp: 2026-11-28T02:00:00Z
X-Nonce: Zq8DxKtUokcwPGNj3d_yvQ
X-Signature: v1=<BASE64_HMAC_SHA256>

{"sku":"BK-42","quantity":2}
```

In this example, `Zq8DxKtUokcwPGNj3d_yvQ` is an **unpadded Base64URL string representing 16 bytes**. It is only a format example, not a value to hardcode or reuse in a real system.

A nonce has three core requirements:

- **Unique within the anti-replay scope:** within the same credential/audience, an already-accepted nonce must not be reused while the original request is still valid in time.
- **Cannot be modified while preserving the signature:** the nonce value must be inside the **HMAC-protected canonical bytes**; the server reconstructs the signing string from the received headers.
- **Stateful reuse tracking:** the server must record the first acceptance in a **shared store with atomic operations**. Having the client claim the nonce is "fresh" is not enough.

In many protocols, a nonce can be a monotonic counter or a server-issued challenge. **The example contract in this lesson chooses a 128-bit random nonce** generated on the client by a CSPRNG; this is one concrete design, not the sole definition of a nonce.

### Replay attack even when HMAC is not broken

```mermaid
sequenceDiagram
    participant C as Legitimate Client
    participant A as Request Replayer
    participant V as HMAC Verifier
    participant N as Shared Nonce Store
    participant B as Backend
    C->>V: POST + timestamp T + nonce N + signature S
    V->>V: Verify HMAC and timestamp
    V->>N: Atomic claim (keyId, N)
    N-->>V: Claimed
    V->>B: Proceed only after authentication
    A->>V: Replay exact POST + T + N + S
    V->>V: MAC still valid, T still in window
    V->>N: Atomic claim same (keyId, N)
    N-->>V: Already exists
    V-->>A: Reject replay; do not re-execute
```

Here, the attacker **does not need to know the shared secret** to copy the exact signed request. A nonce does not prove knowledge of the secret; **HMAC proves possession of the secret and integrity of the signed fields**, while the nonce store guarantees **at-most-once acceptance within the anti-replay scope**.

**Very important limitation:** if an attacker intercepts the request before the server sees it and submits it first, the attacker can cause the first submission to be processed or cause the legitimate client's request to be rejected. A nonce by itself does not guarantee who arrives first, does not guarantee exactly-once delivery, and does not replace TLS, channel protection, or idempotency.

## 3. Comparing Nonces with Easily Confused Concepts

| Concept | Characteristics | What Does It Solve? | Does It Replace Request Nonce in HMAC Auth? |
| --- | --- | --- | --- |
| **Request nonce** | Fresh value per attempt, signed and claimed once. | Blocks replaying the **same nonce** within policy scope. | This is the primary mechanism of this lesson. |
| **Request timestamp** | Client-asserted time, signed and checked against server clock. | Limits request **age**. | **No**: replay within the window still has a valid MAC. |
| **Idempotency key** | Same value for the **same business intent** across retries. | Prevents re-executing side effects such as creating two orders. | **No**: typically must stay unchanged across retries, opposite of a nonce. |
| **Session ID** | Reference to a session/identity. | Manages session state. | Not single-use per request. |
| **CSRF token** | Token protecting actions in a browser/cookie context. | Mitigates cross-site request forgery. | Does not inherently prevent replay in machine-to-machine HMAC. |
| **Salt** | Data that differentiates input to a primitive such as password hashing. | Prevents identical values from sharing the same representation/hash. | Not a store marking used requests. |
| **AEAD IV/nonce** | Input value for authenticated encryption (AES-GCM, ChaCha20-Poly1305). | Ensures security of the **encryption operation** per algorithm requirements. | Different context; **reusing an AEAD IV/nonce can break encryption security**—do not confuse with a request nonce. |
| **Server challenge** | Value issued by the server that the client uses when signing a response. | Proves freshness in a challenge-response protocol. | An alternative approach, but requires a round-trip and challenge management. |

**Rule of thumb:** a nonce changes per **submission attempt**, an idempotency key stays constant per **business intent**, and a timestamp reflects **request creation time**. All three can appear on the same request and require an explicit signing contract.

### Does a nonce need to be kept secret?

**No.** The nonce resides in an HTTP header and may be visible to clients, servers, and logs. It is not a shared secret and is not used to look up permissions. The critical properties under the V1 design are that it is **unpredictable before generation, extremely unlikely to collide, and never accepted repeatedly**. Keeping the nonce non-secret **does not** mean letting the client assert an old value: the server must still check the store.

## 4. Generating Nonces Safely: Length, Entropy, and Representation

For clients authorized to issue many requests, a straightforward approach is generating **16 random bytes using a CSPRNG** (`SecureRandom` in Java), then encoding them as **unpadded Base64URL**:

```text
16 random bytes = 128 bits
Base64URL unpadded length = 22 ASCII characters
Example: Zq8DxKtUokcwPGNj3d_yvQ
```

This is the length and encoding **under the illustrative V1 contract**. Another system may use 96 bits, 192 bits, or a counter with strict synchronization. Do not pick length by gut feeling; consider request volume, number of credentials, risk tolerance, and operational policy.

### Collision probability with 128-bit random nonces

Assume nonces are truly uniform and independent across the space of `2^128` values. When generating `n` nonces within the **same scope**, for `n` small compared to `2^64`, the probability of at least one duplicate pair is approximated by the birthday problem:

\[
P(\text{collision}) \approx \frac{n(n-1)}{2^{129}}.
\]

For example, with **one billion** independent random nonces (`n=10^9`), the collision probability is approximately **1.5 × 10⁻²¹**. That is a tiny probability when the generator is sound; however, **never use that probability as an excuse to omit the nonce store**. The nonce store blocks **intentional replay**, not merely accidental collisions.

If a client derives nonces from `System.currentTimeMillis()`, a local counter that resets, or `new Random()`, unpredictability and cross-instance independence are not guaranteed. In particular, multiple processes starting together can share the same seed/time and produce duplicate nonces. Use a CSPRNG or a distributed, synchronized counter mechanism by explicit design.

### Java 17: generating and validating format

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class NonceGenerator {
    private static final SecureRandom RANDOM = new SecureRandom();

    public static String nextNonce() {
        byte[] nonce = new byte[16];
        RANDOM.nextBytes(nonce);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(nonce);
    }

    public static boolean validNonce(String text) {
        if (text == null || text.length() != 22) {
            return false;
        }
        try {
            byte[] decoded = Base64.getUrlDecoder().decode(text);
            return decoded.length == 16
                    && Base64.getUrlEncoder().withoutPadding()
                            .encodeToString(decoded).equals(text);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
    }
}
```

`validNonce` checks the **canonical Base64URL format of 16 bytes**; it does **not** verify whether the string was actually generated from a secure random source or whether it has already been used. On the receiving side, entropy cannot be inferred just by inspecting the string; the server needs **uniqueness claiming**, credential issuance policies, and client quality monitoring.

**Do not mix the nonce's Base64URL with the signature's Base64.** In V1, the nonce uses unpadded Base64URL (22 characters), whereas the full 32-byte HMAC-SHA256 tag is sent in **standard padded Base64** (44 characters). The two fields have separate encoding contracts.

## 5. Why Must the Nonce Be Included in the Canonical Request?

Suppose the client signs:

```text
HMAC(method, URI, bodyDigest)
```

while the server reads `X-Nonce` and updates the nonce store **outside the signed data**. An intermediary could swap nonce `N1` for `N2` while keeping the signature intact. That old request with a valid signature could then be replayed with a fresh nonce until the timestamp expires, defeating the purpose of the nonce.

**The right way:** sign the exact **sent nonce value** together with the timestamp and other request components.

Illustrative `HMAC-SHA256-V1` contract for endpoint `POST /v1/orders?channel=partner`:

| Component | V1 Rule |
| --- | --- |
| Algorithm | HMAC-SHA256 full 32-byte tag (`HmacSHA256`). |
| Audience | Fixed line `orders-api-prod`; verify matching service/environment. |
| Method | Exactly `POST`, no case alteration. |
| Raw request target | `/v1/orders?channel=partner`, preserving query per contract. |
| Content-Type | Exactly `application/json`, single occurrence, canonical lowercase header name. |
| Content-Encoding | **Absent** in V1 (no gzip/body transform). |
| Key ID | `x-key-id:partner-a-202611` used to look up the exact ACTIVE credential. |
| Timestamp | `x-timestamp:2026-11-28T02:00:00Z`, UTC with seconds, signed. |
| **Nonce** | `x-nonce:Zq8DxKtUokcwPGNj3d_yvQ`, 128-bit Base64URL, signed. |
| Body | `sha256:...`, lowercase hex of SHA-256 over raw content bytes. |
| Canonical encoding | UTF-8, lines separated by LF (`\n`), no trailing LF. |
| Signature header | `X-Signature: v1=<standard padded Base64 of 32-byte HMAC>`. |

Canonical string:

```text
HMAC-SHA256-V1
orders-api-prod
POST
/v1/orders?channel=partner
content-type:application/json
x-key-id:partner-a-202611
x-timestamp:2026-11-28T02:00:00Z
x-nonce:Zq8DxKtUokcwPGNj3d_yvQ
sha256:<LOWERCASE_HEX_SHA256_RAW_BODY>
```

`<...>` is a **placeholder**, not an actual digest or signature. Signing definition:

\[
\begin{aligned}
d &= \operatorname{SHA256}(\mathrm{rawBodyBytes}),\\
C &= \operatorname{UTF8}(\mathrm{canonicalRequest\ containing\ hex}(d)),\\
t &= \operatorname{HMAC}_{\mathrm{SHA256}}(K,C),\\
S &= \texttt{v1=} \parallel \operatorname{Base64}_{\mathrm{standard,padded}}(t).
\end{aligned}
\]

The receiver must **construct** `C` itself from the actual received HTTP request. Never take a client-supplied `X-Canonical-Request` or `X-Original-URI` and treat it as trusted canonical data. Modifying **nonce**, timestamp, method, target, signed header value, or body bytes while keeping the old signature must be rejected because the MAC will no longer match.

### Is a valid MAC alone enough to claim a nonce?

Yes, in the sense that **policy checks around the MAC are still required**. A request with a valid signature whose timestamp has expired must be rejected. A request with a valid signature and fresh timestamp whose nonce was already used must also be rejected. A request with a valid signature, fresh timestamp, and new nonce whose key has been revoked or has the wrong audience must not be authenticated.

## 6. Safe Nonce Verification Flow and Step Ordering

```mermaid
flowchart TD
    A["Ingress receives request"] --> B{"Valid HTTP framing, header uniqueness, body/route policy?"}
    B -->|No| R["Rejected; no side effects"]
    B -->|Yes| C["Lookup keyId → matching ACTIVE credential and audience"]
    C --> D["Construct canonical request from method/URI/headers/body"]
    D --> E{"Full HMAC-SHA256 matches?"}
    E -->|No| R
    E -->|Yes| F{"Signed timestamp within window?"}
    F -->|No| R
    F -->|Yes| G["Atomic claim (audience,keyId,nonce) in shared store"]
    G --> H{"Claim result?"}
    H -->|Already exists| R
    H -->|Store error| U["Unavailable: fail closed"]
    H -->|Claim succeeded| I["Authenticated principal from registry"]
    I --> J["Resource/tenant/scope authorization"]
    J --> K["Business handler/transaction"]
```

Decision rationale at each step:

1. **HTTP ingress** enforces size limits, blocks duplicate security headers (including case variants), request smuggling, and path ambiguity; extracts exact body bytes and a trusted target.
2. **Credential lookup** selects **one** shared secret by the client-asserted key ID. A key ID is not yet a principal before the MAC matches.
3. **Canonicalization** binds the nonce to the timestamp and the entire request; verifies the full HMAC tag after strict Base64 decoding.
4. **Freshness check** compares the signed timestamp against the server's `now`, e.g., a ±300-second window.
5. **Atomic nonce claim** marks `(audience,keyId,nonce)` as unused within the contract scope. This step must occur **after a valid MAC** so outsiders without the secret cannot pre-claim nonces.
6. **Result** becomes `Authenticated` only if the nonce is new and claimed successfully. **Replay** is rejected; **store outage** is unavailable and must fail closed.
7. **Authorization** then checks whether the principal has permission on the method, tenant/resource, and fields. A nonce does not grant permissions.

**Never perform business operations before the nonce claim.** If the backend already wrote to the DB or emitted an event before the verifier detects a replay, anti-replay control arrived too late.

### When is a nonce considered "used"?

In this model, a nonce is considered used **when verification passes MAC/freshness and the store claim succeeds**, not when the request returns HTTP 2xx. If authorization later returns `403` or business validation returns `422`, the nonce **is still consumed**. Do not "refund the nonce" to resend the same signature, as doing so can open replay and race conditions. To fix a request, the client generates a new timestamp/nonce and re-signs.

## 7. Choosing Nonce Key Scope and Preventing Cross-Credential Collisions

The nonce store must know **which scope a nonce value belongs to**. A common design when key IDs are never reused:

```text
replay:v1:<audience>:<keyId>:<nonce>
```

Example:

```text
replay:v1:orders-api-prod:partner-a-202611:Zq8DxKtUokcwPGNj3d_yvQ
```

| Component | Role |
| --- | --- |
| `replay:v1` | Namespace for the anti-replay mechanism and storage version. |
| `audience` | Separates services/environments, preventing accidental nonce reuse across applications. |
| `keyId` | Separates credentials; must tie to the registry and never reuse IDs against policy. |
| `nonce` | Single-use client-generated value, already signed. |

**Do not include timestamp in the replay key in V1.** If the key were `(keyId,timestamp,nonce)`, a client could sign a **new request with a different timestamp and the same nonce**; the store would treat them as two different keys and bypass the "nonces are not reused within a credential" policy. A different timestamp producing a different signature is normal, yet **the nonce must still be fresh per attempt**.

Some applications choose to scope nonces by **client principal** instead of key ID to block reuse during rotation. That must be explicitly specified, since two ACTIVE credentials of the same client can coexist; scoping by client ID reduces overlap across keys A/B while increasing synchronization requirements across credentials. What matters is that **client and server share the same understanding**, the registry accurately identifies the principal, and the nonce store enforces a durable key namespace.

### How does credential rotation affect the replay key?

During rotation, `partner-a-202611` and `partner-a-202702` may both be ACTIVE. The same raw nonce sent under two different key IDs can produce two replay keys under a per-key policy. HMAC must still verify under **each key's corresponding secret**. If the threat model requires preventing reuse across keys of the same client, scope by authenticated `clientId`/audience instead of `keyId` or add business-level constraints. Never assume a per-key nonce store prevents all business duplication across rotation.

## 8. Nonce Store: Claim-if-Absent Must Be Atomic

A common broken design:

```java
// UNSAFE when multiple threads/nodes process concurrently:
if (!store.contains(nonceKey)) {
    store.put(nonceKey, expiresAt);
    processBusinessRequest(); // Two nodes can run simultaneously.
}
```

Two verifiers can **simultaneously** observe that the key does not exist and both execute business logic. This is a *check-then-act race*, not an HMAC flaw.

### Production approach with Redis (architectural)

Once a request passes MAC and freshness, the application can use a single Redis operation **`SET key value NX PX ttlMillis`** so only one caller wins:

```text
SET replay:v1:orders-api-prod:partner-a-202611:<nonce>
    used NX PX <milliseconds-until-safe-expiry>
```

The syntax above is wrapped across lines for readability, not a literal Redis CLI command to paste verbatim. Semantics:

- **`NX`**: write only if the key does not already exist.
- **`PX`**: set expiration time in milliseconds.
- Returns success: nonce is claimed; the request may proceed to authorization.
- Key already exists: replay; reject.
- Network/Redis error or indeterminate outcome: **fail closed**; do not infer the nonce must be fresh.

Be careful with eviction, failover, consistency, and persistence: a key acknowledged as stored that is lost before the request expires can reopen a replay window. Depending on security requirements, use a **database unique constraint**, Redis with appropriate persistence/replication configuration, or a stronger state store. Never pick a store that can silently evict nonces under memory pressure while still claiming at-most-once guarantees.

### SQL unique constraint as an alternative

For example, a table with a unique key on `(audience, key_id, nonce)` and expiry:

```sql
CREATE TABLE accepted_request_nonces (
    audience       VARCHAR(100) NOT NULL,
    key_id         VARCHAR(100) NOT NULL,
    nonce          VARCHAR(128) NOT NULL,
    expires_at     TIMESTAMP NOT NULL,
    PRIMARY KEY (audience, key_id, nonce)
);
```

Only **one INSERT** per key succeeds; duplicate inserts are rejected by the unique constraint. Cleanup of expired entries must be designed safely: do not delete entries before the timestamp can no longer fall inside the window. At high throughput, evaluate storage cost, partitioning, and batch cleanup. This is a conceptual model, not a complete production schema for every DB.

## 9. Nonce TTL Must Outlast the Replayable Window

A critical question: **how long must the nonce store remember a value?** Do not pick a 5-minute TTL just because the timestamp window is "±5 minutes".

Suppose the verifier allows:

\[
\mathrm{now}-P \leq \mathrm{signedTimestamp}
\leq \mathrm{now}+F
\]

With `P` = allowedPast = 300 seconds and `F` = allowedFuture = 300 seconds. A request with timestamp `T` can be accepted from `T-F` through `T+P` (ignoring other checks). Therefore, **after claiming the nonce**, it must be retained at least until:

\[
\mathrm{expiresAt}=T+P+\mathrm{safetyMargin}.
\]

### Concrete clock-time example

```text
Signed timestamp T:          2026-11-28T02:05:30Z
Earliest server acceptance:  2026-11-28T02:00:30Z  (T - 300s)
Latest server acceptance:    2026-11-28T02:10:30Z  (T + 300s)
Nonce must persist at least: beyond 02:10:30Z (+ margin)
```

The span from earliest acceptance to expiration is **600 seconds**, before adding any safety margin. If the nonce store sets a TTL of **300 seconds from first receipt**, the key could be deleted at `02:05:30Z` while the request remains fresh for another 300 seconds—giving an attacker an opportunity to replay it.

**Calculation at claim time:**

```text
expiry = signedTimestamp + allowedPast + safetyMargin
ttl    = expiry - serverNow
```

For Redis `PX`, convert this duration to milliseconds with proper overflow and rounding handling. The TTL must be **positive** at claim time; if the timestamp is outside the freshness window, it would already have been rejected earlier. If high security is required or infrastructure has clock skew/replication delay, add a conservative margin and monitor actual TTLs.

### Why isn't TTL derived from the nonce?

By V1 definition, a nonce is a random string carrying no time information. Do not parse timestamps out of a nonce, and do not assume nonces are sequential or carry a date/time prefix. **Timestamp and nonce are two separate fields**, both signed by HMAC, serving distinct roles.

## 10. Java 17: Self-Contained Demo from Nonce Generation to Replay Rejection

The following example uses pure **Java 17** JDK with no frameworks. It illustrates one specific `HMAC-SHA256-V1` contract:

- Endpoint `POST /v1/orders?channel=partner`, raw UTF-8 JSON body; exact Content-Type `application/json`.
- **16-byte** random nonce from `SecureRandom`, unpadded Base64URL (**22 characters**).
- Canonical UTC timestamp with seconds, signed and checked within **±300 seconds** using `Clock`.
- **32-byte** HMAC-SHA256 MAC and signature `v1=` + standard padded Base64 (47 characters including prefix).
- `NonceStore.claimIfAbsent` uses `synchronized` in a **single-JVM demo**; production requires a shared store with atomic insert.
- An `AUTHENTICATED` outcome is returned only after MAC, freshness, and nonce claim all succeed.

**Note:** This class teaches nonce/replay concepts and is not a production HTTP security filter. Concerns such as duplicate HTTP headers, framing parsing, gateway request-target handling, distributed key registries/secret managers, and authorization still need integration at their respective layers.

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
import java.util.Set;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class NonceHmacV1Demo {
    private static final String VERSION = "HMAC-SHA256-V1";
    private static final String AUDIENCE = "orders-api-prod";
    private static final String TARGET = "/v1/orders?channel=partner";
    private static final String TYPE = "application/json";
    private static final String PREFIX = "v1=";
    private static final long PAST_WINDOW_SECONDS = 300;
    private static final long FUTURE_WINDOW_SECONDS = 300;
    private static final long SAFETY_MARGIN_SECONDS = 30;

    private NonceHmacV1Demo() {}

    public enum Decision {
        AUTHENTICATED, BAD_REQUEST, INVALID_CREDENTIAL,
        INVALID_SIGNATURE, EXPIRED, TOO_EARLY,
        NONCE_REPLAY, UNAVAILABLE
    }

    public record AuthResult(Decision decision, String clientId) {
        public static AuthResult reject(Decision code) {
            return new AuthResult(code, null);
        }
        public static AuthResult accept(String clientId) {
            return new AuthResult(Decision.AUTHENTICATED, clientId);
        }
    }

    public record Credential(
            String keyId, String clientId, String audience,
            boolean active, byte[] secret, Set<String> scopes) {
        public Credential {
            secret = secret.clone();
            scopes = Set.copyOf(scopes);
        }
        @Override
        public byte[] secret() {
            return secret.clone();
        }
    }

    public record SignedRequest(
            String method, String rawTarget, String contentType,
            boolean contentEncodingPresent, String keyId,
            String timestamp, String nonce, byte[] body,
            String signature) {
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

    public static final class StoreUnavailableException extends Exception {
        public StoreUnavailableException(String message) {
            super(message);
        }
    }

    public interface NonceStore {
        boolean claimIfAbsent(
                String key, Instant expiresAt, Instant now)
                throws StoreUnavailableException;
    }

    /** Demo store: atomic within one JVM, not shared across nodes. */
    public static final class LocalNonceStore implements NonceStore {
        private final Map<String, Instant> accepted = new HashMap<>();

        @Override
        public synchronized boolean claimIfAbsent(
                String key, Instant expiresAt, Instant now) {
            if (!expiresAt.isAfter(now)) {
                return false;
            }
            accepted.entrySet().removeIf(
                    e -> !e.getValue().isAfter(now));
            if (accepted.containsKey(key)) {
                return false;
            }
            accepted.put(key, expiresAt);
            return true;
        }

        public synchronized int size() {
            return accepted.size();
        }
    }

    public static String newNonce(SecureRandom random) {
        byte[] nonceBytes = new byte[16];
        random.nextBytes(nonceBytes);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(nonceBytes);
    }

    public static boolean validNonce(String text) {
        if (text == null || text.length() != 22) {
            return false;
        }
        try {
            byte[] decoded = Base64.getUrlDecoder().decode(text);
            return decoded.length == 16
                    && Base64.getUrlEncoder().withoutPadding()
                            .encodeToString(decoded).equals(text);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
    }

    private static Instant strictTimestamp(String text) {
        if (text == null || !text.matches(
                "[0-9]{4}-[0-9]{2}-[0-9]{2}T"
                + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z")) {
            throw new IllegalArgumentException("Bad timestamp format");
        }
        try {
            Instant parsed = Instant.parse(text);
            if (!parsed.truncatedTo(ChronoUnit.SECONDS)
                    .toString().equals(text)) {
                throw new IllegalArgumentException("Noncanonical timestamp");
            }
            return parsed;
        } catch (DateTimeParseException invalid) {
            throw new IllegalArgumentException("Bad timestamp value", invalid);
        }
    }

    private static boolean validShape(SignedRequest req) {
        if (req == null
                || !"POST".equals(req.method())
                || !TARGET.equals(req.rawTarget())
                || !TYPE.equals(req.contentType())
                || req.contentEncodingPresent()
                || req.keyId() == null
                || !req.keyId().matches("[A-Za-z0-9_-]{1,80}")
                || !validNonce(req.nonce())
                || req.body() == null || req.body().length > 8192) {
            return false;
        }
        try {
            strictTimestamp(req.timestamp());
            return true;
        } catch (IllegalArgumentException badTimestamp) {
            return false;
        }
    }

    private static byte[] canonicalBytes(SignedRequest req)
            throws GeneralSecurityException {
        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(req.body()));
        String canonical = String.join("\n",
                VERSION, AUDIENCE, req.method(), req.rawTarget(),
                "content-type:" + req.contentType(),
                "x-key-id:" + req.keyId(),
                "x-timestamp:" + req.timestamp(),
                "x-nonce:" + req.nonce(),
                "sha256:" + bodyHash);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmac(byte[] key, byte[] message)
            throws GeneralSecurityException {
        // Demo provisioning policy: >=32-byte random secret.
        if (key == null || key.length < 32) {
            throw new GeneralSecurityException("Invalid key policy");
        }
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        return mac.doFinal(message);
    }

    private static byte[] decodeSignature(String text) {
        if (text == null || text.length() != 47
                || !text.startsWith(PREFIX)) {
            return null;
        }
        String b64 = text.substring(PREFIX.length());
        if (!b64.matches("[A-Za-z0-9+/]{43}=")) {
            return null;
        }
        try {
            byte[] bytes = Base64.getDecoder().decode(b64);
            return bytes.length == 32
                    && Base64.getEncoder().encodeToString(bytes).equals(b64)
                    ? bytes : null;
        } catch (IllegalArgumentException malformed) {
            return null;
        }
    }

    public static AuthResult authenticate(
            SignedRequest req, Map<String, Credential> registry,
            NonceStore store, Clock clock) {
        if (!validShape(req)) {
            return AuthResult.reject(Decision.BAD_REQUEST);
        }
        Credential credential = registry.get(req.keyId());
        if (credential == null || !credential.active()
                || !AUDIENCE.equals(credential.audience())
                || !req.keyId().equals(credential.keyId())) {
            return AuthResult.reject(Decision.INVALID_CREDENTIAL);
        }

        byte[] supplied = decodeSignature(req.signature());
        if (supplied == null) {
            return AuthResult.reject(Decision.INVALID_SIGNATURE);
        }
        try {
            byte[] expected = hmac(
                    credential.secret(), canonicalBytes(req));
            if (!MessageDigest.isEqual(expected, supplied)) {
                // Do not touch the nonce store if MAC is invalid.
                return AuthResult.reject(Decision.INVALID_SIGNATURE);
            }
        } catch (GeneralSecurityException providerFailure) {
            return AuthResult.reject(Decision.UNAVAILABLE);
        }

        Instant now = clock.instant();
        Instant signedTime = strictTimestamp(req.timestamp());
        if (signedTime.isBefore(now.minusSeconds(PAST_WINDOW_SECONDS))) {
            return AuthResult.reject(Decision.EXPIRED);
        }
        if (signedTime.isAfter(now.plusSeconds(FUTURE_WINDOW_SECONDS))) {
            return AuthResult.reject(Decision.TOO_EARLY);
        }

        // Do not include timestamp in the key: same nonce under a used
        // credential is still rejected even if client signs a new timestamp.
        String nonceKey = "replay:v1:" + AUDIENCE + ":"
                + req.keyId() + ":" + req.nonce();
        Instant expiresAt = signedTime.plusSeconds(
                PAST_WINDOW_SECONDS + SAFETY_MARGIN_SECONDS);

        try {
            if (!store.claimIfAbsent(nonceKey, expiresAt, now)) {
                return AuthResult.reject(Decision.NONCE_REPLAY);
            }
        } catch (StoreUnavailableException unavailable) {
            return AuthResult.reject(Decision.UNAVAILABLE);
        }
        // Publish principal from trusted registry only at this point.
        return AuthResult.accept(credential.clientId());
    }

    public static SignedRequest signForTest(
            Credential credential, String timestamp,
            String nonce, byte[] body) throws GeneralSecurityException {
        SignedRequest unsigned = new SignedRequest(
                "POST", TARGET, TYPE, false,
                credential.keyId(), timestamp, nonce, body, null);
        if (!validShape(unsigned)) {
            throw new IllegalArgumentException("Invalid outgoing request");
        }
        byte[] tag = hmac(credential.secret(), canonicalBytes(unsigned));
        String signature = PREFIX
                + Base64.getEncoder().encodeToString(tag);
        return new SignedRequest(
                unsigned.method(), unsigned.rawTarget(),
                unsigned.contentType(), false,
                unsigned.keyId(), timestamp, nonce, body, signature);
    }

    private static void check(
            Decision expected, AuthResult actual) {
        if (actual.decision() != expected) {
            throw new AssertionError("Expected " + expected
                    + " but got " + actual.decision());
        }
        if (expected != Decision.AUTHENTICATED
                && actual.clientId() != null) {
            throw new AssertionError("Principal leaked on rejection");
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] secret = new byte[32]; // Dummy test secret only.
        Arrays.fill(secret, (byte) 0x58);
        Credential credential = new Credential(
                "partner-a-202611", "partner-a", AUDIENCE,
                true, secret, Set.of("orders:read"));
        Map<String, Credential> registry =
                Map.of(credential.keyId(), credential);
        Clock fixed = Clock.fixed(
                Instant.parse("2026-11-28T02:00:30Z"), ZoneOffset.UTC);
        SecureRandom random = new SecureRandom();
        byte[] body = "{\"sku\":\"BK-42\",\"quantity\":2}"
                .getBytes(StandardCharsets.UTF_8);

        String nonce = newNonce(random);
        if (!validNonce(nonce)) {
            throw new AssertionError("CSPRNG nonce has wrong encoding");
        }
        SignedRequest firstRequest = signForTest(
                credential, "2026-11-28T02:00:00Z", nonce, body);
        LocalNonceStore store = new LocalNonceStore();

        AuthResult first = authenticate(
                firstRequest, registry, store, fixed);
        check(Decision.AUTHENTICATED, first);
        if (!"partner-a".equals(first.clientId())) {
            throw new AssertionError("Wrong principal");
        }

        // Exact request replay: valid HMAC, but nonce already claimed.
        check(Decision.NONCE_REPLAY, authenticate(
                firstRequest, registry, store, fixed));

        // Re-sign with a new timestamp while reusing nonce: still replay.
        SignedRequest reusedNonce = signForTest(
                credential, "2026-11-28T02:00:10Z", nonce, body);
        check(Decision.NONCE_REPLAY, authenticate(
                reusedNonce, registry, store, fixed));

        // Keep old signature, modify only nonce: MAC must fail.
        SignedRequest forgedNonce = new SignedRequest(
                firstRequest.method(), firstRequest.rawTarget(),
                firstRequest.contentType(), false, firstRequest.keyId(),
                firstRequest.timestamp(), newNonce(random),
                firstRequest.body(), firstRequest.signature());
        int usedBefore = store.size();
        check(Decision.INVALID_SIGNATURE, authenticate(
                forgedNonce, registry, store, fixed));
        if (usedBefore != store.size()) {
            throw new AssertionError("Bad MAC consumed a nonce");
        }

        // New nonce, new signature: independent request authenticates.
        SignedRequest secondRequest = signForTest(
                credential, "2026-11-28T02:00:20Z",
                newNonce(random), body);
        check(Decision.AUTHENTICATED, authenticate(
                secondRequest, registry, store, fixed));

        // Timestamp older than 300 seconds, even with valid MAC.
        SignedRequest expired = signForTest(
                credential, "2026-11-28T01:55:29Z",
                newNonce(random), body);
        check(Decision.EXPIRED, authenticate(
                expired, registry, store, fixed));

        // Store failure: fail closed, do not publish principal.
        NonceStore unavailable = (key, expiry, now) -> {
            throw new StoreUnavailableException("test outage");
        };
        SignedRequest fresh = signForTest(
                credential, "2026-11-28T02:00:00Z",
                newNonce(random), body);
        check(Decision.UNAVAILABLE, authenticate(
                fresh, registry, unavailable, fixed));

        // Successful authentication does not grant orders:create.
        if (credential.scopes().contains("orders:create")) {
            throw new AssertionError("Unexpected create permission");
        }
        System.out.println(
                "Nonce signing, replay and store-failure tests passed.");
    }
}
```

### Explaining Common Pitfalls

- **`newNonce`** uses `SecureRandom.nextBytes` to generate 16 fresh bytes and Base64URL-encodes them; it does not rely on timestamps or `Math.random()`.
- **`validNonce`** enforces the exact 22-character canonical form. It does not check freshness or nonce usage history.
- **`canonicalBytes`** includes both nonce and timestamp in the MAC, along with method, raw target, content type, and body digest. The server reconstructs the signing input from the received request.
- **`authenticate`** compares the raw 32-byte MAC with `MessageDigest.isEqual` before checking timestamp and calling the nonce store. Requests with invalid MACs do not consume nonces.
- **`LocalNonceStore`** uses `synchronized` to prevent races across threads **within the same demo JVM**; it is **not** a production multi-gateway solution.
- **`expiresAt`** is based on signed timestamp + allowed past window + margin. For requests with timestamps near the future boundary, the entry must live longer than 5 minutes from claim time.
- **`AuthResult`** carries no principal in `BAD_REQUEST`, `INVALID_SIGNATURE`, `NONCE_REPLAY`, and `UNAVAILABLE` branches.
- The demo proves **an old nonce is still rejected even when the timestamp is updated and the signature is re-computed**. This relies on excluding timestamp from the replay key.
- The `orders:read` scope shows that **HMAC + nonce success is not order-creation permission**; authorization must be checked separately.

**Limitations:** The sample is not wired to an actual Servlet/Spring/Gateway, does not catch duplicate headers, and does not implement a secret manager, TLS, credential expiry, rate limiting, distributed nonce store, idempotency, or DB transactions. The Java code can be compiled for learning with JDK 17, but should not be exposed directly on an Internet endpoint without those protective layers.

## 11. Client Sending Nonce via Java HttpClient

A real client needs to construct an **immutable context for each HTTP attempt**: method/URI, raw body bytes, key ID/secret, timestamp, nonce, and signed headers. The signature and the transmitted request must use **those exact same values**.

Java 17 integration snippet:

```java
// This is an integration snippet, not a standalone class.
// uri, secret, keyId, orderData, and jsonSerializer are already prepared
// per policy, and signer produces a signature from these exact bytes.
byte[] body = jsonSerializer.writeValueAsBytes(orderData);
String timestamp = java.time.Instant.now(java.time.Clock.systemUTC())
        .truncatedTo(java.time.temporal.ChronoUnit.SECONDS)
        .toString();
byte[] nonceBytes = new byte[16];
new java.security.SecureRandom().nextBytes(nonceBytes);
String nonce = java.util.Base64.getUrlEncoder().withoutPadding()
        .encodeToString(nonceBytes);

String signature = signer.sign(
        "POST", uri, "application/json",
        keyId, timestamp, nonce, body, secret);

java.net.http.HttpRequest request =
        java.net.http.HttpRequest.newBuilder(uri)
        .header("Content-Type", "application/json")
        .header("X-Key-Id", keyId)
        .header("X-Timestamp", timestamp)
        .header("X-Nonce", nonce)
        .header("X-Signature", signature)
        .POST(java.net.http.HttpRequest.BodyPublishers.ofByteArray(body))
        .build();
```

`signer` in this snippet is a hypothetical component implementing the **exact V1 contract**; there is no standard JDK `signer.sign` function. What matters is that nonce generation and signing happen **before sending**, the body is serialized **once**, the URI is not altered after signing, and the client uses HTTPS in production.

### Why shouldn't you replay the same `HttpRequest`?

If the first send times out, some applications re-invoke `client.send(request, ...)` with the **same object**. That can resend the **same timestamp, nonce, and signature**, causing the server to reject it as a replay—or worse, if the server never claimed it, the request could be processed while the client remains unsure of the prior outcome. Controlled retries need to **create a new attempt**, with a new nonce/timestamp/signature, paired with **idempotency** or status lookup to avoid duplicate side effects.

## 12. Nonce, Retry, and Idempotency: Three Distinct Responsibilities

| Question | Nonce | Timestamp | Idempotency Key |
| --- | --- | --- | --- |
| Is the request still fresh in time? | Does not answer on its own. | **Yes**. | No. |
| Has the request already used this nonce in the window? | **Yes**, when the server claims atomically. | No. | Not inherently. |
| Does retrying a POST avoid creating two orders? | **Not guaranteed**; a new nonce makes the new request valid. | Not guaranteed. | **Can prevent duplication** if the backend enforces deduplication properly. |
| Value when the client retries the same business action? | **Must be new**. | **New**, near send time. | **Kept unchanged** for the same business intent. |
| Must it be HMAC-signed? | **Yes**. | **Yes**. | **Yes, if it affects processing**. |

Suppose a client sends `POST /orders` to create an order, the server commits to the DB, and the response is lost. The client sends a new request with a new nonce and new HMAC. The server sees a **new** authentication attempt and could create another order without an idempotency key. That is not a flaw in the nonce; the nonce is doing its exact job of **blocking replay of the same signed request**.

A protocol supporting `Idempotency-Key` must sign this header and bind it to the **authenticated principal + method + target + body fingerprint**. The server handles concurrent retries with the same key via a transaction or appropriate deduplication mechanism. Nonce and idempotency key **cannot substitute for each other**.

### What if nonces collide by chance?

If a client generates a fresh nonce that happens by chance to match an already-accepted nonce in the same scope, the server rejects it as a replay because it cannot distinguish an accidental collision from an actual replay. With a 128-bit CSPRNG, collision probability is negligible. The client should construct a new request (new timestamp/nonce/signature) per policy and rely on idempotency if the operation has side effects.

## 13. Nonces and Key Rotation

A client can have two ACTIVE credentials during rotation:

| Key ID | Principal | Secret | Status |
| --- | --- | --- | --- |
| `partner-a-202611` | `partner-a` | Secret A | ACTIVE during overlap. |
| `partner-a-202702` | `partner-a` | Independent Secret B | New ACTIVE. |
| `partner-a-202608` | `partner-a` | Revoked secret | REVOKED. |

When a request asserts `X-Key-Id: partner-a-202702`, the verifier looks up only **secret B** for that key; it does not try A then B until a key matches. The key ID is in the signed canonical request, so an attacker cannot simply swap IDs to reuse an old MAC.

With a replay key scoped as `(audience,keyId,nonce)`, the same nonce under two different keys might not be treated as a replay under **per-key scope**. That is a protocol decision, not a guarantee against business duplication. If an application requires uniqueness across the same `clientId` through key rotation, scope the replay key by authenticated principal or combine with idempotency and business rules. Never derive a principal from `X-Key-Id` **before the HMAC matches**.

**When a credential is revoked:** requests using a REVOKED key must be rejected even with a brand-new nonce and fresh timestamp. Conversely, an unused nonce **does not** re-validate an expired or revoked credential. Key rotation, freshness, and replay are three independent control layers.

## 14. Gateway/Proxy: Trust Boundaries and Nonce Pitfalls

| Scenario | Consequence | Mitigation |
| --- | --- | --- |
| Gateway and backend have **two separate nonce stores**. | The same request can be accepted in both places. | Designate **one claim owner** or a shared store with an explicit coordination contract. |
| Two gateways concurrently receive requests with the same nonce. | Race condition if using `contains` then `put`. | Atomic `SET NX`/unique constraint in a shared store. |
| Gateway claims nonce before verifying MAC. | Attackers without the secret can pre-claim nonces or pressure the store. | Verify full MAC and freshness before claiming; rate-limit at ingress. |
| Proxy alters `X-Nonce` or `X-Timestamp`. | MAC mismatch because both are signed. | Do not rewrite signed values; test against real deployments. |
| Proxy merges two `X-Nonce` headers differing in case. | Verifier/backend might pick first or last. | Reject duplicate security headers at ingress. |
| HTTP/1.1 → HTTP/2 lowercases the header **name** `X-Nonce` to `x-nonce`. | Field name semantics are identical; must not break MAC. | Canonicalize header **names** to lowercase, preserve **values**. |
| Middleware decompresses or re-serializes the body. | Body digest changes; MAC mismatch. | Hash exact raw content bytes and enforce content-coding policy. |
| Gateway rewrites raw URI/route. | HMAC signed one target, backend processes another. | Verify at edge before rewrite or forward verified metadata over a protected channel. |
| Client sends `X-Authenticated-Client` itself. | Backend might mistake spoofed header for principal. | Gateway strips spoofed headers and forwards trusted context over mTLS/assertions. |
| Nonce store failover loses keys before TTL expires. | Old requests can be re-claimed. | Pick consistency/persistence matching the threat model; monitor failover. |

**Never use client-supplied `X-Original-URI`/`X-Forwarded-*` as canonical sources** to "fix" signature mismatches. If internal rewriting occurs, the gateway must authenticate at the trusted boundary and ensure the resource and principal acted upon by the backend match the signed request.

## 15. Authentication Outcomes, HTTP Status Codes, and Logging

When a nonce is invalid or replayed, systems should separate **internal outcomes** from **external responses**.

| Condition | Suggested Internal Outcome | Typically Appropriate HTTP Response |
| --- | --- | --- |
| Missing nonce, bad Base64URL, wrong length | `BAD_REQUEST` / `NONCE_FORMAT_INVALID` | `400` or `401` per API contract. |
| Invalid HMAC due to attacker altering nonce | `INVALID_SIGNATURE` | `401 Unauthorized`; do not claim nonce. |
| Expired timestamp | `EXPIRED_REQUEST` | Usually an authentication error; do not claim nonce. |
| Valid HMAC, fresh timestamp, nonce already claimed | `NONCE_REPLAY` | Reject; usually `401` or an API-specific code. |
| Nonce store failure, indeterminate claim result | `UNAVAILABLE` | **5xx**, fail closed, and alert operations. |
| Revoked credential or invalid key ID | `INVALID_CREDENTIAL` | Authentication failure. |
| Authentication passed, client lacks resource permissions | **Authorization failure** | Usually **403 Forbidden**, not replay. |
| Authenticated/authorized, invalid business JSON | Business validation failure | `400`/`409`/`422` per contract. |

If returning `401`, publish an HTTP scheme/challenge (e.g., `WWW-Authenticate`) consistent with your API contract; do not assume every custom HMAC scheme using `X-Signature` shares the same status rules.

**Never log** secrets, sensitive raw bodies, full production signatures, or canonical requests containing PII. A nonce is **not a secret**, yet it can help correlate requests and reveal client activity; avoid logging full production nonces unnecessarily. Log request IDs, `NONCE_REPLAY` errors, redacted credential IDs, audience, and verification/expiry timestamps in a protected audit system.

## 16. Nonce HMAC Request Authentication Test Matrix

| Test Case | Expected Result |
| --- | --- |
| Client uses `SecureRandom` to generate 16-byte nonce, unpadded Base64URL. | Exactly 22 characters, round-trips to 16 bytes. |
| Nonce with `=` padding or non-Base64URL characters. | Rejected per V1 policy. |
| Wrong nonce length, or noncanonical Base64URL pad bits. | Format rejected via decode–re-encode. |
| Valid request, ACTIVE key, valid signature, fresh timestamp, fresh nonce. | Authenticated; nonce claimed once. |
| Replay **exact request** within timestamp window. | MAC may match, **NONCE_REPLAY**, business logic not executed twice. |
| Same nonce re-signed with a **new timestamp** under same key ID. | **NONCE_REPLAY** if replay key excludes timestamp. |
| Change only nonce while keeping old signature. | **INVALID_SIGNATURE**; MAC protects the nonce. |
| Invalid MAC with an unused nonce. | Nonce not claimed, even if attacker sends a syntactically valid nonce. |
| Timestamp too old or too far in future with valid MAC. | Freshness rejected, nonce not claimed. |
| Two gateways claim same nonce in the same millisecond. | At most one claim succeeds in the distributed store. |
| Two instances each using a local nonce set. | Negative test: both may accept; design must be fixed. |
| Nonce store disconnected. | **UNAVAILABLE**, fail closed, no principal published. |
| Nonce store silently evicts key before expiry. | Negative test: replay may be accepted; retention must be safe. |
| Timestamp 300s in future when received early. | Nonce retained until `T + allowedPast + margin`, nearly 600s from early receipt. |
| Old and new keys ACTIVE during rotation. | Correct secret used per key ID; nonce handled per published scope. |
| Credential REVOKED with a brand-new nonce. | Credential rejected, not accepted due to fresh nonce. |
| Proxy alters `X-Nonce` value or raw target after signing. | MAC mismatch; do not auto-normalize signature to match. |
| Two `X-Nonce` headers differing in case. | Ingress rejects duplicate rather than picking first/last. |
| POST retry with a **new nonce** and no idempotency key. | Risk of duplicate side effects; verify business deduplication. |
| Authenticated, but scope lacks permission to create orders. | **403 authorization**, not a nonce error. |

Cross-language test vectors should include a **test** secret, method, raw target, signed headers, raw body bytes, timestamp, raw hex and Base64URL nonce, body digest, canonical UTF-8 bytes, raw hex/Base64 HMAC, clock window policy, and **nonce claim outcome**. Testing HMAC on a single canned string alone does not verify anti-replay behavior in real infrastructure.

## 17. Hands-On Exercises

### Exercise 1 — Is a random nonce alone enough against replay?

A client generates a 128-bit CSPRNG nonce and signs the request, but the server does not store nonce history. An attacker replays the exact request 15 seconds later. Is the request fully protected?

**Hint:** No. A nonce helps the server distinguish requests only if the server **records and checks prior usage**; an atomic claim in a shared store is required. With only a timestamp, replays within the window still pass.

### Exercise 2 — Why not include timestamp in the replay key?

A server stores `replay:keyId:timestamp:nonce`. A client builds a second request with the same nonce and a new timestamp, then re-signs with HMAC. Will the server detect nonce reuse?

**Hint:** Likely not, because changing the timestamp changes the key. If the contract defines nonces as **unique per credential**, the key must be scoped by audience/keyId/nonce, excluding timestamp.

### Exercise 3 — Distinguishing nonce from idempotency key

A client sends a POST to create an order, hits a timeout, and needs to retry. Should it reuse the old nonce and generate a new idempotency key?

**Hint:** The opposite. **Nonce/timestamp/signature must be new for the new HTTP attempt**; the idempotency key **stays the same** for the same order-creation intent, per the server's signing contract and deduplication policy.

### Exercise 4 — Nonce TTL at the future boundary

Timestamp `T=02:05:30Z` is first received at `02:00:30Z` with a ±300-second window. The nonce store deletes entries after 300 seconds. What is the risk?

**Hint:** The request stays fresh until `02:10:30Z`, while the key expires around `02:05:30Z`. An attacker can replay during the remaining gap. Retain until `T + 300s + margin`.

### Exercise 5 — Two gateways and check-then-put

Gateways A and B both see a nonce missing in Redis via `GET`, then both call `SET` and both execute business logic. Why is this wrong, and how do you fix it?

**Hint:** Check-then-put is non-atomic; both can pass. Use **atomic SET NX with TTL** or an equivalent unique constraint/compare-and-insert mechanism; only one caller proceeds.

### Exercise 6 — Gateway claiming before MAC

A gateway writes the nonce to the store as soon as it reads `X-Nonce`, before verifying HMAC. An attacker does not know the secret, yet can guess or observe another client's nonce. What is the risk?

**Hint:** The attacker can pre-claim legitimate nonces or exhaust store capacity using forged requests. Check signature and freshness before claiming, along with rate/body/key-lookup limits.

### Exercise 7 — Valid signature, wrong tenant

A client has a valid key, valid MAC, fresh timestamp, and fresh nonce, but attempts to modify another tenant's resource. May the server accept it?

**Hint:** No. Nonces provide replay prevention; HMAC provides authentication; **tenant, resource, and scope authorization** must deny unauthorized actions.

## 18. Deployment Checklist and Conclusion

Before enabling nonce protection in production:

- [ ] Protocol explicitly specifies **nonce scope** (per key ID, principal, or audience), encoding, length, and rotation behavior.
- [ ] Clients generate a fresh nonce with a **CSPRNG** per HTTP attempt; do not use timestamps/collision-prone counters as random nonces.
- [ ] Nonce is HMAC-signed **alongside timestamp, method, raw URI, signed headers, and body digest**, with version and audience.
- [ ] Ingress rejects duplicate `X-Nonce`/`X-Signature`/`X-Key-Id`, path ambiguity, malformed framing, and oversized bodies.
- [ ] Verifier selects the **exact ACTIVE secret** by key ID and audience; safely checks full HMAC bytes before claiming the nonce.
- [ ] Timestamp is parsed in canonical format and checked against server clock within a clear window; signed timestamps are never altered.
- [ ] Nonce store is **shared across nodes**, claiming **atomically** via insert-if-absent; no check-then-put.
- [ ] Nonce expiry is computed from **signed timestamp + allowedPast + safety margin**, never shorter than request lifetime.
- [ ] Store has consistency/persistence/eviction policies matching the threat model; disconnects or indeterminate states **fail closed**.
- [ ] No mutations are executed and no authenticated principal is published before MAC, freshness, and nonce claim succeed.
- [ ] Mutation retries carry **new** nonce/timestamp/signature; idempotency keys or status lookups handle business duplicates.
- [ ] Key rotation/revocation targets a single credential; scoped nonce logic remains consistent across key versions.
- [ ] Proxies/gateways do not modify signed nonce values or request content; principals are passed over a trusted internal channel.
- [ ] Authorization by **principal, method, resource, tenant, and scope/field** runs **after** authentication.
- [ ] Concurrent dual-gateway, replay, timestamp-boundary TTL, store unavailability, malformed client nonce, MAC tampering, and failover tests exist.
- [ ] Logs/telemetry categorize replays and store outages without exposing secrets, full MACs, or sensitive bodies.

**Conclusion:** **A nonce is a value designed to be used once within a defined protocol scope**—it is not a secret, not a timestamp, and not an idempotency key. In HTTP HMAC request authentication, a nonce prevents replay only when it is **included in the signed canonical request**, **generated well**, and **atomically claimed in a sufficiently reliable state store retained past request expiration**. Timestamps bound time, nonces block reuse within the window, and HMAC protects the signed fields; meanwhile, **authorization and business idempotency** must still be enforced independently.
