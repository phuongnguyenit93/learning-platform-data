# Unknown Key ID: Handling Non-Existent Key Identifiers in HMAC Request Authentication

**Unknown key ID** is the situation where a verifier receives a **key identifier** (typically `X-Key-Id`, `kid`, or an `Authorization` parameter) yet **finds no permitted key** for the exact client, audience, and signing contract. In this case, it is **impossible to verify HMAC using the key specified by the request**. The safe behavior is to **reject authentication (fail closed)**—never blindly trying all other secrets, never skipping signature checks, and never inferring identity from a self-asserted key ID.

This lesson belongs to the **Key identifier** chapter in the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module. The module designs HTTP request authentication with HMAC using shared secrets and canonical requests comprising method, URI, and headers/body per contract; timestamp/nonce anti-replay checks, key rotation, proxies/gateways, and distinguishing **authentication** from **authorization**. This lesson focuses on **key lookup when the key ID is unrecognized**, trust boundaries, and safe, operable error handling.

> **Rule:** `keyId` is a **client-supplied key lookup hint**, not proof of authentication. Only after the server finds the right key record, checks policy, and successfully recomputes the full HMAC tag is the client ID treated as an authenticated identity.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **missing key ID**, **malformed key ID**, **unknown key ID**, **existing key not yet active / expired / revoked**, **wrong audience/client scope**, **bad signature**, and **key store unavailable**.
2. Design key lookup namespaced by **audience + claimed client ID + key ID**, rather than looking up keys globally by an unconstrained `kid` string.
3. Enforce **unknown key ID = reject**, never falling back to a default key, brute-forcing all keys, or letting requests pick algorithms or secrets.
4. Bind `clientId` and `keyId` inside the canonical request to prevent metadata alteration after signing.
5. Design HTTP 401 responses that do not create a **key enumeration oracle** via error codes, timing, response bodies, or logs.
6. Practice Java 17 with `Mac`, `MessageDigest.isEqual`, strict Base64, key registries, timestamp/nonce checks, and tests for unknown/malformed/revoked/expired/rotation scenarios.
7. Assess risks around caching, KMS/Vault outages, negative caching, multi-replica key propagation, proxy header ambiguity, and authorization.

## 2. What Is Key ID and Why Does the Verifier Need It?

A client can be provisioned multiple secrets over time—for instance, to rotate keys without downtime:

| Client | Key ID | Server-side secret | Example status |
| --- | --- | --- | --- |
| `partner-42` | `key-2026-11` | Secret A (never sent over HTTP) | Active during overlap period. |
| `partner-42` | `key-2026-12` | Secret B | Active, new key. |
| `partner-42` | `key-2026-10` | Secret C | Revoked or expired. |
| `partner-77` | `key-2026-11` | Distinct Secret D | Valid **only for a different client**. |

Example request:

~~~http
POST /v1/payments?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-42
X-Key-Id: key-2026-11
X-Timestamp: 1795831200
X-Nonce: 00112233445566778899aabbccddeeff
X-Content-SHA256: <64-lowercase-hex-body-digest>
X-Signature: <base64-standard-padded-hmac-sha256>

{"orderId":"ord-123","amount":50000}
~~~

`<...>` here are placeholders. If `X-Key-Id` changes to `key-2026-99` and the registry has no matching key in the right scope, the verifier **does not know which secret is valid** to verify the signature. Even if `X-Signature` is a valid 44-character Base64 string, it remains **unverified**.

### 2.1. Key ID Is Not a Secret

- **Key ID:** identifier used to select a key record. It can appear on the wire, in minimized logs, and in operational metadata per policy; it **never** acts as a secret.
- **Shared secret:** cryptographic material held by the authorized client and the server's key manager. It is **never** sent in the request.
- **HMAC tag:** value computed from secret + canonical request bytes. It may be sent as a signature, yet **proves nothing** until the verifier matches it.
- **Client ID:** sender identifier declared by the request, trusted **only after HMAC passes and the key is bound to that client**.

A well-formed `kid` does not prove the sender knows the secret. Even a `kid` found in the registry **does not yet** prove the sender is authorized to use it.

### 2.2. Key ID Need Not Be Company-Wide Unique

Many systems issue names like `v1`, `primary`, or `key-2026-11` across **multiple clients**. Therefore, the registry should use a **namespaced locator**:

~~~text
KeyLocator = (audience, claimedClientId, keyId)

example:
  audience        = payments-api
  claimedClientId = partner-42
  keyId           = key-2026-11
~~~

Finding `key-2026-11` for `partner-77` **does not** permit using that secret to verify a request from `partner-42`. Likewise, a key scoped to `payments-api` is not implicitly valid on `admin-api`.

## 3. Accurately Classifying Failure Scenarios

Do not lump every internal failure into "unknown," even if the public response is unified.

| Scenario | Example | Safe verifier handling |
| --- | --- | --- |
| **Missing key ID** | No `X-Key-Id` | Reject: required field missing. |
| **Malformed key ID** | `../secrets/root`, contains CR/LF, spaces, oversized | Reject at parser/validation; **never** query key manager with that input. |
| **Unknown key ID** | Well-formed `key-2026-99` absent from registry | Reject authentication; no fallback. |
| **Known ID, wrong client** | `key-2026-11` exists for `partner-77` while request claims `partner-42` | No record at the **exact locator**; reject. |
| **Known ID, wrong audience** | `payments-api` key sent to `admin-api` | Reject per scope/audience policy. |
| **Not yet active** | New key before `activeFrom` | Reject per server verification time. |
| **Expired** | `expiresAt <= now` | Reject, even if tag computes validly. |
| **Revoked** | Key emergency-revoked | Reject immediately once policy takes effect. |
| **Unsupported algorithm/version** | Request asks for HMAC-MD5 under HMAC-SHA256 contract | Reject; no downgrade. |
| **Bad signature** | Key found, yet tag mismatches | Reject; do not try other keys. |
| **Key store unavailable** | KMS/Vault/DB timeout, unsynchronized replica | **Do not** equate with NOT_FOUND; fail closed and treat as infrastructure error. |

**Non-existent key record** and **unreachable key manager** are two distinct states. During an outage, treating an infrastructure failure like a cache miss and falling back to a default secret is a severe bypass. Never write `try/catch { return true; }` or disable authentication to preserve availability.

### 3.1. Errors Should Be Distinguished Internally Without Exposing Everything Externally

The application needs clear classification for **auditing, alerting, incident investigation, and supporting key rotation**. However, returning externally:

~~~json
{"error":"unknown key id: key-2026-99; valid ids: key-2026-11,key-2026-12"}
~~~

is inappropriate: the response leaks the registry and provides an **enumeration** tool. A generic public response, such as:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: HMAC-V1 realm="payments-api"
Content-Type: application/json
Cache-Control: no-store

{"error":"INVALID_AUTHENTICATION"}
~~~

can be used across unknown, revoked, expired, and wrong-tag cases in this contract. `HMAC-V1` is an **example scheme**, not a universal standard. When the key store is unavailable, you can return a generic **503 Service Unavailable** per operational policy, **but never accept the request**. Do not corrupt diagnostics by disguising every outage as a non-existent key ID in audits.

## 4. Proper Lookup Flow: Parse → Scope → Lookup → Verify → Anti-Replay

~~~mermaid
flowchart TD
    A["Receive request at trusted ingress"] --> B["Strict parse: one client ID, one key ID, one signature"]
    B --> C{"Format/size/algorithm/version valid?"}
    C -->|No| X["Reject authentication"]
    C -->|Yes| D["Get audience/route from server policy"]
    D --> E["Lookup (audience, claimed client, key ID)"]
    E --> F{"Key registry result?"}
    F -->|NOT_FOUND| X
    F -->|UNAVAILABLE| O["Fail closed; infrastructure error"]
    F -->|FOUND| G{"Key active, right scope, not revoked?"}
    G -->|No| X
    G -->|Yes| H["Build canonical request from actual received bytes"]
    H --> I["Compute HMAC using THIS key record's secret"]
    I --> J{"Full HMAC tag matches?"}
    J -->|No| X
    J -->|Yes| K["Check timestamp + atomic nonce claim"]
    K -->|Fail| X
    K -->|Pass| L["Authenticated identity; evaluate authorization + idempotency"]
~~~

Some side-effect-free format/freshness checks may run before lookup to save resources. **Unchanged invariant:** when the key is unrecognized, the verifier **must never accept the request**, must never claim a nonce from a forged request, and must never trigger business side effects.

### 4.1. Exact-Locator Lookup Principle

~~~text
locator = KeyLocator(
    serverConfiguredAudience,
    requestClaimedClientId,
    requestClaimedKeyId
)

switch keyStore.lookup(locator):
    case FOUND(keyRecord): validate key policy -> HMAC verify
    case NOT_FOUND:        reject authentication
    case UNAVAILABLE:      fail closed / service error
~~~

Lookup is an operation that **selects a candidate secret**. Identity is established only when:

1. The key record belongs to the **exact client ID/audience**.
2. The key record is permitted for the signing contract, algorithm, route/method, and current time.
3. HMAC over the **canonical method/URI/headers/body** matches the full tag.
4. Replay guards and all other authentication conditions are satisfied.

**Never** silently replace `claimedClientId` with `keyRecord.clientId` if they disagree. Never allow callers to send both `kid` and raw secret/key material to choose on their own.

### 4.2. Never Derive File/KMS Paths from Raw Client Input

Bug-prone design:

~~~java
// WRONG: concatenating unvalidated key ID directly into a file path or Vault key name.
// String secret = readFile("/keys/" + httpHeader("X-Key-Id"));
~~~

An attacker can send values containing `../`, strange Unicode, delimiters, or huge strings. Instead:

- Validate **ID alphabet/length** before lookup (e.g., `[a-z0-9][a-z0-9-]{0,39}`).
- Look up via **prepared query / exact map key / internal opaque record ID**, never concatenating paths, SQL, or commands from headers.
- With KMS/Vault, map the public key ID to a **trusted internal secret reference**; never let headers specify arbitrary KMS paths directly.
- Apply rate limiting, key-lookup budgets, and timeouts to prevent DoS via floods of unknown key IDs.

## 5. Key ID and Client ID Must Be Included in the Canonical Request

The example contract **HMAC-KEY-ID-V1** signs the request:

~~~text
HMAC-KEY-ID-V1
POST
/v1/payments?currency=VND
audience:payments-api
x-client-id:partner-42
x-key-id:key-2026-11
x-timestamp:1795831200
x-nonce:00112233445566778899aabbccddeeff
content-type:application/json
x-content-sha256:<64-hex-lowercase>
~~~

This is **this lesson's contract**, not a generic HTTP HMAC format. Lines are joined with **LF (0x0A)**, **UTF-8** encoded, **without a trailing LF**.

| Component | Why bind it? |
| --- | --- |
| Method `POST` | Prevents a GET/POST signature from being reused as DELETE. |
| Raw path/query | Prevents reusing signatures for different resources or amounts. |
| Server-controlled audience | Blocks cross-service/cross-purpose reuse when keys or aliases overlap. |
| **Client ID** | Prevents impersonating another client via unsigned metadata. |
| **Key ID** | Binds the selected secret/policy to the exact request. |
| Timestamp + nonce | Bounds replay lifetime and distinguishes individual requests. |
| Content-Type and body digest | Protects the representation executed by the backend. |

**Signature is excluded from canonical bytes**, since HMAC is computed over the canonical string. `X-Signature` carries only the **encoded HMAC tag**; `X-Key-Id` is signed metadata.

### 5.1. Scenario: Swapping `X-Key-Id`

Client signs with key A:

~~~text
x-key-id:key-2026-11
sig = HMAC(secretA, canonical containing key-2026-11)
~~~

Attacker edits the header to:

~~~text
x-key-id:key-2026-12
sig unchanged
~~~

If the server looks up key B, the recomputed HMAC over the new canonical string will not match tag A. **If `key-2026-12` does not exist, the verifier must reject right at lookup.** Do not fall back to A when B is missing: fallback defeats client-side key ID selection and breaks rotation control.

### 5.2. Key Aliases and Key Reuse

Even when two key IDs temporarily point to the same secret bytes during a migration, **key ID must still be signed**. Otherwise, someone could swap IDs to slide into another policy without changing the HMAC tag. Systems should issue stable key IDs, never reuse revoked IDs for **different secrets** in the same scope, and enforce explicit alias policies.

## 6. Unknown Key ID, Key Enumeration, and Timing Side Channels

An external client should not be able to learn the list of active keys by probing:

~~~text
key-2026-10 -> 401 "expired"
key-2026-11 -> 401 "bad signature"
key-2026-12 -> 401 "bad signature"
key-2026-99 -> 401 "unknown"
~~~

If responses distinguish by key state, an attacker can infer key existence or rotation status. Even though `keyId` is not a secret, registry intelligence aids reconnaissance and DoS.

### 6.1. Unified Public Responses

- For **missing/malformed/unknown/revoked/expired/bad signature**, consider a single generic public authentication failure per contract, e.g., `401 + WWW-Authenticate` **without listing valid IDs**.
- Internal logs can distinguish `invalid-key-id-format`, `unknown-key-id`, `key-revoked`, `key-not-active`, and `signature-mismatch`, while minimizing replayable data or sensitive identifiers.
- Rate-limit by IP/trust boundary pre-authn and by authenticated client post-authn; use anomaly detection such as spikes in unknown IDs.
- Never put **unbounded raw key IDs** into metric labels; that causes cardinality explosions when attackers send arbitrary values.

### 6.2. Should You Compute a Dummy HMAC for Unknown Key IDs?

Some designs run a **dummy HMAC** with a fixed secret—**never used to accept requests**—to make the unknown-key path closer in timing to the bad-signature path:

~~~text
If NOT_FOUND:
    use a server-side dummy secret to perform a fake HMAC computation
    always REJECT

If FOUND:
    use the real secret, compare HMAC
    only ACCEPT if all policies pass
~~~

This is **not a universal requirement**, nor does it make the entire pipeline constant-time: key store I/O, cache hits/misses, parsing, timestamps, nonce DBs, and OS scheduling all introduce variance. Dummy work also consumes CPU, creating a DoS vector when attackers send many unknown IDs. Evaluate your threat model and measure empirically before adopting it; prioritize **generic errors, rate limiting, bounded lookups, and constant-time full-tag comparisons**.

**Never** treat a dummy secret as a default key that lets a request with an unknown ID produce a matching HMAC and be accepted.

### 6.3. Where Is `MessageDigest.isEqual` Used?

Once the **exact active key is found**, the verifier runs:

~~~java
byte[] expectedTag = hmacSha256(key.secret(), canonicalBytes);
byte[] suppliedTag = strictDecodeSignature(signatureHeader);

if (expectedTag.length != 32 || suppliedTag == null ||
    suppliedTag.length != 32 ||
    !java.security.MessageDigest.isEqual(expectedTag, suppliedTag)) {
    // authentication failed
}
~~~

`MessageDigest.isEqual` avoids byte-by-byte comparison returning early at the first differing position in the tag. However, **no full-tag comparison with a real secret happens when the key ID is unknown**, because no suitable active secret exists. Never "try keys A, B, C sequentially until one matches" just to obtain a valid tag.

## 7. Key Rotation: Unknown Is Never a Reason to Auto-Fallback

Key IDs appear most prominently when **rotating shared secrets**:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant V as HMAC verifier
    participant R as Key registry
    C->>V: key-2026-11 + HMAC with key A
    V->>R: Lookup client,key-2026-11
    R-->>V: ACTIVE A
    V-->>C: Verify with A
    Note over C,R: Overlap phase, key B provisioned
    C->>V: key-2026-12 + HMAC with key B
    V->>R: Lookup client,key-2026-12
    R-->>V: ACTIVE B
    V-->>C: Verify with B
    C->>V: key-2026-99 (not yet provisioned)
    V->>R: Lookup client,key-2026-99
    R-->>V: NOT_FOUND
    V-->>C: Reject; do not try A/B
~~~

Safe procedure:

1. **Provision** the new key into the trusted registry (and relevant regions/replicas) before the client uses it.
2. Define clear `activeFrom`/`expiresAt` and overlap period. The client switches to the new key ID only after the registry is ready.
3. The verifier selects the **exact signed key ID** and checks client/audience/route and validity window using **server verification time**.
4. Monitor spikes in unknown IDs during migration to catch skewed deployments or typos; never auto-fallback and mask errors.
5. **Revoke** the old key after the transition window; any request using the old key is rejected even if its HMAC tag is valid.
6. Scope the nonce store by **audience + authenticated client + nonce**, never resetting replay history when key IDs change.

### 7.1. One Replica Has the New Key, Another Does Not

If the key registry is cached locally and deployed out of sync, the same request can behave differently:

~~~text
Replica A: key-2026-12 FOUND -> HMAC PASS
Replica B: key-2026-12 NOT_FOUND -> authentication REJECT
~~~

This is a **propagation/configuration** failure, not a justification for verifier B to fall back to key A. Use controlled rollouts, versioned registry snapshots, appropriate cache TTLs, health checks, telemetry, and explicit readiness signaling for the new key before client cutover.

### 7.2. Negative Caching of Unknown Key IDs

Key lookups can be expensive, so some systems cache `NOT_FOUND` results. However, long negative caching can make a **newly provisioned** key continue appearing unknown on some replicas.

| Strategy | Benefit | Risk / Mitigation |
| --- | --- | --- |
| No negative cache | New keys are visible immediately upon registry update | More lookups if attacked with random key IDs. |
| Short-TTL negative cache | Cuts load when one unknown ID repeats | May temporarily reject new keys; needs short TTL/version invalidation. |
| Cache by **unscoped** key ID | Simple | **Wrong:** same ID may exist for another client; causes false misses. |
| Cache by full locator | Separates client/audience cleanly | Still must manage stale data and cardinality. |
| Cache KMS timeout as NOT_FOUND | Appears to boost availability | **Wrong:** masks outages; corrupts state and delays recovery. |

**Never cache attacker-generated unknown IDs unboundedly**, as the negative cache itself can be exhausted. Use a bounded cache, rate limits, and cardinality-safe observability.

## 8. Hands-On Contract HMAC-KEY-ID-V1

For standalone tests, the example specifies:

| Element | Lesson contract |
| --- | --- |
| Service audience | `payments-api` chosen by server |
| Request method | `POST`, exact uppercase, case-sensitive |
| Raw target | `/v1/payments?currency=VND`, no automatic query normalization |
| Identity header | Exactly one `X-Client-Id` |
| Key ID header | Exactly one `X-Key-Id`, alphabet `[a-z0-9][a-z0-9-]{0,39}` |
| Signing algorithm | `HmacSHA256` dictated by server policy |
| Shared secret | Key bytes from trusted key registry; demo requires at least 32 bytes |
| Timestamp | Unix epoch seconds in canonical ASCII, no leading zero |
| Freshness | `now-300 <= ts <= now+60`, inclusive |
| Nonce | 16 CSPRNG bytes, 32 lowercase hex chars, signed |
| Body digest | `SHA256(bodyBytes)`, 64 lowercase hex |
| Signature | Standard padded Base64, 44 ASCII chars = full 32-byte HMAC-SHA256 |
| Key lookup | Exact `(audience, clientId, keyId)` |
| Key rotation | Pick exact signed ID, no default/fallback; key active and not revoked |
| Nonce guard | Atomic claim after HMAC, shared across replicas; sufficiently long retention |

The example's canonical string is:

~~~text
HMAC-KEY-ID-V1
POST
/v1/payments?currency=VND
audience:payments-api
x-client-id:partner-42
x-key-id:key-2026-11
x-timestamp:1795831200
x-nonce:00112233445566778899aabbccddeeff
content-type:application/json
x-content-sha256:<sha256-body-hex>
~~~

`<sha256-body-hex>` is a placeholder. Header names are canonicalized per contract; client/key ID values may only use valid characters from the alphabet. Exclude `X-Signature` from the canonical string, and never let a proxy alter path/query/body after verification if the backend sees a different representation.

## 9. Java 17: Handling Unknown Key ID Without Secret Fallback

The following code is a **self-contained** example `UnknownKeyIdExample.java` requiring no external frameworks:

- Client signs requests using `Mac.getInstance("HmacSHA256")`, nonce from `SecureRandom`, timestamp from `Clock`, and UTF-8 canonical bytes.
- Verifier checks input/signature format and timestamp, looks up the **exact key locator** in a simulated registry; unknown IDs are rejected **before claiming a nonce**.
- When an active key is found, the verifier recomputes HMAC and compares the **full 32-byte tag** using `MessageDigest.isEqual`.
- Unit tests cover unknown/malformed IDs, wrong client/audience, revoked/expired/not-yet-active keys, bad signatures, replay, and rotation.

**Demo limitations:** `SignedRequest` is only an already-parsed model, not an HTTP parser capable of catching duplicate field lines. The `Map` key registry and `ConcurrentHashMap.newKeySet()` nonces run in a single JVM without TTL, durability, or distributed consistency. Production requires trusted ingress, a key manager, a shared atomic nonce store, and real authorization.

### 9.1. Illustrative Source Code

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
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class UnknownKeyIdExample {
    private static final SecureRandom RNG = new SecureRandom();
    private static final String AUDIENCE = "payments-api";
    private static final String METHOD = "POST";
    private static final String TARGET = "/v1/payments?currency=VND";
    private static final String CONTENT_TYPE = "application/json";
    private static final String CLIENT = "partner-42";
    private static final String OLD_ID = "key-2026-11";
    private static final String NEW_ID = "key-2026-12";
    private static final String UNKNOWN_ID = "key-2026-99";
    private static final long PAST = 300L;
    private static final long FUTURE = 60L;

    record KeyLocator(String audience, String clientId, String keyId) {}

    record KeyRecord(
        KeyLocator locator, byte[] secret,
        Instant activeFrom, Instant expiresAt, boolean revoked
    ) {}

    record SignedRequest(
        String method, String rawTarget, String clientId,
        String keyId, String timestamp, String nonce,
        String contentType, String bodyHash,
        String signature, byte[] body
    ) {}

    // Internal reasons for tests/telemetry; DO NOT return
    // such granular detail to the Internet.
    enum Reason {
        ACCEPTED,
        MALFORMED,
        STALE_TIMESTAMP,
        UNKNOWN_KEY_ID,
        KEY_POLICY_REJECTED,
        INVALID_SIGNATURE,
        REPLAYED,
        STORE_UNAVAILABLE
    }

    interface NonceClaims {
        boolean claim(String audience, String client, String nonce);
    }

    // DEMO: atomic only within one JVM, no TTL or durability.
    static final class LocalNonces implements NonceClaims {
        private final Set<String> used =
            ConcurrentHashMap.newKeySet();

        @Override
        public boolean claim(
                String audience, String client, String nonce) {
            // Each component has a bounded alphabet per signing contract;
            // length-prefixing keeps the tuple unambiguous and collision-free.
            String k = audience.length() + ":" + audience +
                client.length() + ":" + client +
                nonce.length() + ":" + nonce;
            return used.add(k);
        }
    }

    static byte[] randomSecret() {
        byte[] secret = new byte[32];
        RNG.nextBytes(secret);
        return secret;
    }

    static String newNonce() {
        byte[] nonceBytes = new byte[16];
        RNG.nextBytes(nonceBytes);
        return HexFormat.of().formatHex(nonceBytes);
    }

    static String sha256Hex(byte[] body)
            throws GeneralSecurityException {
        return HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(body));
    }

    static byte[] hmacSha256(byte[] secret, String canonical)
            throws GeneralSecurityException {
        // javax.crypto.Mac is stateful: never share one instance
        // across concurrent requests/threads without synchronization.
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(
            canonical.getBytes(StandardCharsets.UTF_8));
    }

    static boolean validId(String value) {
        return value != null &&
            value.matches("[a-z0-9][a-z0-9-]{0,39}");
    }

    static Long parseTimestamp(String value) {
        if (value == null ||
            !value.matches("[1-9][0-9]{0,18}")) {
            return null;
        }
        try {
            return Long.parseLong(value);
        } catch (NumberFormatException overflow) {
            return null;
        }
    }

    static boolean isFresh(long ts, long now) {
        try {
            return ts >= Math.subtractExact(now, PAST) &&
                ts <= Math.addExact(now, FUTURE);
        } catch (ArithmeticException overflow) {
            return false;
        }
    }

    static String canonical(String serverAudience,
            SignedRequest req, String computedBodyHash) {
        if (!METHOD.equals(req.method()) ||
            !TARGET.equals(req.rawTarget()) ||
            !CONTENT_TYPE.equals(req.contentType()) ||
            !validId(req.clientId()) ||
            !validId(req.keyId()) ||
            parseTimestamp(req.timestamp()) == null ||
            req.nonce() == null ||
            !req.nonce().matches("[0-9a-f]{32}") ||
            computedBodyHash == null ||
            !computedBodyHash.matches("[0-9a-f]{64}")) {
            throw new IllegalArgumentException(
                "Invalid signing contract"
            );
        }
        return String.join("\n",
            "HMAC-KEY-ID-V1",
            req.method(),
            req.rawTarget(),
            "audience:" + serverAudience,
            "x-client-id:" + req.clientId(),
            "x-key-id:" + req.keyId(),
            "x-timestamp:" + req.timestamp(),
            "x-nonce:" + req.nonce(),
            "content-type:" + req.contentType(),
            "x-content-sha256:" + computedBodyHash
        ); // LF UTF-8, no trailing newline.
    }

    static byte[] strictDecodeSignature(String value) {
        if (value == null ||
            !value.matches("[A-Za-z0-9+/]{43}=")) {
            return null;
        }
        try {
            byte[] tag = Base64.getDecoder().decode(value);
            if (tag.length != 32 ||
                !Base64.getEncoder().encodeToString(tag)
                    .equals(value)) {
                return null;
            }
            return tag;
        } catch (IllegalArgumentException invalid) {
            return null;
        }
    }

    static SignedRequest sign(String audience, String client,
            String keyId, byte[] secret, Clock clientClock,
            String nonce, byte[] body)
            throws GeneralSecurityException {
        String timestamp =
            Long.toString(clientClock.instant().getEpochSecond());
        String bodyHash = sha256Hex(body);
        SignedRequest unsigned = new SignedRequest(
            METHOD, TARGET, client, keyId, timestamp, nonce,
            CONTENT_TYPE, bodyHash, "", body.clone());
        String message = canonical(audience, unsigned, bodyHash);
        String tag = Base64.getEncoder().encodeToString(
            hmacSha256(secret, message));
        return new SignedRequest(
            METHOD, TARGET, client, keyId, timestamp, nonce,
            CONTENT_TYPE, bodyHash, tag, body.clone());
    }

    static Reason verify(String serverAudience, SignedRequest request,
            Map<KeyLocator, KeyRecord> registry,
            Clock serverClock, NonceClaims nonceStore)
            throws GeneralSecurityException {
        if (request == null || request.body() == null ||
            request.body().length > 65536) {
            return Reason.MALFORMED;
        }

        byte[] suppliedTag =
            strictDecodeSignature(request.signature());
        Long signedTime = parseTimestamp(request.timestamp());
        if (suppliedTag == null || signedTime == null ||
            !validId(request.clientId()) ||
            !validId(request.keyId())) {
            return Reason.MALFORMED;
        }

        // Client-provided timestamp is untrusted until HMAC passes,
        // yet rejecting freshness early has no side effect.
        Instant serverNow = serverClock.instant();
        if (!isFresh(signedTime, serverNow.getEpochSecond())) {
            return Reason.STALE_TIMESTAMP;
        }

        final String message;
        try {
            String actualBodyHash = sha256Hex(request.body());
            if (!actualBodyHash.equals(request.bodyHash())) {
                return Reason.INVALID_SIGNATURE;
            }
            message = canonical(
                serverAudience, request, actualBodyHash);
        } catch (IllegalArgumentException malformed) {
            return Reason.MALFORMED;
        }

        // Never look up key by kid alone; require audience/client.
        KeyLocator locator = new KeyLocator(
            serverAudience, request.clientId(), request.keyId());
        KeyRecord key = registry.get(locator);
        if (key == null) {
            // Do not try other secrets/key IDs. DO NOT claim nonce.
            return Reason.UNKNOWN_KEY_ID;
        }

        if (!locator.equals(key.locator()) || key.revoked() ||
            key.secret() == null || key.secret().length < 32 ||
            key.activeFrom() == null || key.expiresAt() == null ||
            serverNow.isBefore(key.activeFrom()) ||
            !serverNow.isBefore(key.expiresAt())) {
            return Reason.KEY_POLICY_REJECTED;
        }

        byte[] expectedTag = hmacSha256(key.secret(), message);
        if (expectedTag.length != 32 ||
            !MessageDigest.isEqual(expectedTag, suppliedTag)) {
            return Reason.INVALID_SIGNATURE;
        }

        // Claim only after exact key lookup + full HMAC + freshness PASS.
        try {
            return nonceStore.claim(serverAudience,
                request.clientId(), request.nonce())
                ? Reason.ACCEPTED : Reason.REPLAYED;
        } catch (RuntimeException storeFailure) {
            // Production: fail closed + handle infrastructure error.
            return Reason.STORE_UNAVAILABLE;
        }
    }

    static SignedRequest withSignature(
            SignedRequest r, String changedSignature) {
        return new SignedRequest(
            r.method(), r.rawTarget(), r.clientId(), r.keyId(),
            r.timestamp(), r.nonce(), r.contentType(),
            r.bodyHash(), changedSignature, r.body());
    }

    static void check(boolean test, String explanation) {
        if (!test) {
            throw new AssertionError(explanation);
        }
    }

    static void rfc4231Vector() throws Exception {
        byte[] key = new byte[20];
        Arrays.fill(key, (byte) 0x0b);
        String actual = HexFormat.of().formatHex(
            hmacSha256(key, "Hi There"));
        String expected =
            "b0344c61d8db38535ca8afceaf0bf12" +
            "b881dc200c9833da726e9376c2e32cff7";
        check(actual.equals(expected), "RFC 4231 HMAC vector");
    }

    public static void main(String[] args) throws Exception {
        rfc4231Vector();
        byte[] secretA = randomSecret();
        byte[] secretB = randomSecret();
        byte[] body =
            "{\"orderId\":\"ord-123\",\"amount\":50000}"
                .getBytes(StandardCharsets.UTF_8);

        Clock now = Clock.fixed(
            Instant.parse("2026-11-28T02:00:00Z"),
            ZoneOffset.UTC);
        Instant activeFrom =
            Instant.parse("2026-01-01T00:00:00Z");
        Instant activeUntil =
            Instant.parse("2027-01-01T00:00:00Z");

        KeyLocator oldRef =
            new KeyLocator(AUDIENCE, CLIENT, OLD_ID);
        KeyLocator newRef =
            new KeyLocator(AUDIENCE, CLIENT, NEW_ID);
        KeyRecord oldRecord = new KeyRecord(
            oldRef, secretA, activeFrom, activeUntil, false);
        KeyRecord newRecord = new KeyRecord(
            newRef, secretB, activeFrom, activeUntil, false);
        Map<KeyLocator, KeyRecord> registry =
            Map.of(oldRef, oldRecord, newRef, newRecord);

        String nonce = newNonce();
        SignedRequest known = sign(
            AUDIENCE, CLIENT, OLD_ID, secretA,
            now, nonce, body);

        // Illustrative client HTTP object; sends no network request.
        HttpRequest http = HttpRequest.newBuilder(
                URI.create("https://api.example.test" + TARGET))
            .header("Content-Type", known.contentType())
            .header("X-Client-Id", known.clientId())
            .header("X-Key-Id", known.keyId())
            .header("X-Timestamp", known.timestamp())
            .header("X-Nonce", known.nonce())
            .header("X-Content-SHA256", known.bodyHash())
            .header("X-Signature", known.signature())
            .POST(HttpRequest.BodyPublishers.ofByteArray(known.body()))
            .build();
        check(METHOD.equals(http.method()), "HTTP method wrong");

        // A non-existent key ID must fail even if signer knows secret A.
        LocalNonces nonces = new LocalNonces();
        SignedRequest unknown = sign(
            AUDIENCE, CLIENT, UNKNOWN_ID, secretA,
            now, nonce, body);
        check(verify(AUDIENCE, unknown, registry, now, nonces)
                == Reason.UNKNOWN_KEY_ID,
            "Unknown key ID must not fall back to key A or B");

        // Unknown key request MUST NOT burn the real request's nonce.
        check(verify(AUDIENCE, known, registry, now, nonces)
                == Reason.ACCEPTED,
            "Unknown kid must not claim the nonce");
        check(verify(AUDIENCE, known, registry, now, nonces)
                == Reason.REPLAYED,
            "Known key request replay must fail");

        // Malformed ID is rejected before lookup: never concatenated into KMS path.
        SignedRequest malformed = new SignedRequest(
            METHOD, TARGET, CLIENT, "../secret", known.timestamp(),
            newNonce(), CONTENT_TYPE, known.bodyHash(),
            known.signature(), known.body());
        check(verify(AUDIENCE, malformed, registry, now,
                new LocalNonces()) == Reason.MALFORMED,
            "Unsafe key ID format must be rejected");

        // Unknown client with same key ID must not use secret A.
        SignedRequest otherClient = sign(
            AUDIENCE, "partner-77", OLD_ID,
            secretA, now, newNonce(), body);
        check(verify(AUDIENCE, otherClient, registry, now,
                new LocalNonces()) == Reason.UNKNOWN_KEY_ID,
            "Key must be looked up in client scope");

        // Cross-audience lookup must not borrow payments-api keys.
        check(verify("admin-api", known, registry, now,
                new LocalNonces()) == Reason.UNKNOWN_KEY_ID,
            "Cross-audience key reuse must be denied");

        // Same key ID with wrong HMAC must reject, not try new key.
        byte[] tag = strictDecodeSignature(known.signature());
        check(tag != null && tag.length == 32, "Full tag");
        tag[0] ^= 1;
        SignedRequest badHmac = withSignature(
            known, Base64.getEncoder().encodeToString(tag));
        check(verify(AUDIENCE, badHmac, registry, now,
                new LocalNonces()) == Reason.INVALID_SIGNATURE,
            "Bad signature must be rejected");

        // Key rotation: correct new ID + new secret + fresh nonce passes.
        SignedRequest rotated = sign(
            AUDIENCE, CLIENT, NEW_ID, secretB,
            now, newNonce(), body);
        check(verify(AUDIENCE, rotated, registry, now,
                new LocalNonces()) == Reason.ACCEPTED,
            "Active new key must verify");

        // Nonce namespace does not depend on key ID during rotation.
        SignedRequest reusedNonceAcrossKeys = sign(
            AUDIENCE, CLIENT, NEW_ID, secretB,
            now, nonce, body);
        check(verify(AUDIENCE, reusedNonceAcrossKeys,
                registry, now, nonces) == Reason.REPLAYED,
            "Rotation cannot reset replay history");

        // ID found yet key revoked must still reject.
        Map<KeyLocator, KeyRecord> revokedRegistry = Map.of(
            oldRef, new KeyRecord(
                oldRef, secretA, activeFrom, activeUntil, true));
        check(verify(AUDIENCE, known, revokedRegistry,
                now, new LocalNonces()) == Reason.KEY_POLICY_REJECTED,
            "Revoked key must fail");

        // Expired or not-yet-active keys are not unknown.
        Map<KeyLocator, KeyRecord> expired = Map.of(
            oldRef, new KeyRecord(
                oldRef, secretA, activeFrom,
                Instant.parse("2026-11-01T00:00:00Z"), false));
        check(verify(AUDIENCE, known, expired, now,
                new LocalNonces()) == Reason.KEY_POLICY_REJECTED,
            "Expired key must fail");
        Map<KeyLocator, KeyRecord> future = Map.of(
            oldRef, new KeyRecord(
                oldRef, secretA,
                Instant.parse("2026-12-01T00:00:00Z"),
                activeUntil, false));
        check(verify(AUDIENCE, known, future, now,
                new LocalNonces()) == Reason.KEY_POLICY_REJECTED,
            "Not-yet-active key must fail");

        // Valid HMAC but stale timestamp.
        SignedRequest stale = sign(
            AUDIENCE, CLIENT, OLD_ID, secretA,
            Clock.offset(now, Duration.ofSeconds(-301)),
            newNonce(), body);
        check(verify(AUDIENCE, stale, registry, now,
                new LocalNonces()) == Reason.STALE_TIMESTAMP,
            "Stale timestamp must fail even with known key");

        // Nonce store unavailable: fail closed, never accept.
        NonceClaims outage = (aud, client, n) -> {
            throw new IllegalStateException("Store unavailable");
        };
        SignedRequest fresh = sign(
            AUDIENCE, CLIENT, OLD_ID, secretA,
            now, newNonce(), body);
        check(verify(AUDIENCE, fresh, registry, now, outage)
                == Reason.STORE_UNAVAILABLE,
            "Nonce store outage must fail closed");
        System.out.println(
            "PASS: known/unknown/malformed key IDs, rotation and replay");
    }
}
~~~

### 9.2. Three Key Points in the Code

**First**, key lookup always uses:

~~~java
KeyLocator locator = new KeyLocator(
    serverAudience, request.clientId(), request.keyId());
KeyRecord key = registry.get(locator);
if (key == null) {
    return Reason.UNKNOWN_KEY_ID; // Do not try other keys.
}
~~~

**Second**, `UNKNOWN_KEY_ID` is strictly an **internal code**. The HTTP boundary can map authentication failures to **one generic 401 response**; `STORE_UNAVAILABLE` represents an infrastructure error and must fail closed and be monitored separately. Never expose internal enum values alongside key lists on the public API.

**Third**, when the key ID is unknown, the verifier **does not call `nonceStore.claim`**. The unit test reuses the same nonce: the forged unknown-ID request is rejected beforehand, and the genuine request signed with the known key is still accepted once. This prevents **nonce-burning** DoS attacks by an attacker who knows a nonce without knowing the secret.

### 9.3. Limitations to Address Beyond the Demo

- `SignedRequest` does not fully capture how HTTP parsers handle duplicate headers, obs-fold, or HTTP/2; production must reject ambiguous inputs **before** building the record.
- `Map<KeyLocator, KeyRecord>` simulates the key registry. A real key manager may return NOT_FOUND/UNAVAILABLE, use TTL caches, and have eventual propagation; **never** convert an outage into unknown.
- `LocalNonces` is atomic only within a single JVM, **with no TTL**. Production needs a shared atomic store retaining nonces across the freshness window, with bounded retention and proper durability.
- Audience is injected into the canonical string by the verifier, never taken from a client-asserted `X-Audience` header. A key may also carry additional method/route/tenant scopes omitted from this demo.
- The example fixes `POST /v1/payments?currency=VND`; production must sign the actual received method/raw URI/query and the exact body representation used by the backend.
- Key material is simulated as `byte[]` for explanation; in practice use a key manager/secret protection, avoiding raw secrets in logs, exceptions, and heap dumps.
- The program checks only authentication and replay. **Authorization by tenant, resource, amount, and scope** plus **business idempotency** must be added on the real endpoint.
- No network integration tests run in the demo; test end-to-end across client, proxy, gateway, verifier, and downstream with real headers.

## 10. Key Store Outage, Caching, and Multi-Replica Deployment

A production verifier rarely relies on just an in-process `Map`. It may use a database, secret manager, KMS/Vault, or a caching sidecar.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as API gateway
    participant V as HMAC verifier
    participant K as Key registry
    participant N as Shared nonce store
    C->>G: Request with client ID, key ID, HMAC
    G->>V: Strict parsed request, actual body
    V->>K: Exact lookup(audience, client, key ID)
    alt NOT_FOUND
        K-->>V: No record
        V-->>C: Generic authn reject
    else UNAVAILABLE
        K-->>V: Timeout/outage
        V-->>C: Fail closed, service error
    else FOUND and active
        K-->>V: Key record + policy
        V->>V: Recompute HMAC; full tag compare
        alt Full tag valid
            V->>N: Atomic claim nonce
            N-->>V: Created or replayed
        else Invalid
            V-->>C: Generic authn reject
        end
    end
~~~

### 10.1. Key Records Can Be Cached, Yet Policy Must Stay Consistent

| Issue | Risk | Mitigation |
| --- | --- | --- |
| Positive key cache TTL too long | Revoked key still accepted | TTL/invalidation, revoke propagation, kill switch per threat model. |
| Negative cache of unknown too long | Newly provisioned key rejected | Short TTL/versioned invalidation, rollout readiness. |
| Cache key omits audience/client | Wrong scope, wrong key used | Key cache by full `KeyLocator`. |
| KMS timeout converted to null | Conflates outage with NOT_FOUND | Typed lookup result, fail closed. |
| Trying a default key on lookup error | Policy bypass/downgrade | No fallback; log safely and alert. |
| Registry data changes between lookup and use | TOCTOU policy/rotation race | Use versioned key record snapshot; define when revocation takes effect. |
| Two regions have unsynchronized revocations | Revoked key still accepted in lagging region | Stronger consistency/propagation SLA, health checks, security overrides. |

Keys managed in an HSM/KMS may **disallow exporting raw secrets**; in that case the verifier calls an **authorized HMAC/MAC verification API** instead of copying the secret into RAM, while preserving the same lookup, policy, and canonicalization rules from this lesson. Never assume every KMS supports HMAC under the same interface.

### 10.2. Key Manager Failures Must Never Lower Authentication Standards

~~~text
NOT_FOUND     -> Authentication failed
UNAVAILABLE   -> Authentication not proven; fail closed
FOUND_REVOKED -> Authentication failed
FOUND_ACTIVE  -> Compute HMAC -> compare -> nonce -> authorization
~~~

Clients can be instructed to re-sync key IDs or contact operations through an **authenticated support channel**—never include valid key lists in API responses.

## 11. Proxy/Gateway, Authorization Header, and Parser Differentials

Although this lesson uses `X-Key-Id` as its example, some protocols pass the ID inside `Authorization`:

~~~http
Authorization: HMAC-V1 client="partner-42", keyid="key-2026-11", ts="1795831200", nonce="00112233445566778899aabbccddeeff", sig="<base64-tag>"
~~~

Placement **does not change the core principle**: the verifier must extract **exactly one** key ID from the parsed credential and sign **that exact value** into the canonical request per contract. Never read `keyid` from both `Authorization` and `X-Key-Id` simultaneously to fall back when one is missing.

| Scenario | Potential mistake | Requirement |
| --- | --- | --- |
| Two `X-Key-Id` headers with different case | Gateway takes first field, backend takes last | Reject duplicate security headers at ingress. |
| Two `keyid` auth-params | Parsers select different parameters | Reject duplicates after case normalization per grammar. |
| Proxy rewrites header/value | Canonical string and key lookup use different data | Verify at trust boundary; forward verified data securely. |
| HTTP/2 lowercases header names | App compares header names case-sensitively | Header names are case-insensitive; values follow contract. |
| Client sends `X-Verified: true` | Backend trusts header and skips HMAC | Strip inbound identity headers; authenticate gateway→backend. |
| Gateway falls back to default secret if kid missing | Request with unknown ID may be accepted | **Forbid** default/fallback signing keys. |
| Gateway verifies, backend routes elsewhere | Signature matches on URI different from executed action | Bind signed method/raw URI/body to the executed request. |
| Client signs with key from another audience | Secret might exist in another registry | Never borrow keys across audiences; server controls key scope. |

**Authorization** (access control) differs from the `Authorization` header and from **authentication**. A valid key ID and HMAC do not grant a client access to arbitrary tenants or resources. Only after verification succeeds does the system apply scopes, ACL/ABAC/RBAC, quotas, and business policies.

## 12. Replay, Timestamp, and Unknown Key ID

A request carrying an unknown key ID **must not** create a nonce entry: it has not proven secret possession. For requests using a known active key:

1. Parse the timestamp per contract (e.g., canonical ASCII decimal Unix epoch seconds).
2. Check `now-300 <= ts <= now+60` against the server clock; both bounds inclusive.
3. Recompute canonical bytes containing method, raw URI/query, signed headers, **client ID + key ID**, timestamp, nonce, and body digest.
4. Use the exact shared secret of the key record to compute HMAC-SHA256, strictly decode the 32-byte tag, and compare with `MessageDigest.isEqual`.
5. **After HMAC passes**, claim the nonce in a shared atomic store; namespace by **audience + authenticated client + nonce**, not key ID.
6. Proceed to **authorization** and **idempotency** for state-changing requests.

**Nonce TTL:** given past window `P=300` seconds and future tolerance `F=60` seconds, a timestamp remains fresh over `[ts-F, ts+P]`—spanning **360 seconds**. Nonces must be retained at least until **`ts+P+margin`**, or a conservative relative TTL of **`P+F+margin`** from claim time (such as 370 seconds with a 10-second margin under clock assumptions). Never expire nonces early or allow two replicas to claim the same nonce.

### 12.1. Retries During Key Rotation

A client may retry the **same business intent** with a new key ID, new timestamp, new nonce, and new signature. HMAC/nonce checks can pass, yet a **signed `Idempotency-Key`** is required to prevent duplicate side effects. If a client changes only the key ID while reusing an already-claimed nonce, the nonce guard should reject within the same client/audience retention window.

### 12.2. Revoked Key with Replayed Old Request

If a key is revoked after a request was signed, the verifier must enforce **key policy at server verification time** per contract. An old request—even with a mathematically valid HMAC—must never be "revived" merely because its timestamp predates revocation. Client timestamps are signed data, not the authority on current key eligibility.

## 13. Test Matrix for Unknown Key ID

Separate **internal diagnostics** from **HTTP public responses**. In the Java example, `Reason` has many enum values; production can return the same generic 401 for authentication failures to avoid leaking the key registry.

| Test case | Action | Internal outcome and security behavior |
| --- | --- | --- |
| Valid key | ID exists, active, right client/audience, valid HMAC | ACCEPT if freshness/nonce and policies pass. |
| Missing key ID | Omit `X-Key-Id` | Reject malformed/missing, no fallback. |
| Malformed path-like ID | `../secret` | Reject before key lookup. |
| Oversized ID | 10,000-character string | Reject/size-limit before key store. |
| Wrong-case ID | `KEY-2026-11` under lowercase policy | Reject format; never silently fix. |
| **Well-formed unknown ID** | `key-2026-99` | NOT_FOUND, reject, do not try A/B. |
| Client typo | `key-2026-1l` instead of `key-2026-11` | NOT_FOUND; log safely, guide via support channel. |
| Same ID, wrong client | `partner-77` request using `partner-42`'s ID | No matching locator; reject. |
| Same ID, wrong audience | Payments key sent to admin service | Reject per registry scope. |
| Known ID, wrong secret | Compute HMAC with secret B while claiming ID A | BAD_HMAC, do not try B. |
| Known ID, bad last tag byte | Full 32-byte tag with byte 31 altered | BAD_HMAC, do not compare prefixes. |
| Unknown ID, fake signature | Well-formed Base64 full-tag with no key record | Reject, do not claim nonce. |
| Invalid MAC, known nonce | Attacker tries to burn real request's nonce | Reject, nonce stays unclaimed. |
| Missing/duplicate header | Two `X-Key-Id` or multiple `keyid` auth-params | Reject at trusted ingress. |
| Known key expired | `serverNow >= expiresAt` | Reject key policy despite valid HMAC. |
| Key not yet active | `serverNow < activeFrom` | Reject per key policy. |
| Known key revoked | Record revoked | Reject immediately per policy. |
| New key pre-provisioned | `key-2026-12` has active record | Valid HMAC with new secret accepted. |
| Client switches ID before rollout | Replica lacks new key yet | Reject; fix rollout/propagation, no fallback. |
| Stale negative cache | New key exists in registry, cache still holds NOT_FOUND | Detect and handle invalidation/TTL properly. |
| KMS timeout | Registry cannot return deterministic result | FAIL CLOSED; never treat as known/default. |
| Registry outage with fallback | Code uses test/default key | **Critical vulnerability**; disallow acceptance. |
| Enumeration | Probe thousands of key IDs | Generic public errors; rate limits and bounded metrics. |
| Key ID injection | Inject path/SQL/CRLF chars | Reject format and use safe lookups. |
| Rotation nonce reuse | Use new key with nonce already claimed via old key | REPLAYED; do not reopen namespace. |
| Expired timestamp | Unknown or known key with out-of-window timestamp | Reject; do not claim. |
| Exact request replay | Known key, valid signature, duplicate nonce | Atomic nonce store rejects. |
| Proxy alters raw path/query | Key header right, executed request different | HMAC/route policy rejects. |
| Missing authorization | Valid client HMAC, client lacks tenant permission | Authentication can PASS, authorization DENIES. |

### Self-Check Questions

1. Why does a well-formed yet unknown `key-2026-99` forbid the verifier from "trying remaining keys until one matches"?
2. Why is `KeyLocator(audience, clientId, keyId)` safer than looking up a secret by `keyId` alone when key IDs are not globally unique?
3. When KMS times out, why must it never be treated as `NOT_FOUND` followed by using a default secret?
4. When unknown ID returns the same 401 as bad HMAC, does that automatically make the pipeline constant-time? Why?
5. How does an existing-yet-revoked key differ from an unknown ID in audits? How should both be handled on the public API?
6. If a request with an unknown ID shares a nonce with a genuine request, why must the nonce not be claimed upon receiving the header?
7. Why must key ID be in the canonical string even if two key IDs temporarily point to the same secret bytes during migration?
8. How should an ID present on replica A but not yet on replica B be resolved without weakening security?
9. Why are a valid key ID and valid HMAC still insufficient to authorize payments for another tenant?

## 14. Implementation Checklist

- [ ] Specify **format, max length, and signed location** of key ID (`X-Key-Id` or auth-param `keyid`) in the API contract; support no implicit fallback header.
- [ ] Reject **missing/malformed/duplicate key IDs** at trusted ingress, including differing header-name casing or repeated auth-params.
- [ ] Validate key ID before lookup; never concatenate raw headers into file paths, SQL, commands, or arbitrary Vault/KMS references.
- [ ] Use `KeyLocator(audience, claimedClientId, keyId)`; audience comes from server policy, while client ID stays an untrusted claim until HMAC passes.
- [ ] Separate lookup outcomes **FOUND / NOT_FOUND / UNAVAILABLE**; never convert KMS outages into NOT_FOUND or admit requests when the store fails.
- [ ] **Unknown ID → reject authentication.** Never use default keys, try all secrets, auto-enroll, auto-create keys, or downgrade algorithms.
- [ ] Bind client ID, key ID, audience, method, raw URI/query, signed headers, and body digest in the canonical request per contract.
- [ ] Enforce key record `activeFrom`/`expiresAt`/`revoked`, algorithm, audience, route scope, and client status at server verification time.
- [ ] Strictly decode full 32-byte HMAC-SHA256 tags; compare with `MessageDigest.isEqual`, never comparing prefixes or Base64 strings as cryptographic primitives.
- [ ] Return **generic** authentication errors publicly without revealing key lists, key states, or secrets; keep internal logs/metrics free of sensitive data and high-cardinality raw IDs.
- [ ] Apply rate limiting, lookup bounds, and threat-model-appropriate side-channel mitigations; never conflate generic HTTP status codes with constant-time execution.
- [ ] Key rotation enforces provision-before-use, overlap/revocation, readiness checks, versioned/TTL caches, and stale negative-cache controls.
- [ ] Verify signed timestamp freshness and claim nonces **after valid HMAC** in a shared atomic store with sufficient TTL; keep namespaces stable across key rotation.
- [ ] Authenticate gateway↔backend internal channels, block direct bypass and forged identity headers, and preserve signed method/path/query/body.
- [ ] After HMAC and replay checks PASS, **authorization** by tenant/action/resource and **idempotency** for side effects remain mandatory.
- [ ] Maintain unit/integration tests for unknown, malformed, duplicate, wrong client/audience, bad signature, revoked/expired, rotation propagation, key store timeouts, replay, proxies, and cache invalidation.

**Conclusion:** **Unknown key ID** is not an exception allowing HMAC to be skipped or a substitute secret to be guessed. It is proof that the verifier **has no permitted valid key for this request**, so it must **fail safely**, claim no nonce, and execute no business logic. A sound system also distinguishes key registry failures from genuinely absent IDs, prevents enumeration, operates rotation and caching properly, signs key ID in the canonical string, and enforces authorization after authentication succeeds.
