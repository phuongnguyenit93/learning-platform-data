# Replay cache: preventing replay of HMAC-signed HTTP requests

## 1. What problem does a replay cache solve?

A **replay cache** is a short-term data store that helps the server remember **the anti-replay identifier of already accepted requests**, typically a `(credential, nonce)` pair. When another request reuses that same identifier while still within its validity period, the server rejects it even though **the HMAC signature may still be valid**.

The **Replay cache** lesson belongs to the **Replay protection** chapter in module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module teaches designing **HTTP request authentication via HMAC with shared secrets** and **canonical requests** containing method, URI, headers, or body under a signing contract; signature verification, replay protection with timestamp/nonce, key rotation management, proxy/gateway testing, and distinguishing **authentication** from **authorization**.

Suppose a client calls an order-creation API:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-2026-11
X-Signature-Version: hmac-replay-v1
X-Timestamp: 2026-11-28T09:59:00Z
X-Nonce: 9aEzX2C8ByYSaBYt9wpMHXu1mACCyvDE
X-Idempotency-Key: 550e8400-e29b-41d4-a716-446655440000
X-Signature: <64 lowercase hex characters>

{"orderId":"O-42","amount":90000}
```

If the request is validly signed and **re-sent verbatim** within the next 60 seconds:

- Method, URI, body, and signed headers **have not changed**.
- HMAC computed from the same secret and canonical bytes **still matches**.
- Timestamp **still falls inside the acceptance window**.
- **Used nonce** is the only signal indicating this request was previously accepted.

Therefore, HMAC and timestamps alone are **not enough** to block replays inside the time window. The server needs an operation to **atomically mark the nonce as used**.

```mermaid
sequenceDiagram
    participant C as Client
    participant V as HMAC verifier
    participant R as Replay cache
    participant B as Business handler

    C->>V: Request R1 with timestamp T, nonce N, HMAC S
    V->>V: Validate fields, canonicalize, verify MAC, time window
    V->>R: claim(credential, N) atomically
    R-->>V: INSERTED
    V->>B: Authenticated request + verified snapshot
    B-->>C: Response

    C->>V: Replay verbatim R1 (T, N, S)
    V->>V: MAC still valid, timestamp still fresh
    V->>R: claim(credential, N) atomically
    R-->>V: ALREADY_EXISTS
    V-->>C: Reject replay; do not execute again
```

**Core point:** A replay cache is not a place to store secrets, nor is it a cache of HMAC results used to skip verification. It stores **proof that a nonce has been used** within a specific scope and duration. A request must pass trusted verification steps before it is allowed to occupy a cache entry.

## 2. Distinguishing HMAC, freshness, replay cache, and idempotency

| Component | Question answered | Example |
| --- | --- | --- |
| **HMAC verification** | Does the sender know the shared secret and were signed parts left unaltered? | MAC fails when body is altered while keeping the signature. |
| **Timestamp freshness** | Does the request fall within the permitted time window? | Request signed 20 minutes ago is rejected under a 5-minute age limit. |
| **Replay cache / nonce store** | Has this nonce already been used by a valid request in the same scope? | Request signed 1 minute ago has a valid MAC, yet nonce already exists → reject. |
| **Idempotency store** | Has a *business command* with this idempotency key already run or entered processing? | Order-creation retry after timeout with fresh nonce yet same idempotency key avoids creating a second order. |
| **Authorization** | Is the authenticated credential permitted to act on that resource? | Valid HMAC, yet partner A has no permission to create orders for merchant B. |

A secure solution usually needs **both timestamps and nonces**. Timestamps keep the number of stored nonces finite, while the replay cache blocks duplicate requests during the period the timestamp remains eligible for acceptance.

### Replay is not the same as a legitimate retry

In real systems, a client may fail to receive an HTTP response even after the server succeeded. There are two retry possibilities:

1. **Re-sending the exact request and signature/nonce**: the server rejects because the nonce was already claimed. This is proper anti-replay behavior, though the client still needs a way to fetch business status.
2. **Generating a new timestamp, new nonce, and new signature while preserving the operation's idempotency key**: the replay cache accepts the fresh nonce; the business idempotency store recognizes the operation already ran and avoids re-executing it.

Therefore, **never use a replay cache as an "exactly-once business processing" store**. It only guarantees **at-most-one successful nonce claim** within a scope and window, assuming the cache infrastructure behaves properly. Transactions and idempotency belong to a separate consistency boundary.

## 3. What must be signed for the replay cache to work?

A request-signing contract needs to bind at least:

- **Method and request target (path + query)** per canonicalization contract.
- **Body bytes or digest** if the body affects API behavior.
- **Credential/key ID** and signature version to prevent key confusion or downgrades.
- **Timestamp** to determine whether the request is inside the acceptance window.
- **Nonce** so every signed request has an anti-replay identifier.
- **Other signed headers** affecting semantics, such as `Content-Type` or `X-Idempotency-Key`.

If the timestamp or nonce **is missing from the canonical HMAC**, an attacker can edit those fields while **keeping the original signature**, deceiving the time-window check or replay cache.

```text
WRONG:
HMAC(method | target | bodyDigest)           // omits nonce/timestamp
Request has X-Nonce = N1
Attacker replaces X-Nonce = N2 without re-signing

RIGHT:
HMAC(method | target | signedTimestamp | signedNonce | bodyDigest | ...)
Request has N1 -> changing to N2 alters canonical bytes -> old MAC fails
```

**A nonce is not a secret.** It is a public value that needs to be unpredictable or collision-resistant and **unique within the required scope**, typically generated by `SecureRandom` on the client. Secrecy comes from the **HMAC shared secret**; freshness and deduplication come from **timestamp + nonce + atomic replay cache**.

## 4. Designing cache keys: within what scope must a nonce be unique?

A reasonable replay cache key for the illustrative service:

```text
replay:v1:<service-scope>:<credential-id>:<nonce>
```

Example:

```text
replay:v1:orders-api:partner-a-2026-11:9aEzX2C8ByYSaBYt9wpMHXu1mACCyvDE
```

Here:

- `replay:v1`: namespace for replay-cache data, **not the signature algorithm version**.
- `service-scope`: trusted scope of the service; must remain consistent across all instances serving the same credential.
- `credential-id`: **immutable key identifier**, not an unverified self-declared tenant value; looked up and confirmed by the server from the credential store.
- `nonce`: HMAC-signed, syntax-validated value.

**Do not use signatures or body digests as replay cache keys.** If a caller holding a credential re-signs the same nonce with a new timestamp, the MAC changes; caching by signature would then accept **an old nonce** despite representing the same anti-replay identifier. Likewise, do not include `timestamp` in the key by default: `(credential, nonce, timestamp)` lets the same nonce be reused with a different timestamp.

### Should method, path, tenant, or signature version be in the key?

| Field | Include in replay key? | Reason |
| --- | --- | --- |
| Immutable credential/key ID | **Yes**. | Two independent credentials can generate the same nonce without replaying the same principal. |
| Trusted service/audience scope | **Yes when namespace separation is needed**. | Prevents collisions across services that do not share a nonce space. |
| Verified tenant | Possibly, if **credential ID is not global**. | Never use an unauthenticated caller-declared tenant ID. |
| Nonce | **Yes**. | This is the unit being tracked. |
| Timestamp | **No** under this lesson's profile. | Prevents refreshing the same nonce with another timestamp. |
| Hex signature | **No**. | Signature changes when content or timestamp changes. |
| Body digest | **No**. | Nonce must be single-use regardless of body. |
| Method/path | Usually **no**, if a credential spans multiple routes. | Same nonce on another route is still reuse that must be blocked. |
| Signature version | Usually **no** for the same credential. | Prevents nonce reuse by switching versions. |

The scope must be **published in the contract**. If one tenant has multiple credentials, policy may choose per-credential namespacing (each key ID has its own nonces) or per-principal. This lesson chooses **per stable credential ID, shared across all routes within the same service**.

**Never reuse a retired key ID for a completely new secret** while old requests may still be valid; the clean approach is issuing a fresh key ID per rotation cycle. If key IDs are unique only per tenant, include the **verified tenant** in the scope or use an internal immutable credential identifier.

### Cache key limits and encoding

Cache keys must have **length limits and a fixed alphabet** to prevent key injection, memory amplification, or delimiter ambiguity. For example, `credentialId` allows only `[A-Za-z0-9._-]{1,128}`, and nonce is **32-character** unpadded Base64URL (24 random bytes) without `:`.

In infrastructure that must avoid exposing key IDs/nonces in cache inspection tools, you can store **a hash of an unambiguously packed tuple** under a fixed namespace; do not put request bodies or shared HMAC secrets directly into cache keys. Hashing keys does not replace Redis access controls, TLS, auditing, and logging policies.

## 5. Claiming the nonce must be atomic

A replay cache must never operate as **"check if absent, then write"**:

```text
WRONG:
if !cache.exists(key):
    cache.put(key, ttl)
    acceptRequest()
```

Two servers receiving the same request simultaneously can both observe `exists=false`, both write to the cache, and **both execute business logic**. This is a *check-then-act* race condition.

```mermaid
sequenceDiagram
    participant A as API node A
    participant B as API node B
    participant R as Shared replay cache

    A->>R: GET key(N)
    B->>R: GET key(N)
    R-->>A: Missing
    R-->>B: Missing
    A->>R: SET key(N) = used
    B->>R: SET key(N) = used
    Note over A,B: Wrong: both can ACCEPT
```

Replace it with an **atomic insert-if-absent**: the cache lets only **one** request win when two race to claim the same key.

```text
claim(scope, nonce, ttl):
    INSERT_IF_ABSENT(replayKey(scope, nonce), "1", ttl)
    if inserted: ACCEPT_NONCE
    if already_exists: REJECT_REPLAY
    if store_error: FAIL_CLOSED
```

**Claiming and setting the TTL** must happen in **one atomic operation**. If insertion succeeds yet TTL is not set because the connection drops, the key may live forever; if TTL is applied separately across multiple round trips, unintended states can arise.

A request with a **bad MAC** must never claim a nonce in the cache: if an attacker sets `X-Nonce=N` without knowing the secret and manages to claim N, they can break the real request carrying that nonce. The cache should typically be called **only after MAC, key scope, and timestamp pass policy**.

### Redis: `SET ... NX EX` or `SET ... NX PX`

Example atomic command with a 360-second TTL:

```redis
SET replay:v1:orders-api:partner-a-2026-11:9aEzX2C8ByYSaBYt9wpMHXu1mACCyvDE 1 NX EX 360
```

Outcomes:

- **`OK`**: key did not exist, created with TTL → first request may pass the replay check.
- **Null reply** (key already exists): nonce already used → reject.
- **Timeout/connection error** or indeterminate result: **do not accept**; the application needs a fail-closed policy and may return a service error.

`NX` means **set only if not existing**, `EX 360` sets expiration in seconds; `PX 360000` expresses the equivalent TTL in milliseconds. Never split `SETNX` and `EXPIRE` into two round trips without transaction/atomicity guarantees.

**Note on idempotent retries:** if the cache returns "already exists," **do not delete the key to allow re-running**. Clients wishing to retry the same operation must generate a **fresh timestamp and nonce**, recompute the HMAC, and keep the signed idempotency key; the business layer then decides whether to return the prior result.

## 6. Calculating replay cache TTL from the timestamp acceptance window

**TTL is not an arbitrary number.** If the cache removes a nonce **before the corresponding request stops being valid by timestamp**, that exact signed request can be replayed successfully after the entry expires.

The illustrative contract picks:

```text
MAX_AGE         = 300 seconds  (request cannot be older than 5 minutes)
MAX_FUTURE_SKEW = 30 seconds   (client may lead server by at most 30 seconds)
CACHE_MARGIN    = 30 seconds   (published operational cache buffer)
```

The server accepts a timestamp `T` when:

```text
now - 300s <= T <= now + 30s
```

Suppose the nonce is first claimed at `t0`, when the timestamp is **30 seconds in the future**, i.e., `T = t0 + 30s`. That same request remains within the time window until `T + 300s = t0 + 330s`. If the replay cache holds entries for only **300 seconds from claim time**, it could delete the key at `t0+300s` while the request stays valid for roughly **30 more seconds**.

Therefore, the example's simple policy is:

```text
MINIMUM_HOLD_FROM_FIRST_CLAIM = MAX_AGE + MAX_FUTURE_SKEW
                             = 300s + 30s = 330s

FIXED_TTL = MAX_AGE + MAX_FUTURE_SKEW + CACHE_MARGIN
          = 300s + 30s + 30s
          = 360s
```

**Formula assumptions:** all verifiers run clocks synchronized within the designed bounds, share the same time policy, the cache never loses keys early, and TTL starts at the first claim operation. When nodes/regions exhibit larger clock skew than allowed, or latency from capturing `now` to the cache claim is significant, **increase the margin on a sound basis** and test it. Never treat `360s` as a universal constant for every service.

### Time-boundary examples

Given `serverNow = 2026-11-28T10:00:00Z`:

| Signed timestamp | Time at claim | Latest still-valid time | Required hold from claim |
| --- | --- | --- | --- |
| `09:55:00Z` (300s old) | `10:00:00Z` | `10:00:00Z` | At least across the claim itself; fixed 360s has ample margin. |
| `09:59:00Z` (60s old) | `10:00:00Z` | `10:04:00Z` | At least 240s, plus margin. |
| `10:00:00Z` (current) | `10:00:00Z` | `10:05:00Z` | At least 300s, plus margin. |
| `10:00:30Z` (30s future) | `10:00:00Z` | `10:05:30Z` | At least 330s, plus margin. |

**Watch boundary conditions:** under the contract, timestamps right on the threshold **are still accepted**. The cache entry must outlive boundary requests so they cannot be claimed a second time; `CACHE_MARGIN` absorbs rounding errors and races around TTL expiration.

### Fixed TTL vs. dynamic TTL

- **Fixed TTL from claim time** (360s in this lesson): easy to implement and worst-case safe if clocks/policies hold. Downside: retains nearly expired old nonces longer than strictly necessary.
- **Dynamic TTL until validity ends**: can use `expiresAt = signedTimestamp + MAX_AGE + safetyMargin`, then compute TTL from **server now**. However, this must handle round-trip latency, clock drift, time resolution, inclusive boundary policies, time jumps, and clock sync between cache and verifier. Avoid ttl=0 or negative TTL on boundary requests that are still permitted.

Until operational evidence justifies optimization safely, a **fixed TTL with proper margin** is usually easier to reason about. Still, it cannot mitigate **premature cache eviction** or store data loss during failover.

## 7. Signing contract HMAC-REPLAY-V1 for use with a replay cache

To see the replay cache's place in full HTTP authentication, we define a **self-contained illustrative** profile `hmac-replay-v1`, not a pre-existing HTTP standard format:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-2026-11
X-Signature-Version: hmac-replay-v1
X-Timestamp: 2026-11-28T09:59:00Z
X-Nonce: 9aEzX2C8ByYSaBYt9wpMHXu1mACCyvDE
X-Idempotency-Key: 550e8400-e29b-41d4-a716-446655440000
X-Signature: <64 lowercase hex characters>

{"orderId":"O-42","amount":90000}
```

Rules **both sides must agree upon**:

1. **Method and URI:** exact `POST` and raw request target `/v1/orders` in the demo. If extending to query parameters, define explicit canonical query rules and include them in the HMAC.
2. **Audience:** `https://api.example.test` taken from trusted routing configuration, never blindly trusting caller-supplied `Host` or `X-Forwarded-Host`. The credential must be authorized for that service/route.
3. **Required signed headers:** `Content-Type`, `X-Key-Id`, `X-Signature-Version`, `X-Timestamp`, `X-Nonce`, `X-Idempotency-Key` must each appear as **exactly one field line**. Field names are case-insensitive; values are strictly syntax-validated.
4. **Signature carrier:** `X-Signature` must also appear as **one exact line**, containing **64 lowercase hex characters** of the full 32-byte HMAC-SHA256. Never include `X-Signature` itself in canonical.
5. **Body:** non-empty UTF-8 JSON content, up to 1 MiB in the example; SHA-256 over **body bytes after removing HTTP transfer framing yet before parsing/reformatting**, no `Content-Encoding` supported.
6. **Timestamp:** UTC ISO-8601 exact to the second `YYYY-MM-DDTHH:mm:ssZ`, 300s max age and 30s future skew, **both bounds inclusive**.
7. **Nonce:** 24 bytes from client CSPRNG, unpadded Base64URL to 32 chars; inserted verbatim into canonical. Cache key uses **service scope + immutable credential ID + nonce**, shared across routes for the same credential.
8. **Idempotency key:** lowercase UUID formatted `8-4-4-4-12`; signed to prevent tampering, yet idempotency logic must be implemented separately.
9. **Key/version:** `X-Key-Id` selects the right server-side secret; version `hmac-replay-v1` maps strictly to `HmacSHA256` and the canonical schema; verify active state, allowed audience/targets, rotation/revocation.
10. **Canonical framing:** lines joined with **LF** (`0A`), **UTF-8** encoded, no trailing LF; signed header names lowercase and placed in **fixed contract order**.

Canonical message:

```text
HMAC-REPLAY-V1
POST
https://api.example.test
/v1/orders
content-type:application/json
x-idempotency-key:550e8400-e29b-41d4-a716-446655440000
x-key-id:partner-a-2026-11
x-signature-version:hmac-replay-v1
x-timestamp:2026-11-28T09:59:00Z
x-nonce:9aEzX2C8ByYSaBYt9wpMHXu1mACCyvDE
<64 lowercase hex characters of SHA-256(bodyBytes)>
```

The last line is a **placeholder for the real digest**; never sign `<` or `>` characters. Signature computation:

```text
bodyDigestHex  = lowercaseHex(SHA-256(bodyBytes))
canonicalBytes = UTF8(canonicalMessage)
signatureBytes = HMAC-SHA256(sharedSecretBytes, canonicalBytes)
signatureHex   = lowercaseHex(signatureBytes)
```

The replay cache **is not part of the canonical request**, because it is **server-side verification state**. However, the nonce remembered by the cache **must be inside the signed canonical request**.

### Backend verification order

```mermaid
flowchart TD
    A["HTTP ingress: validate framing, target, size, signed headers"] --> B["Parse key ID, version, timestamp, nonce, signature"]
    B --> C["Lookup credential + allowed profile/scope"]
    C --> D["Build canonical from actual received request"]
    D --> E["HmacSHA256 and constant-time compare"]
    E --> F{"MAC valid?"}
    F -->|No| X["Reject"]
    F -->|Yes| G{"Timestamp within window?"}
    G -->|No| X
    G -->|Yes| H["Replay cache: atomic claim(scope, nonce, TTL)"]
    H --> I{"INSERTED?"}
    I -->|Already exists or store error| X
    I -->|Yes| J["Verified request + authorization"]
    J --> K["Idempotency / business transaction"]
```

**Never invoke the business handler before the atomic claim succeeds.** If business side effects occur prior to checking the cache, two concurrent requests can still duplicate the transaction. **Authorization checks** may run before or after claiming depending on the contract; in either case, a request without a successful claim **must not cause side effects**.

## 8. Java 17+: HMAC verifier integrated with a replay cache

The following example fully illustrates the rule **only one request with a given nonce passes the replay check**:

- The header parser reads each field line and rejects case-insensitive duplicates.
- HMAC is recomputed from the canonical request, comparing MAC byte arrays with `MessageDigest.isEqual`.
- Timestamp must lie within `now-300s` to `now+30s`.
- Nonce has valid Base64URL format, is signed, and serves as a cache key under the **verified credential scope**.
- `InMemoryReplayCache` uses `ConcurrentHashMap.compute` to perform an **atomic claim within one JVM**, simulating `SET NX EX` behavior.
- Tests the first request, replayed request, expired request, future request, tampered MAC, and **two concurrent requests**.

**Important limitation:** The example cache **only demonstrates atomicity inside a single JVM**; it lacks periodic TTL cleanup, cross-server/region sharing, and durability. It **must not be used as a production replay cache**. Replace it with shared backend storage offering guaranteed atomic insert-if-absent and TTL. Methods returning `Decision` support testing/metrics; real APIs should map errors per policy and avoid leaking credential information.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicBoolean;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class ReplayCacheHmacDemo {
    private static final String VERSION = "hmac-replay-v1";
    private static final String ORIGIN = "https://api.example.test";
    private static final String TARGET = "/v1/orders";
    private static final String SERVICE_SCOPE = "orders-api";
    private static final Duration MAX_AGE = Duration.ofSeconds(300);
    private static final Duration FUTURE_SKEW = Duration.ofSeconds(30);
    private static final Duration REPLAY_TTL = Duration.ofSeconds(360);
    private static final HexFormat HEX = HexFormat.of();
    private static final String IDEMPOTENCY =
            "550e8400-e29b-41d4-a716-446655440000";
    private static final Set<String> REQUIRED = Set.of(
            "content-type", "x-idempotency-key", "x-key-id",
            "x-signature-version", "x-timestamp", "x-nonce",
            "x-signature");

    public record FieldLine(String name, String value) {}

    // Defensive copy so body snapshot cannot change after signing.
    public record Request(
            String method, String rawTarget, String trustedOrigin,
            List<FieldLine> fields, byte[] body) {
        public Request {
            fields = fields == null ? null : List.copyOf(fields);
            body = body == null ? null : body.clone();
        }
        @Override public byte[] body() {
            return body == null ? null : body.clone();
        }
    }

    public record Credential(
            String internalId, String keyId, byte[] secret, boolean active,
            String audience, Set<String> versions, Set<String> targets) {
        public Credential {
            secret = secret == null ? null : secret.clone();
        }
        @Override public byte[] secret() {
            return secret == null ? null : secret.clone();
        }
    }

    public interface CredentialStore {
        Credential find(String keyId);
    }

    public static final class ReplayStoreException extends Exception {
        public ReplayStoreException(String message) { super(message); }
    }

    public interface ReplayCache {
        // Production: atomic insert-if-absent with TTL on shared store.
        // true = fresh nonce; false = already used.
        boolean claim(
                String service, String credentialId, String nonce,
                Duration ttl, Instant now) throws ReplayStoreException;
    }

    // Illustrates concurrency WITHIN ONE JVM only, no eviction.
    public static final class InMemoryReplayCache implements ReplayCache {
        private final ConcurrentHashMap<String, Instant> expires =
                new ConcurrentHashMap<>();

        @Override
        public boolean claim(
                String service, String credentialId, String nonce,
                Duration ttl, Instant now) {
            if (ttl.isZero() || ttl.isNegative()) {
                throw new IllegalArgumentException("Invalid replay TTL");
            }
            String cacheKey = "replay:v1:" + service
                    + ":" + credentialId + ":" + nonce;
            AtomicBoolean inserted = new AtomicBoolean(false);
            // Atomic per key: never write containsKey then put.
            expires.compute(cacheKey, (key, previousExpiry) -> {
                if (previousExpiry == null
                        || !previousExpiry.isAfter(now)) {
                    inserted.set(true);
                    return now.plus(ttl);
                }
                return previousExpiry;
            });
            return inserted.get();
        }
    }

    public enum Decision {
        ACCEPTED, INVALID_REQUEST, INVALID_CREDENTIAL, BAD_MAC,
        TOO_OLD, TOO_FAR_IN_FUTURE, REPLAY, CACHE_UNAVAILABLE
    }

    private static String trimOws(String value) {
        int start = 0, end = value.length();
        while (start < end
                && (value.charAt(start) == ' '
                    || value.charAt(start) == '\t')) start++;
        while (end > start
                && (value.charAt(end - 1) == ' '
                    || value.charAt(end - 1) == '\t')) end--;
        return value.substring(start, end);
    }

    // Never use getHeader/firstValue when duplicate detection is needed.
    private static Map<String, String> readHeaders(
            List<FieldLine> raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Headers unavailable");
        }
        Map<String, String> found = new HashMap<>();
        for (FieldLine h : raw) {
            if (h == null || h.name() == null
                    || !h.name().matches("[A-Za-z0-9-]{1,128}")
                    || h.value() == null) {
                throw new IllegalArgumentException("Malformed header");
            }
            String name = h.name().toLowerCase(Locale.ROOT);
            if ("content-encoding".equals(name)) {
                throw new IllegalArgumentException("Unsupported encoding");
            }
            String value = trimOws(h.value());
            for (int i = 0; i < value.length(); i++) {
                char c = value.charAt(i);
                if (c < 0x20 || c > 0x7e) {
                    throw new IllegalArgumentException("Unsafe header");
                }
            }
            if (REQUIRED.contains(name)
                    && found.putIfAbsent(name, value) != null) {
                throw new IllegalArgumentException(
                        "Duplicate signed header: " + name);
            }
        }
        if (!found.keySet().equals(REQUIRED)) {
            throw new IllegalArgumentException("Missing signed header");
        }
        return Map.copyOf(found);
    }

    private static boolean nonceCanonical(String value) {
        if (!value.matches("[A-Za-z0-9_-]{32}")) return false;
        try {
            byte[] bytes = Base64.getUrlDecoder().decode(value);
            return bytes.length == 24
                    && value.equals(Base64.getUrlEncoder()
                            .withoutPadding().encodeToString(bytes));
        } catch (IllegalArgumentException invalid) {
            return false;
        }
    }

    private static boolean validFields(Map<String, String> f) {
        return "application/json".equals(f.get("content-type"))
                && f.get("x-idempotency-key").matches(
                    "[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}")
                && f.get("x-key-id").matches(
                    "[A-Za-z0-9._-]{1,128}")
                && VERSION.equals(f.get("x-signature-version"))
                && nonceCanonical(f.get("x-nonce"))
                && f.get("x-signature").matches("[0-9a-f]{64}");
    }

    private static Instant timestamp(String raw) {
        if (!raw.matches("[0-9]{4}-[0-9]{2}-[0-9]{2}T"
                + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z")) {
            throw new IllegalArgumentException("Bad UTC timestamp");
        }
        try {
            Instant time = Instant.parse(raw);
            if (time.getNano() != 0
                    || !raw.equals(time.toString())) {
                throw new IllegalArgumentException("Noncanonical time");
            }
            return time;
        } catch (DateTimeParseException ex) {
            throw new IllegalArgumentException("Invalid timestamp", ex);
        }
    }

    private static byte[] canonicalBytes(
            Request r, Map<String, String> f)
            throws GeneralSecurityException {
        String bodySha256 = HEX.formatHex(
                MessageDigest.getInstance("SHA-256").digest(r.body()));
        String canonical = String.join("\n",
                "HMAC-REPLAY-V1",
                r.method(), ORIGIN, r.rawTarget(),
                "content-type:" + f.get("content-type"),
                "x-idempotency-key:" + f.get("x-idempotency-key"),
                "x-key-id:" + f.get("x-key-id"),
                "x-signature-version:" + f.get("x-signature-version"),
                "x-timestamp:" + f.get("x-timestamp"),
                "x-nonce:" + f.get("x-nonce"),
                bodySha256);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] computeMac(
            byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonical);
    }

    public static Decision verify(
            Request request, CredentialStore credentials,
            ReplayCache replay, Clock clock)
            throws GeneralSecurityException {
        if (request == null || credentials == null
                || replay == null || clock == null
                || request.method() == null
                || request.rawTarget() == null
                || request.trustedOrigin() == null
                || request.body() == null) {
            return Decision.INVALID_REQUEST;
        }
        if (!"POST".equals(request.method())
                || !TARGET.equals(request.rawTarget())
                || !ORIGIN.equals(request.trustedOrigin())
                || request.body().length == 0
                || request.body().length > 1_048_576) {
            return Decision.INVALID_REQUEST;
        }

        final Map<String, String> fields;
        final Instant issuedAt;
        try {
            fields = readHeaders(request.fields());
            if (!validFields(fields)) return Decision.INVALID_REQUEST;
            issuedAt = timestamp(fields.get("x-timestamp"));
        } catch (IllegalArgumentException invalid) {
            return Decision.INVALID_REQUEST;
        }

        String keyId = fields.get("x-key-id");
        Credential credential = credentials.find(keyId);
        if (credential == null || !credential.active()
                || !keyId.equals(credential.keyId())
                || !ORIGIN.equals(credential.audience())
                || credential.versions() == null
                || !credential.versions().contains(VERSION)
                || credential.targets() == null
                || !credential.targets().contains(TARGET)
                || credential.internalId() == null
                || !credential.internalId()
                        .matches("[A-Za-z0-9._-]{1,128}")) {
            return Decision.INVALID_CREDENTIAL;
        }
        byte[] secret = credential.secret();
        if (secret == null || secret.length < 32) {
            return Decision.INVALID_CREDENTIAL;
        }

        byte[] expected = computeMac(
                secret, canonicalBytes(request, fields));
        byte[] received = HEX.parseHex(fields.get("x-signature"));
        if (expected.length != 32 || received.length != 32
                || !MessageDigest.isEqual(expected, received)) {
            return Decision.BAD_MAC;
        }

        // Capture a single UTC instant for freshness + cache claim.
        Instant now = clock.instant();
        if (issuedAt.isBefore(now.minus(MAX_AGE))) {
            return Decision.TOO_OLD;
        }
        if (issuedAt.isAfter(now.plus(FUTURE_SKEW))) {
            return Decision.TOO_FAR_IN_FUTURE;
        }

        // Only after MAC + freshness pass: claim nonce under trusted scope.
        try {
            boolean first = replay.claim(
                    SERVICE_SCOPE, credential.internalId(),
                    fields.get("x-nonce"), REPLAY_TTL, now);
            return first ? Decision.ACCEPTED : Decision.REPLAY;
        } catch (ReplayStoreException unavailable) {
            return Decision.CACHE_UNAVAILABLE; // FAIL CLOSED
        }
        // Only after ACCEPTED may flow proceed to authorization/side effects.
    }

    private static Request signForDemo(
            String issuedAt, byte[] secret, SecureRandom random)
            throws GeneralSecurityException {
        byte[] nonceBytes = new byte[24];
        random.nextBytes(nonceBytes);
        String nonce = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(nonceBytes);
        byte[] body = (
                "{\"orderId\":\"O-42\",\"amount\":90000}")
                .getBytes(StandardCharsets.UTF_8);
        List<FieldLine> headers = new ArrayList<>(List.of(
                new FieldLine("Content-Type", "application/json"),
                new FieldLine("X-Idempotency-Key", IDEMPOTENCY),
                new FieldLine("X-Key-Id", "partner-a-2026-11"),
                new FieldLine("X-Signature-Version", VERSION),
                new FieldLine("X-Timestamp", issuedAt),
                new FieldLine("X-Nonce", nonce)));
        Request draft = new Request(
                "POST", TARGET, ORIGIN, headers, body);
        Map<String, String> values = new HashMap<>();
        for (FieldLine h : headers) {
            values.put(h.name().toLowerCase(Locale.ROOT), h.value());
        }
        String signature = HEX.formatHex(
                computeMac(secret, canonicalBytes(draft, values)));
        headers.add(new FieldLine("X-Signature", signature));
        return new Request("POST", TARGET, ORIGIN, headers, body);
    }

    // Alter payload while keeping old signature to simulate request tampering.
    private static Request tamperBody(Request original) {
        byte[] changed = (
                "{\"orderId\":\"O-42\",\"amount\":99000}")
                .getBytes(StandardCharsets.UTF_8);
        return new Request(original.method(), original.rawTarget(),
                original.trustedOrigin(), original.fields(), changed);
    }

    private static void expect(
            String test, Decision actual, Decision expected) {
        if (actual != expected) {
            throw new AssertionError(test + " expected "
                    + expected + ", got " + actual);
        }
        System.out.println(test + " -> " + actual);
    }

    public static void main(String[] args) throws Exception {
        byte[] secret = new byte[32]; // Test key generation only, do not log.
        SecureRandom random = new SecureRandom();
        random.nextBytes(secret);
        Credential credential = new Credential(
                "credential-immutable-42",
                "partner-a-2026-11", secret, true,
                ORIGIN, Set.of(VERSION), Set.of(TARGET));
        CredentialStore credentials = keyId ->
                credential.keyId().equals(keyId) ? credential : null;
        Clock fixed = Clock.fixed(
                Instant.parse("2026-11-28T10:00:00Z"),
                ZoneOffset.UTC);
        ReplayCache cache = new InMemoryReplayCache();

        Request fresh = signForDemo(
                "2026-11-28T09:59:00Z", secret, random);
        Request tooOld = signForDemo(
                "2026-11-28T09:54:59Z", secret, random);
        Request edgeOld = signForDemo(
                "2026-11-28T09:55:00Z", secret, random);
        Request future = signForDemo(
                "2026-11-28T10:00:31Z", secret, random);

        // Tampered body cannot claim nonce because MAC fails.
        expect("Tampered body",
                verify(tamperBody(fresh), credentials, cache, fixed),
                Decision.BAD_MAC);
        expect("Fresh request",
                verify(fresh, credentials, cache, fixed),
                Decision.ACCEPTED);
        expect("Same nonce replay",
                verify(fresh, credentials, cache, fixed),
                Decision.REPLAY);
        expect("301 seconds old",
                verify(tooOld, credentials, cache, fixed),
                Decision.TOO_OLD);
        expect("300 seconds old (inclusive)",
                verify(edgeOld, credentials, cache, fixed),
                Decision.ACCEPTED);
        expect("31 seconds in future",
                verify(future, credentials, cache, fixed),
                Decision.TOO_FAR_IN_FUTURE);

        // Store outage: must not let request proceed.
        ReplayCache unavailable = (s, id, nonce, ttl, now) -> {
            throw new ReplayStoreException("Cache unavailable");
        };
        Request another = signForDemo(
                "2026-11-28T10:00:00Z", secret, random);
        expect("Replay store outage",
                verify(another, credentials, unavailable, fixed),
                Decision.CACHE_UNAVAILABLE);

        // Two threads claim the same nonce simultaneously: EXACTLY ONE ACCEPTED.
        ReplayCache concurrentCache = new InMemoryReplayCache();
        Request simultaneous = signForDemo(
                "2026-11-28T09:59:30Z", secret, random);
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            Future<Decision> first = pool.submit(() -> {
                start.await();
                return verify(simultaneous, credentials,
                        concurrentCache, fixed);
            });
            Future<Decision> second = pool.submit(() -> {
                start.await();
                return verify(simultaneous, credentials,
                        concurrentCache, fixed);
            });
            start.countDown();
            Decision a = first.get();
            Decision b = second.get();
            long accepted = (a == Decision.ACCEPTED ? 1 : 0)
                    + (b == Decision.ACCEPTED ? 1 : 0);
            long replayed = (a == Decision.REPLAY ? 1 : 0)
                    + (b == Decision.REPLAY ? 1 : 0);
            if (accepted != 1 || replayed != 1) {
                throw new AssertionError(
                        "Atomic claim must have exactly one winner");
            }
            System.out.println("Concurrent claims -> "
                    + a + " / " + b);
        } finally {
            pool.shutdownNow();
        }
    }
}
```

### Analyzing the Java replay cache portion

The code simulates claim via:

```java
expires.compute(cacheKey, (key, previousExpiry) -> {
    if (previousExpiry == null || !previousExpiry.isAfter(now)) {
        inserted.set(true);
        return now.plus(ttl);
    }
    return previousExpiry;
});
```

`ConcurrentHashMap.compute` performs an **atomic update for the same key within one JVM**. Thus, of two threads arriving simultaneously with `(service, credential, nonce)`, **only one thread can set the new expiry** when the key is absent, while the other sees the entry and returns `false`.

**Yet that does not make it a distributed cache**. Java instance A and Java instance B with separate `ConcurrentHashMap` instances will both let the first request through. In production, replace `ReplayCache` with Redis using `SET NX EX`, a database with unique constraints/atomic insert and TTL cleanup, or equivalent storage with verified guarantees.

### Handling `CACHE_UNAVAILABLE` errors

If the cache times out after sending the claim command, the client may **not know whether the server recorded the key**. For sensitive business flows, **never accept the request when claim outcome is indeterminate**. Return a temporary error per policy so the client retries with a fresh nonce and the old idempotency key; the idempotency layer will decide whether the command already ran. Never retry the same nonce assuming "already exists" means business logic succeeded.

The demo catches `ReplayStoreException` and returns `CACHE_UNAVAILABLE`. If real cache infrastructure throws other exceptions or the client library auto-reconnects, the adapter must map **every error leaving claim outcome indeterminate** to **denying execution**, while emitting metrics and alerts. Never write `catch (Exception) { return true; }` or fall back to per-node memory.

### Testing boundary timestamps

The server condition is:

```java
if (issuedAt.isBefore(now.minus(MAX_AGE))) return TOO_OLD;
if (issuedAt.isAfter(now.plus(FUTURE_SKEW))) return TOO_FAR_IN_FUTURE;
```

Hence a request exactly **300 seconds old** is accepted, while **301 seconds** is rejected. A timestamp **exactly 30 seconds in the future** is also accepted, while 31 seconds is not. In the code, `now` is captured **once** for both the time-window check and replay cache claim. `Clock.fixed` makes tests deterministic; production must use a synchronized, monitored UTC clock.

## 9. Running replay caches across instances, regions, and failovers

This is the critical gap between **a demo running properly on one machine** and **safe replay protection in distributed systems**.

### Multiple instances in the same region

Suppose a load balancer routes request A to instance 1 and a duplicate of A to instance 2:

```text
                      Load balancer
                      /           \
          Signed R1  /             \ Signed R1 replay
                    v               v
             API instance 1    API instance 2
                    |               |
                    +------ + ------+
                            |
                     Shared replay cache
                            |
                 Atomic SET NX EX (same key)
                            |
                   One winner, one reject
```

If each instance uses a **local `HashSet` or `ConcurrentHashMap`**, both will admit N because neither sees the other's entry. Do not solve this with sticky sessions: load balancers reroute on retries, autoscaling, node crashes, or failovers. Replay protection must bind to **storage/partitions consistent across the request admission scope**, not a per-JVM static variable.

### Multi-region active-active

In a two-region setup where A and B accept the same credential, an **eventually consistent** cache backend can allow both regions to claim the same nonce **before replicas synchronize**:

```text
Region A: SETNX(N) -> success
Region B: SETNX(N) -> success (has not yet seen A's write)
Replication: regions sync lazily
```

This is **not** a "make the cache as fast as possible" problem, but a **claim consistency** requirement. Architectural options:

1. **A single authoritative writer/replay cache** per credential/scope, serializing every claim.
2. **Deterministic traffic routing** by credential ID to a designated region while ensuring failovers do not lose required replay state.
3. **A data store supporting conditional writes/unique keys with suitable consistency** across the deployment scope, thoroughly tested under concurrency, partitions, and failover.

Never label a system "distributed" and assume it provides **global atomicity**. Asynchronous replication can fail if an attacker replays rapidly across two regions. When the cache loses consistency, sensitive APIs must **fail closed** or operate only in modes engineered to prevent duplicates.

### Eviction, restarts, and premature data loss

A replay cache typically uses TTL, which **never permits deleting entries before TTL expires**:

- **Redis `maxmemory` eviction policies** can evict unexpired keys to free RAM. If an entry vanishes, an old nonce looks "fresh" again.
- **Redis restarts/failovers** or replication lag can drop recently acknowledged writes, especially if infrastructure lacks sufficient durability/consistency for the risk level.
- **Manual cache flushes**, prefix/namespace bugs during new deployments, or faulty cleanup jobs can also wipe replay state.
- **Network partitions** between API and cache must never be treated as an "empty cache."

High-assurance environments need **reserved capacity**, policies prohibiting premature eviction of replay keys, memory/TTL alerts, failover testing, and fail-closed behavior. Some systems choose a **persistent database unique constraint** or a more durable conditional-insert store instead of a volatile cache; the choice depends on loss tolerance and latency budgets.

**Terminology warning:** A "replay cache" does not automatically guarantee transaction-log durability. If its persistence or replication cannot retain nonces throughout the request validity window, the solution has not proven replay protection under its stated scope.

## 10. Capacity planning and preventing replay cache abuse

Approximate active entries to store:

```text
liveEntries ≈ acceptedRequestsPerSecond × nonceTTLSeconds
```

For instance, a service handling an average of **1,000 accepted HMAC requests per second** with a **360-second** TTL:

```text
1,000 requests/s × 360s ≈ 360,000 live nonce entries
```

This is only a **baseline entry-count estimate** at steady state. Actual memory also includes key bytes, values, metadata, allocator overhead, replication, hash tables, and peak traffic; measure under realistic workloads and provision headroom.

Risks and mitigations:

| Risk | Consequence | Defense |
| --- | --- | --- |
| Valid client sends distinct nonces very rapidly. | Cache grows quickly as each valid request occupies an entry. | Per-credential rate limits, quotas, capacity alerts; never evict nonces early. |
| Requests with invalid MACs still claim nonces. | Attackers can fill the cache and occupy client nonces. | **Claim only after MAC and timestamp pass**. |
| Unbounded or arbitrary nonce characters. | Key amplification, injection, or serialization collisions. | Strict 32-char Base64URL and constrained key IDs/scopes. |
| One credential shared across many routes. | Nonce collisions from SDK reusing values across requests. | SDK uses CSPRNG per request, proper nonce namespace, never split keys by path to hide reuse bugs. |
| Cache runs out of RAM and evicts live keys. | Replay window reopens. | Appropriate eviction policy/storage; fail closed on capacity exhaustion. |
| Every signature error logs keys/nonces. | Metadata exposure, log bloat, or aids attacks. | Redaction, error-code metrics, sampling, and rate limiting; never log secrets or MACs. |
| Bot floods invalid MACs continuously. | Abuses HMAC/body-hashing CPU and key lookups. | Request-size limits, connection timeouts, rate limiting, cheap syntax checks before crypto. |

**Filtering malformed requests early** makes sense: missing signatures, wrong versions, far-out timestamps, or oversized bodies can be rejected prior to HMAC computation, provided optimizations never **write cache or grant access on unverified data**. Avoid relying solely on rate limits because even a single replayed request can trigger major business impact.

## 11. Failure modes and semantics when claim succeeds yet business logic fails

A tricky case: the replay cache returns `INSERTED`, yet the API node crashes **before completing order persistence**.

```text
T0: HMAC valid + timestamp valid
T1: replay.claim(N1) -> INSERTED
T2: application crashes before committing order
T3: client retries VERBATIM request N1 -> REPLAY, rejected
```

This **does not mean the replay cache malfunctioned**. It is doing its exact job of **blocking reuse of nonce N1**. Still, the system must handle **lost or uncertain outcomes**:

- Clients should retry using a **new nonce/timestamp and signature**, keeping the same **idempotency key I1** for the same operation.
- The business layer uses an **idempotency store** binding caller, operation, payload fingerprint, and transaction status so orders/charges are not duplicated.
- Never delete nonce N1 upon business error just to "let the client retry": an attacker could also exploit that deletion to replay the still-valid request.
- If exactly-once side effects are required, design transactions/idempotency/outbox or equivalent mechanisms per service requirements; **an atomic replay claim is not an atomic business commit**.

### Ordering between authorization and claim

Two strategies can be used:

**A. Claim after MAC + freshness, before authorization**: clean pipeline, zero side effects before claim; however, a request with a valid MAC that **lacks permissions** still consumes the nonce. The client must sign a new request if permissions/state change.

**B. Check authorization before claim**, while still **executing zero side effects before claim**: avoids spending replay entries on unauthorized requests; requires authorization checks to produce no side effects and introduce no business races after claim.

This lesson's profile uses **A** for clarity. Both must be documented consistently and tested against storage errors, timeouts, concurrency, key revocation, and redirect/gateway rewrites. Always preserve the core invariant: **no business side effects may occur if the replay claim fails or has not been confirmed successful**.

## 12. Key rotation, nonce reuse, and replay cache namespaces

When rotating secrets:

```text
Credential A: keyId=partner-a-2026-11, secret=K1
Credential B: keyId=partner-a-2026-12, secret=K2
```

The server may allow both A and B to remain active during a transition period per key policy. A nonce N used with credential A does not necessarily block a valid request with credential B **if the contract namespaces by credential**, because `(A,N)` and `(B,N)` are distinct replay keys. Even so, clients should still generate a **fresh random nonce per request**, never deliberately reusing N.

Do not confuse:

- **Key rotation:** swapping secrets and credential states; never treat `Mac.reset()` as loading a new secret.
- **Replay cache TTL:** keeping nonces long enough for the time window; never flush the entire cache upon rotation because old keys may stay valid during overlap.
- **Signature version migration:** if one credential uses `hmac-replay-v1` and a newer version, the replay cache **must not automatically partition by version** if policy requires per-credential uniqueness. Adding version to cache keys would let a nonce be accepted again under another version.
- **Credential revocation:** revoked keys must be rejected **before cache claim**, even when signature and timestamp are mathematically valid. Never treat a cache entry as proof a key is still active.

### Stolen nonce risk and "first writer wins"

A replay cache protects on a **first request to claim the nonce wins** basis. If an attacker can observe a signed request and deliver **a copy to the server ahead of the original**, the cache may accept the **attacker's copy** and reject the original. The cache **cannot tell "who the real client is"** when two copies have identical HMACs.

Therefore, **HTTPS/TLS** remains essential to protect transport and authenticate the server, alongside protecting client secrets, restricting log access for signed headers, monitoring abuse, and enforcing authorization. Sensitive financial commands also need idempotency, transaction controls, and fraud detection.

## 13. End-to-end testing across API gateways and HTTP versions

In practice, many replay-protection bugs happen **before Java code calls `ReplayCache.claim`**. Examples:

| Transformation point | Risk to replay cache | How to verify |
| --- | --- | --- |
| API gateway generates `X-Nonce` on the client's behalf. | Signed nonce no longer matches; if nonce is unsigned, replay protection is lost. | Verify MAC fails when nonce is rewritten. |
| Gateway strips `X-Nonce` or `X-Timestamp`. | Backend cannot build replay key or assess freshness. | Reject missing signed headers; never supply defaults. |
| Proxy merges two `X-Nonce` headers with differing values. | Verifier uses one nonce, cache uses another. | Reject duplicates at ingress before field-line structure is lost. |
| HTTP/1.1 → HTTP/2 alters `:path` or `:authority` representation. | Canonical request differs or wrong audience, causing MAC failures. | Use trusted route adapters and golden byte fixtures across hops. |
| Middleware parses JSON and re-serializes the body. | MAC computed over different bytes than client signed; handler risks consuming unverified payload. | Verify over exact body snapshot per contract; avoid double-transforms. |
| Gateway verifies, yet backend trusts `X-Verified-Client` from Internet. | Attackers bypass HMAC and replay cache completely. | Strip untrusted identity headers, authenticate gateway-to-backend channel, block direct access. |
| CDN serves cached private responses before auth. | Requests bypass the replay verifier yet still get data. | Audit cache policies; private data must never be publicly cached pre-auth. |
| Load balancer routes duplicate requests to two nodes. | Two local caches both report fresh nonce. | Test concurrency against shared atomic store; never trust sticky sessions. |
| Multi-region active-active with slow replication. | Both regions claim successfully. | Test cross-region races; enforce proper consistency/routing. |
| Failover drops keys still within TTL. | Old requests can be accepted again. | Test recovery and fail-closed policy; persist replay state durably. |
| Autoscaling/deployment alters replay key namespace. | Same nonce treated as fresh on new version. | Keep namespace contract stable across TTL; test canary/rolling deploys. |

### Effective test setup

A **golden fixture** should contain:

```text
testName
method
rawRequestTarget
trustedAudience
signedHeaderFieldLines  # preserve names/casing/occurrences
bodyBytesHex             # not just parsed JSON
testCredentialId
testSecretBytes
canonicalBytesHex
expectedHmacHex
fixedServerNow
cacheInitialEntries
expectedOutcome
```

For "replay" tests, submit **the exact same request with a valid MAC** to **two real nodes** or concurrently. If a test sends a request with a bad MAC and sees a rejection, **that does not prove the replay cache works**.

In test environments, you may log **test IDs, canonical digests, anonymized cache keys, atomic claim results, and hops** for comparison. Never log shared secrets, full request signatures, raw authorizations, or bodies with real data. Fixtures must use **dummy secrets and payloads**, never production values.

## 14. Replay cache test matrix

The cases below verify **correct functionality**, **time boundaries**, **concurrency**, **storage availability**, and **separation of authentication/authorization/idempotency**.

| Test case | Expected result |
| --- | --- |
| First request: valid HMAC, fresh timestamp, unused nonce N1. | `INSERTED`; passes replay check, proceeds to authorization. |
| Re-send **verbatim request N1** within time window. | `ALREADY_EXISTS`; reject replay even though MAC is valid. |
| Re-send N1 after server starts a different API instance. | Still rejected due to shared replay store. |
| Two N1 requests hit two threads **simultaneously**. | Exactly one `INSERTED`, one `ALREADY_EXISTS`. |
| Two N1 requests hit **two servers** simultaneously. | Only one claim wins if storage guarantees atomicity. |
| New request N2 with new signature, same credential. | Cache may claim N2 if MAC, timestamp, and policy pass. |
| Two independent credentials use the same N1. | Accepted once per credential under illustrative scope, if both are valid. |
| Same credential uses N1 on two routes. | Second route must reject N1, as replay key is not partitioned by path. |
| Same credential uses N1 with new timestamp and new MAC. | Reject N1; key excludes timestamp. |
| Same credential uses N1 with another allowlisted signature version. | Reject N1; key excludes signature version. |
| Two signed requests with different bodies yet **same N1**. | Only the first can claim; key excludes body hash. |
| Bad HMAC yet unused nonce N3. | Reject MAC; **do not insert N3 into cache**. |
| Nonexistent/revoked key ID with nonce N4. | Reject credential; do not claim N4. |
| Timestamp 301s old, valid MAC and fresh nonce. | Reject `TOO_OLD`; do not occupy cache. |
| Timestamp exactly 300s old, valid MAC and fresh nonce. | Passes inclusive freshness boundary; attempt nonce claim. |
| Timestamp 30s in future, valid MAC and fresh nonce. | Passes freshness; cache retains until validity window ends. |
| Timestamp 31s in future, valid MAC. | Reject `TOO_FAR_IN_FUTURE`; do not claim. |
| Cache TTL only 300s while max age 300s + future skew 30s. | **Test must expose replay risk** after entry expires while request stays in window. |
| Replay key expires **after** timestamp also expired. | Even with entry gone, server rejects on stale timestamp. |
| Cache `SET NX EX` returns `OK`. | Claim succeeds exactly once. |
| Cache `SET NX EX` reports key already exists. | Reject replay, **do not extend TTL by default**. |
| Cache times out, unclear whether command succeeded. | **Fail closed**, never process based on unknown outcome. |
| Cache unavailable, yet local JVM has empty `HashSet`. | Must not fall back to local and accept. |
| Cache memory pressure evicts unexpired keys. | Alert/fail-closed per design; never treat early eviction as normal. |
| Cache restart/failover loses live nonces. | Test exposes risk; requires adequate durability/consistency. |
| Two regions both receive N1 before replication completes. | Must not both accept under stated global scope. |
| Gateway removes/alters `X-Nonce` or `X-Timestamp`. | Reject for missing field or HMAC mismatch. |
| Duplicate `X-Nonce` header (differing case), same or different value. | Reject duplicate before canonicalization. |
| Client generates nonces with predictable `java.util.Random`. | SDK tests/policy reject weak generation; require `SecureRandom`. |
| Client retries same operation with nonce N2, same idempotency key I1. | Replay cache claims N2; business layer avoids creating a second order. |
| Claim N1 succeeds then handler crashes before commit. | N1 stays marked used; retry with N2/I1 via idempotency flow. |
| Caller has valid HMAC yet lacks permission to create order. | Authn/replay may pass; **authorization must reject**. |
| Key rotation from K1 to K2 without changing key ID. | Test exposes namespace/key mapping risk; require immutable ID policy. |
| New key ID K2 during migration. | Verify separate key scope/nonces per credential; do not delete valid K1 replay state. |

### Exercise 1: distinguishing right and wrong cache keys

Given three key constructions:

```text
A = replay:<keyId>:<nonce>
B = replay:<keyId>:<nonce>:<timestamp>
C = replay:<keyId>:<signatureHex>
```

Suppose the same credential reuses nonce N while changing timestamp and re-signing; explain why:

- **A** continues rejecting N (consistent with single-use nonce policy in the profile).
- **B** produces a new cache key, letting N pass again (violating published policy).
- **C** also produces a new key since signature changes; the replay cache no longer binds the nonce.

In multi-service systems or when key IDs are unique only per tenant, prepend a **trusted, unambiguously structured scope** to A; bare `<keyId>:<nonce>` is not enough for every application.

### Exercise 2: demonstrating the get-then-put race

Write a test with two threads waiting on a `CountDownLatch`, both reading `exists(N1)` before either writes. Observe both returning `true` in the flawed implementation. Then replace it with `ConcurrentHashMap.compute` (single-JVM test) or Redis `SET NX EX` (multi-JVM integration test) and confirm only one request is accepted.

### Exercise 3: proving a 30-second TTL shortfall is dangerous

Suppose N1 is claimed at `10:00:00Z` with signed timestamp `10:00:30Z`. The replay cache retains N1 for **300 seconds** and deletes it at `10:05:00Z`. Because the profile allows requests up to 300 seconds old, N1 expires only **after `10:05:30Z`**. Describe what happens if an attacker replays at `10:05:10Z`: timestamp is inside the window, MAC is valid, yet the cache no longer holds N1.

Fix the TTL to **360 seconds** per profile and re-test; once the entry expires, the original timestamp has also expired so replays still fail.

### Exercise 4: cache failover and retry/idempotency

Simulate Redis becoming unavailable right when a valid-HMAC request arrives:

- Which internal status must be returned? May the handler be invoked?
- How can the client retry with a fresh nonce?
- How does the idempotency key help avoid duplicate business commands?
- If the cache times out **after sending the command**, why can a same-nonce retry not be treated as proof the previous command never ran?

### Exercise 5: multi-region

Let regions A and B receive the same signed request in the same millisecond while cache replication lags by 200 ms. Design a solution permitting **at most one successful claim across the entire scope**. Analyze limits of eventual consistency, failover risks, and per-credential routing versus using a stronger conditional-write store.

## 15. Monitoring, error responses, and implementation checklist

### Metrics to track

| Metric | Meaning | Suggested operational action |
| --- | --- | --- |
| `replay_claim_inserted_total` | Fresh nonces successfully claimed. | Compare against valid HMAC requests and QPS growth. |
| `replay_claim_duplicate_total` | Used nonces detected. | Investigate broken SDK retries, bot/replay attacks, or CSPRNG bugs. |
| `replay_claim_error_total` | Timeouts, unavailable store, indeterminate claim results. | Alert and enforce **fail closed**; never switch to local cache. |
| `replay_claim_latency` | Latency of atomic insert, including network and store. | Assess capacity, hot shards, and timeout policies. |
| `replay_store_key_count` | Number of active nonce entries held. | Compare against expected QPS × TTL; alert on memory pressure. |
| `replay_store_evictions` | Entries possibly dropped before expiration. | For designs forbidding eviction, treat as a security alert. |
| `hmac_invalid_mac_total` | Requests with bad MACs. | Never claim nonces for these; rate-limit abusive traffic. |
| `hmac_stale_timestamp_total` | Requests with out-of-window timestamps. | Inspect client clocks, queue delays, gateway latency, and replay attempts. |
| `clock_skew_estimate` | Observed client/server clock offset on valid requests. | Do not trust as a security time source; use to diagnose and monitor UTC node clocks. |

Never log **raw shared secrets, full HMAC signatures, sensitive payment data**, or full raw HTTP headers/bodies. Nonces can be represented by a hashed/anonymized internal correlation ID if needed for tracing under access and retention policies.

### What to return when the cache fails?

The replay cache is a **security dependency** of endpoints claiming replay protection. For valid-HMAC requests when the cache is unavailable:

- **Never let the request enter the business handler** or record orders.
- Return a temporary service error (typically 5xx/503 class) per API contract and circuit-breaker policy; avoid exposing storage layout or credential status.
- Emit metrics/alerts with request ID without **logging secrets/expected MACs**.
- Upon recovery, verify whether the cache retained necessary replay state; if data was lost inside the active HMAC window, consider blocking sensitive traffic via fail-closed procedures until safe conditions are restored.

### Engineering checklist

- [ ] HMAC contract specifies **timestamp, nonce, key ID, signature version, method, target, signed headers, and body digest** signed via consistent canonical bytes.
- [ ] Nonce is generated via **CSPRNG** per request, e.g., `SecureRandom` 24 bytes encoded as unpadded Base64URL; never use easily reset local counters or bare timestamps.
- [ ] Signed `X-Nonce` and `X-Timestamp` each have **exactly one field line**; reject null/empty, case-variant duplicates, malformed encodings, and out-of-bounds values.
- [ ] Verifier uses a server-side credential store to look up exact secret/key scope, active/revocation state, and allowed signature versions; never fall back when HMAC fails.
- [ ] Compute `HmacSHA256` on actual received canonical request and compare **fixed-length MAC bytes** with `MessageDigest.isEqual`.
- [ ] Timestamp is checked against UTC `Clock`, max age/future skew, and explicit boundary rules; node clocks are synchronized and monitored.
- [ ] **Claim nonce only after MAC, key policy, and timestamp pass**; never let bad-MAC requests occupy replay entries.
- [ ] Replay cache key binds **trusted scope + immutable credential ID + nonce**; never split by timestamp, signature, body hash, or route when the contract requires credential-wide uniqueness.
- [ ] `claim` is **atomic insert-if-absent with TTL**, never separate `GET` then `SET` or `SETNX` then `EXPIRE`.
- [ ] TTL covers **max age + future skew + safety margin** of the acceptance window; test boundaries just before/after expiry.
- [ ] Multi-instance APIs use a **shared replay store**, never `HashSet`/local memory or sticky sessions.
- [ ] Multi-region setups claim global replay protection only with **scope-accurate atomicity/consistency**; test concurrent claims and failovers.
- [ ] Policies prevent **early eviction, cache flushes, replication loss, or namespace shifts** from treating valid nonces as fresh.
- [ ] Cache errors, timeouts, or indeterminate claim outcomes **fail closed**; never fall back to local cache or write business side effects.
- [ ] Block oversized bodies, malformed HTTP framing, gateway rewrites, and duplicate signed headers at ingress; verifier and handler share the exact request snapshot.
- [ ] Never execute business logic before the replay claim succeeds; authorization and business validation remain mandatory post-authentication.
- [ ] Include a **signed idempotency key** and separate idempotency/transaction store for fresh-nonce retries to handle crashes and timeouts.
- [ ] Retry SDKs generate **fresh timestamp, nonce, and HMAC**, rather than re-sending old signatures indefinitely.
- [ ] Key rotation never wipes replay state while old credentials stay valid; never reuse key IDs ambiguously.
- [ ] Implement rate limiting, capacity planning, metrics/alerts, and proper log redaction.
- [ ] Maintain concurrency unit tests, golden fixtures, and integration tests across HTTP/1.1, HTTP/2, gateways, multiple nodes, store outages, failovers, and queues.
- [ ] HMAC and replay caches **do not replace HTTPS/TLS**, authorization, idempotency, or anti-fraud checks.

## 16. Summary

A **replay cache** is a stateful server-side component that **rejects reuse of a valid HMAC request's nonce**. Proper implementation requires:

1. **Signed nonces/timestamps** alongside canonical method, URI, signed headers, and body digest.
2. The server admitting nonces **only after HMAC and time window succeed**.
3. The replay cache using a **stable key scope**, **atomic claim**, and **TTL covering the full validity period of the request**.
4. All nodes/regions capable of receiving the same credential sharing a **sufficiently consistent claim mechanism**; cache eviction/failover must not silently reopen the replay window.
5. Business handlers creating side effects only after authentication, replay checks, **and authorization** pass; the idempotency store protects retries of the same operation.

**Key takeaway:** An HMAC request **can have a valid MAC and still-fresh timestamp yet still require rejection because its nonce was already used**. That guarantee holds only if the replay cache **records nonces atomically with proper TTL and scope**. Local caches, `GET`-then-`SET`, insufficient TTLs, or inconsistent replication can let replayed requests succeed. Replay caches prevent duplicate requests; **idempotency and authorization** still govern correctness of business behavior.
