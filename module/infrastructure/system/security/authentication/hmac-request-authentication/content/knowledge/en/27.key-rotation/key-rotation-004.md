# Previous key in Key rotation of HTTP HMAC Request Authentication

## Learning Objectives

After completing this lesson, you will be able to:

- Explain that a **previous key** is the HMAC key **from the prior version**, which may be accepted temporarily by verifiers during a **rotation overlap window**; distinct from the **current key** used for new requests and **revoked/expired keys** which must never be verified.
- Design a **CURRENT/ACTIVE → PREVIOUS (verify-only) → RETIRED/REVOKED** policy with a signing cutoff and a **hard verification deadline**, ensuring the server rejects at the exact expiry boundary even when the signature is valid.
- Distinguish between **the client knowing both current and previous secrets**, **the server being able to verify previous**, and the reality that the server **cannot cryptographically prove a previous-key signature was created before cutover** solely from a timestamp signed by someone holding the key.
- Use an **explicit key ID** to look up a single `(environment, audience, clientId, keyId)` record; never fall back to trying another secret on MAC mismatch, and never use another customer's previous key.
- Bind `keyId`, timestamp, nonce, method, URI, Host/authority, and signed headers/body into the **canonical request**; practice JCA `Mac`/`SecretKeySpec` and compare full HMAC-SHA256 tags with `MessageDigest.isEqual`.
- Design a nonce store **not partitioned by key version** when protecting the same client/audience across rotation, with a TTL covering the full timestamp window.
- Write Java 17+ code simulating pre-cutover signing with the old key, verification with the previous key during overlap, signing with the current key, rejecting replay/tampering/revocation/expiry, and verifying time boundaries with `Clock.fixed`.
- Create a deployment runbook, emergency revocation plan, controlled rollback procedure, and handle stale key-store caches across replicas, proxies/gateways, and **idempotency/authorization**.

**Context:** This lesson belongs to the **Key rotation** chapter, directly covering **Previous key**, in module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module designs HTTP request authentication using **HMAC with a shared secret** and a canonical request containing method, URI, headers, or body per the signing contract; learners practice signature verification, replay protection via timestamp/nonce, key rotation management, proxy/gateway testing, and separating authentication from authorization. The focus here is **how to handle the prior credential version after changing secrets**, not merely how to generate a new key.

> The `hmac-previous-key-v1` profile, `HMAC-V1` scheme, and header/field names in this lesson are a **self-designed illustrative contract**. There is no universal HMAC wire format forcing every API to use this exact layout. Server and client must agree on version, key domain, canonical bytes, lifetime policy, and key states before deployment.

## 1. What is a previous key?

A client `partner-17` initially uses HMAC secret `K1` with `keyId=k1`. When rotating keys, the system creates **a new independent secret** `K2` under a **new key ID** `k2`. From cutover onward, the client is instructed to sign new requests with `K2`. However, networks, job queues, and un-deployed SDK instances may still have **in-flight requests using K1** while the transition occurs.

For a controlled interval, the server may keep record `k1` in the **PREVIOUS** state:

```text
Before cutover:
  k1 -> K1, ACTIVE (sign + verify)
  k2 -> K2, PREPARED

During overlap:
  k1 -> K1, PREVIOUS / VERIFY_ONLY (verify, do not sign new per SDK policy)
  k2 -> K2, ACTIVE (sign + verify)

After old-key deadline:
  k1 -> K1, RETIRED/REVOKED (do not verify)
  k2 -> K2, ACTIVE
```

**A previous key is not a fallback secret to try if verification fails.** It is a **key record with a specific version, specific owner, and specific expiration**. For a request declaring `keyId=k1`, the verifier checks **exact K1** if policy permits. For a request declaring `keyId=k2`, the verifier checks **exact K2**; it **must not try K1** when the K2 signature fails.

### Four attributes to keep separate

| Attribute | `k1` as previous key | `k2` as current key |
|---|---|---|
| Secret material | `K1` immutable, never overwritten with K2 | New `K2`, independent of K1 |
| Key ID | `k1` remains `k1` | New `k2` |
| Signing policy | **Do not sign new requests** from standard client SDKs | Used to sign new requests |
| Verification policy | Can verify **during overlap, before hard deadline** | Can verify while ACTIVE and within validity |
| Lifecycle metadata | State `PREVIOUS`, `verifyUntil`, owner/audience | State `ACTIVE`, `notBefore`, future deadlines |
| Key compromise | Revoke immediately, do not extend overlap | Revoke/rotate per incident policy |

Key security point: **PREVIOUS/VERIFY_ONLY is a system policy**, not a cryptographic property restricting K1 to signing only past data. Anyone holding K1 **can still compute fresh HMACs**. Therefore, never keep a previous key forever “for compatibility”.

## 2. Why retain the previous key for a short window?

In a system with multiple partners, replicas, or workers, signing and verification cutover rarely happens simultaneously everywhere:

1. The server deploys metadata/secret K2 to all verifiers.
2. Client SDKs begin signing with K2; some older workers may still hold K1.
3. Requests signed with K1 before cutover may still sit in queues or in transit.
4. The server must choose between **stopping all K1 requests immediately** (risking disruption) and **allowing K1 verification for a brief window**.

Keeping the previous key during overlap reduces disruption, but increases the **duration during which a holder of K1 can still send valid HMACs**.

### Purpose and limits

- **Purpose:** controlled acceptance of legitimate requests during transition, avoiding widespread outages from slow-updating signers.
- **Not its purpose:** letting customers use two keys indefinitely, rescuing requests with wrong tags, or exempting credentials from expiration.
- **Trade-off:** a longer overlap helps compatibility, but **extends the abuse window if K1 was exposed**.
- **Conditions:** requires an auditable deadline, traffic limits/monitoring, an anomaly revocation policy, and verifier rollout before clients.

Previous key may also appear in a **client credential store** for rollback when a cutover hits bugs. That is a separate case: the client retains K1 briefly for approved rollback, which **does not mean the SDK should silently auto-fall back** to K1 on arbitrary HTTP errors.

## 3. Lifecycle: CURRENT, PREVIOUS, EXPIRED, and REVOKED

To avoid conflating states, this profile uses these names:

| State | Client SDK signs new requests? | Verifier accepts valid tag? | Meaning |
|---|---|---|---|
| `PREPARED` | No | No | Key provisioned but not yet activated |
| `ACTIVE` | **Yes** if before `signUntil` | **Yes** if before `verifyUntil` | Current signing version |
| `PREVIOUS` | **No** per signer policy | **Yes, only before `verifyUntil`** | Prior version, temporary verify-only |
| `REVOKED` | No | No | Must not verify even if MAC is valid |
| `EXPIRED` | No | No | Server time reached hard deadline; can be a derived state |

A key record may contain:

```text
KeyRef(
  environment="production",
  audience="orders-api",
  clientId="partner-17",
  keyId="k1"
)
state=PREVIOUS
notBefore=2026-11-01T00:00:00Z
signUntil=2026-11-28T00:00:00Z
verifyUntil=2026-11-28T00:02:00Z
credentialExpiresAt=2026-11-28T00:02:00Z
principal=svc:partner-17
secret=K1 (held in secret manager/KMS)
```

Timestamps are examples. Choose **exclusive** upper bounds:

\[
\text{mayVerify}(k, now)=
(state\in\{ACTIVE, PREVIOUS\})
\land now\ge notBefore
\land now<verifyUntil
\land now<credentialExpiresAt.
\]

A signer is permitted to create new signatures if:

\[
\text{maySign}(k, now)=
(state=ACTIVE)\land now\ge notBefore\land now<signUntil.
\]

Never use the client-signed request `ts` in place of the server's `now`. If a server accepted an expired credential k1 because the request's signed timestamp fell before the deadline, someone holding K1 could forge a **new request** with a backdated timestamp inside the accepted window.

### Lifecycle diagram

```mermaid
stateDiagram-v2
    [*] --> PREPARED: Generate new secret + keyId
    PREPARED --> ACTIVE: Activate before client rollout
    ACTIVE --> PREVIOUS: Switch signer to new current key
    PREVIOUS --> EXPIRED: serverNow >= hard verifyUntil
    PREPARED --> REVOKED: Cancel unsafe key
    ACTIVE --> REVOKED: Compromise / issuer revoke
    PREVIOUS --> REVOKED: Emergency revoke
    EXPIRED --> [*]: Archive/destroy per policy
    REVOKED --> [*]: Archive/destroy per policy
```

**Never restore REVOKED state to PREVIOUS just to roll back traffic.** If the previous key is suspected exposed, rollback must use a new key (`k3`) rather than reactivating K1.

## 4. Is the “previous” key selected by key ID or probed by the server?

There are two protocol families with very different risk profiles.

### 4.1. Recommended: every request declares an explicit key ID

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-2026-001
Authorization: HMAC-V1 client="partner-17", keyid="k1", ts="<unix-seconds>", nonce="<22-char-base64url>", sig="<43-char-base64url>"

{"orderId":"O-42","amountMinor":120000}
```

This is a request using **K1**, accepted **only if** k1 is within its previous verification window. A request declaring `keyid=k2` must be verified with K2.

Decision table:

| Incoming key ID | State in server key directory | Secret used | Outcome |
|---|---|---|---|
| `k1` | PREVIOUS, within deadline | **K1** | Compute HMAC with K1 and decide |
| `k1` | REVOKED/EXPIRED | **Not used** to accept | Reject, even if K1 can compute a valid tag |
| `k2` | ACTIVE | **K2** | Compute HMAC with K2 and decide |
| `k2` | ACTIVE but MAC wrong | **K2**, do not try K1 | Reject |
| `unknown` | Does not exist in scope | None | Reject |
| `k1` belongs to client A, caller declares client B | No matching `KeyRef` | None | Reject |

**Key ID is unauthenticated input until the HMAC matches**, yet it still serves usefully as a **lookup hint** scoped to client, environment, and audience. After looking up the candidate, verification must **include the exact key ID declared in Authorization inside the canonical message**.

### 4.2. Legacy protocols without key ID: controlled previous-key support

Some legacy APIs only send:

```text
Authorization: HMAC <signature-without-key-id>
```

The server must determine the secret from other context. If **forced** to preserve compatibility, you may apply a legacy profile **isolated by version and endpoint**, selecting a **tiny, fixed set belonging to the exact owner/audience** consisting of current and previous keys **only while previous has not expired**.

Never:

- Try all keys across all clients, tenants, or environments.
- Fall back to trying the previous key when an explicitly declared key ID fails MAC verification.
- Omit a deadline for previous or let fallback depend on a client-chosen header.
- Allow arbitrary key probing to trigger unbounded secret manager lookups or key enumeration.
- Return distinct error messages leaking key structure, key ownership, or rotation status.

If legacy mode must try two keys, enforce a **fixed limit**, independent policy state and deadline, metrics on accepted keys, rate limits, and a **plan to retire legacy mode**. Making total response time less dependent on which key matched can reduce oracles, but do not promise the entire pipeline is “constant time”; key stores, caches, and networks still introduce variance.

**This lab selects explicit `keyid` and implements no fallback.** Every request thus has one auditable verification path.

## 5. KeyRef: previous key must never cross owner/environment/audience boundaries

Namespace example:

```text
KeyRef = (environment, audience, clientId, keyId)

("production", "orders-api", "partner-17", "k1") -> K1, PREVIOUS
("production", "orders-api", "partner-17", "k2") -> K2, ACTIVE

("production", "orders-api", "partner-42", "k1") -> KEY_OTHER
("sandbox",    "orders-api", "partner-17", "k1") -> KEY_SANDBOX
("production", "refund-api", "partner-17", "k1") -> KEY_REFUNDS
```

The string `k1` can exist under multiple owners. **Never use key ID as a global primary key** without the ability to guarantee system-wide uniqueness. Even with globally unique IDs, the verifier still needs owner/audience/environment checks.

| Component | Source | Constraint |
|---|---|---|
| Environment | Trusted deployment/ingress config | Never accept directly from an untrusted `X-Environment` header |
| Audience/service | Service route and security policy | Separate orders/refunds; never trust arbitrary forwarded Host |
| Client ID | Declared auth-param | Used only to look up candidate before HMAC |
| Key ID | Declared auth-param | Points to **one record**, does not determine role |
| Principal | Verified key record | Used as identity only after MAC matches |
| Key state/`verifyUntil` | Trusted key directory/KMS | Never accept state from request |
| Secrets K1/K2 | Secret manager, KMS/HSM, or controlled mount | Never present in HTTP requests/logs |

### Secret immutability invariant

During rotation, **K2 must be a genuinely new secret**, not merely an alias for K1 under a new name. Never overwrite K1 with K2 under the same `keyId=k1`: verifier caches may drift and produce node-dependent failures, while obscuring rollback/revocation boundaries.

A key record should include `createdAt`, `notBefore`, `state`, `signUntil`, `verifyUntil`, `credentialExpiresAt`, `issuerVersion` or generation number, and audit/owner metadata. Avoid letting the previous key become an “anonymous secret copy” sitting outside the key directory.

## 6. HMAC must sign key ID, nonce, and full request semantics

The illustrative `hmac-previous-key-v1` profile uses a single Authorization header:

```text
Authorization: HMAC-V1 client="<clientId>", keyid="<keyId>", ts="<unix-epoch-seconds>", nonce="<base64url-22>", sig="<base64url-43>"
```

The verifier enforces:

- `POST /v1/orders`, no query in this profile.
- Public Host `api.example.test` taken from trusted ingress.
- `Content-Type: application/json` and `Idempotency-Key` mandatory and signed.
- `client`/`keyid`/`ts`/`nonce` from **one** parsed Authorization auth-param string.
- `X-Signature` or `sig` is never included inside the canonical message.
- Body hash computed over **exact raw body bytes**, never parsing and re-serializing JSON.

Canonical text:

```text
hmac-previous-key-v1
POST
/v1/orders
host:api.example.test
content-type:application/json
idempotency-key:order-2026-001
environment:production
audience:orders-api
auth-scheme:hmac-v1
client:partner-17
keyid:k1
ts:<unix-seconds>
nonce:<22-char-base64url>
body-sha256:<base64url-sha256-exact-body>
```

**Byte-level rules:**

1. Lines in fixed order, separated by **LF `0x0A`**, no trailing newline.
2. Encode canonical text as **UTF-8 without BOM**; all auth-param metadata in this profile is restricted to ASCII.
3. Body digest = `SHA256(exactRawBodyBytes)`, Base64URL encoded without padding.
4. Tag = `HMAC-SHA256(secretOfExactKeyRef, UTF8(canonicalText))`; **32-byte** raw tag, **43-character** unpadded Base64URL.
5. Nonce is 16 CSPRNG raw bytes → 22-character unpadded Base64URL; strictly decode/re-encode to reject non-canonical pad bits.
6. `keyid` and `nonce` are **signed values**; never silently lowercase, trim, or alter their representation through a gateway.
7. `sig` is omitted from the canonical request to avoid a self-referential loop.

### Why sign key ID even if secrets K1 and K2 differ?

If an attacker alters `keyid="k1"` to `keyid="k2"` while keeping the old tag, the expected MAC with K2 **will differ**. Furthermore, the `keyid:k2` line also changes the canonical message, creating explicit domain binding between the HMAC and key identity.

Omitting the `keyid` line risks **key confusion** in cases of secret reuse, aliases, wrong key lookup, or legacy fallback. Do not treat “secrets usually differ” as an excuse to skip signing key identity.

### Signing the nonce is insufficient without storing nonces

Replaying the **exact** signed request within the timestamp window still yields a valid HMAC under K1. Only a **shared nonce store** blocks a second acceptance. If an attacker changes the nonce while keeping the old MAC, the MAC mismatches, whereas if a client holding K1/K2 re-signs a new nonce, that is a **new signed request** that still requires authorization/idempotency.

## 7. Designing the overlap window and hard deadline

A previous key can verify only when:

\[
notBefore\le serverNow<verifyUntil\quad\land\quad
serverNow<credentialExpiresAt\quad\land\quad state=PREVIOUS
\]

Do not blindly add ±300 seconds to `verifyUntil` simply because the request timestamp policy is ±300 seconds.

### Sample timeline with concrete timestamps

```text
T0  2026-11-28T00:00:00Z
    k1 transitions to PREVIOUS; k2 ACTIVE
    client must sign new requests with k2

T1  2026-11-28T00:01:59.999Z
    a k1 request with a valid MAC can still pass key policy
    if timestamp and nonce are valid

T2  2026-11-28T00:02:00.000Z
    k1 has reached verifyUntil; must REJECT (exclusive upper bound)

T3  after T2
    k1 never returns to the verified-key set;
    k2 remains ACTIVE or rotates onward to k3
```

### A request signed with k1 before T0 arriving after T2

**Reject.** A client-declared timestamp does not grant permission past hard key expiry. If an SLA requires accepting very old offline payloads, use a protocol/document with separate issuance-time proof or re-sign with the current credential rather than extending the previous verify window indefinitely.

### How long should the overlap window be?

There is no single number. Consider:

- Network latency, retry queues, batch processing, and clock synchronization;
- Number of offline clients, SDK upgrade progress, and speed of deploying the new key to every replica;
- Issuer-imposed credential lifetimes;
- Suspected key compromise timing and endpoint sensitivity.

Whether 2 minutes or 30 minutes, it is a **versioned risk decision with a deadline**. Keeping a previous key with no deadline just to “never return 401” is an anti-pattern.

### Time snapshot policy

The verifier should capture **one `serverNow` snapshot** for a request's key-state/freshness decisions. If a credential expires between verification and business commit, the profile must specify the **decision boundary**; in this example, key policy is decided at authentication time. Sensitive endpoints requiring “no commit after revocation” may need a recheck/fence at the transaction boundary, since a snapshot only guarantees validity at verify time.

## 8. Verification order with a previous key

```mermaid
flowchart TD
    A["Incoming HTTPS signed request"] --> B["Ingress rejects duplicate/ambiguous headers and framing"]
    B --> C["Parse HMAC-V1 scheme, client, keyId, ts, nonce, sig"]
    C --> D["Validate strict formats and timestamp window"]
    D --> E["Lookup exact KeyRef by env/audience/client/keyId"]
    E --> F{"Key state ACTIVE/PREVIOUS and within verifyUntil?"}
    F -- No --> X["Reject authentication; no nonce claim"]
    F -- Yes --> G["Build server canonical request incl keyId and nonce"]
    G --> H["HMAC with ONLY selected key's secret"]
    H --> I{"Full 32-byte MAC matches?"}
    I -- No --> X
    I -- Yes --> J["Atomic claim nonce in shared store without keyId namespace"]
    J --> K{"Fresh nonce and store available?"}
    K -- No --> X
    K -- Yes --> L["Authenticated principal from key record"]
    L --> M["Authorization + idempotency + transaction"]
```

Order matters:

- Input `clientId/keyId` is used only for **bounded key candidate lookup**; it is not the principal.
- A time-window prefilter using server `Clock` may run early, but the timestamp is not authenticated until the MAC matches.
- **Key lifecycle check** runs for that exact `KeyRef`; expired/revoked previous keys are rejected immediately.
- Compute only one expected MAC with the exact selected secret, **no try-all**.
- **Claim the nonce after HMAC**; recording it beforehand lets forged requests with invalid MACs occupy legitimate nonces.
- Side effects execute only after nonce claim and **authorization** succeed.

### HTTP response for an expired previous key

When k1 expires, the API can return a generic authentication error, for example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: HMAC-V1 realm="orders-api"
Cache-Control: no-store
Content-Type: application/json

{"error":"authentication_failed"}
```

If an API exposes a detailed `key_expired` code to authenticated clients via an appropriate channel, evaluate enumeration risks. Never expose other owners, secrets, expected MACs, key file paths, or nonce store states in public errors.

## 9. Java 17+ — previous key, current key, and HMAC verification

The following example focuses on **previous key** under a narrow profile, without implementing a real HTTP server or secret manager. Records and interfaces are separated to swap in database/KMS and Redis/SQL with matching contracts.

**Demo scenario:**

- Client signed with K1 before cutover, using `keyid=k1`.
- Post-cutover server keeps k1 in `PREVIOUS` until deadline T2, while k2 is `ACTIVE`.
- Server accepts k1 request during overlap, accepts new k2 request, blocks exact replay and nonce reuse across key IDs.
- Altering `keyid` while keeping signature → HMAC fails, no fallback.
- K1 valid HMAC but at exact T2 or revoked → rejected per policy, even with an unused nonce and valid timestamp.

### 9.1. Standalone Java code

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Arrays;
import java.util.Base64;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class PreviousKeyHmacV1 {
    private static final String CONTRACT = "hmac-previous-key-v1";
    private static final String ENV = "production";
    private static final String AUDIENCE = "orders-api";
    private static final String PUBLIC_HOST = "api.example.test";
    private static final String TARGET = "/v1/orders";
    private static final String CONTENT_TYPE = "application/json";
    private static final long WINDOW_SECONDS = 300L;
    // ±300s timestamp: TTL from earliest claim should span 2W + margin.
    private static final long NONCE_TTL_SECONDS = 605L;
    private static final long MAX_TIMESTAMP = 253402300799L;
    private static final Base64.Encoder B64 =
            Base64.getUrlEncoder().withoutPadding();

    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,63}");
    private static final Pattern IDEM =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,79}");
    private static final Pattern EPOCH =
            Pattern.compile("[1-9][0-9]{0,11}");
    private static final Pattern NONCE =
            Pattern.compile("[A-Za-z0-9_-]{22}");
    private static final Pattern TAG =
            Pattern.compile("[A-Za-z0-9_-]{43}");

    // Full match, one header with exactly five quoted auth-params.
    // Only scheme and parameter NAMES are case-insensitive.
    private static final Pattern AUTH = Pattern.compile(
            "(?i:HMAC-V1) (?i:client)=\"([A-Za-z0-9][A-Za-z0-9._-]{0,63})\", " +
            "(?i:keyid)=\"([A-Za-z0-9][A-Za-z0-9._-]{0,63})\", " +
            "(?i:ts)=\"([1-9][0-9]{0,11})\", " +
            "(?i:nonce)=\"([A-Za-z0-9_-]{22})\", " +
            "(?i:sig)=\"([A-Za-z0-9_-]{43})\"");

    private PreviousKeyHmacV1() {}

    public enum KeyState {
        PREPARED, ACTIVE, PREVIOUS, REVOKED
    }

    public record KeyRef(
            String environment, String audience,
            String clientId, String keyId) {}

    public record KeyRecord(
            KeyRef ref,
            String principal,
            KeyState state,
            Instant notBefore,
            Instant signUntil,
            Instant verifyUntil,
            Instant credentialExpiresAt,
            byte[] secret) {

        public KeyRecord {
            if (ref == null || principal == null || state == null ||
                    notBefore == null || signUntil == null ||
                    verifyUntil == null || credentialExpiresAt == null ||
                    secret == null || secret.length != 32 ||
                    !notBefore.isBefore(signUntil) ||
                    signUntil.isAfter(verifyUntil) ||
                    verifyUntil.isAfter(credentialExpiresAt)) {
                throw new IllegalArgumentException("Invalid key record");
            }
            secret = secret.clone();
        }

        @Override public byte[] secret() {
            return secret.clone();
        }

        public boolean maySign(Instant now) {
            return state == KeyState.ACTIVE &&
                    !now.isBefore(notBefore) &&
                    now.isBefore(signUntil) &&
                    now.isBefore(credentialExpiresAt);
        }

        public boolean mayVerify(Instant now) {
            return (state == KeyState.ACTIVE ||
                    state == KeyState.PREVIOUS) &&
                    !now.isBefore(notBefore) &&
                    now.isBefore(verifyUntil) &&
                    now.isBefore(credentialExpiresAt);
        }
    }

    public record Claims(
            String clientId, String keyId, String timestamp, String nonce) {}

    public record Parsed(Claims claims, byte[] receivedTag) {}

    // Constructed by a trusted HTTP adapter after cardinality/framing checks.
    public record Request(
            String method, String rawTarget, String publicHost,
            String contentType, String idempotencyKey, byte[] rawBody) {

        public Request {
            if (rawBody == null) {
                throw new IllegalArgumentException("Missing body");
            }
            rawBody = rawBody.clone();
        }

        @Override public byte[] rawBody() {
            return rawBody.clone();
        }
    }

    public interface KeyDirectory {
        Optional<KeyRecord> find(KeyRef ref);
    }

    public interface NonceStore {
        // Production: shared atomic insert-if-absent with durable TTL.
        boolean claim(String env, String audience, String authenticatedClient,
                      String nonce, long ttlSeconds);
    }

    public static String freshNonce(SecureRandom random) {
        byte[] bytes = new byte[16];
        random.nextBytes(bytes);
        return B64.encodeToString(bytes);
    }

    private static byte[] strictDecode(
            String text, Pattern grammar, int rawByteCount) {
        if (text == null || !grammar.matcher(text).matches()) {
            throw new IllegalArgumentException("Malformed Base64URL format");
        }
        final byte[] decoded;
        try {
            decoded = Base64.getUrlDecoder().decode(text);
        } catch (IllegalArgumentException badInput) {
            throw new IllegalArgumentException("Invalid Base64URL");
        }
        if (decoded.length != rawByteCount ||
                !B64.encodeToString(decoded).equals(text)) {
            throw new IllegalArgumentException("Noncanonical Base64URL");
        }
        return decoded;
    }

    private static long parseEpochSeconds(String text) {
        if (text == null || !EPOCH.matcher(text).matches()) {
            throw new IllegalArgumentException("Bad timestamp format");
        }
        long result = Long.parseLong(text);
        if (result > MAX_TIMESTAMP) {
            throw new IllegalArgumentException("Timestamp out of range");
        }
        return result;
    }

    private static void validateClaims(Claims c) {
        if (c == null || c.clientId() == null ||
                !ID.matcher(c.clientId()).matches() ||
                c.keyId() == null || !ID.matcher(c.keyId()).matches()) {
            throw new IllegalArgumentException("Bad client/key identity");
        }
        parseEpochSeconds(c.timestamp());
        strictDecode(c.nonce(), NONCE, 16);
    }

    private static void validateRequest(Request r) {
        if (r == null || !"POST".equals(r.method()) ||
                !TARGET.equals(r.rawTarget()) ||
                !PUBLIC_HOST.equals(r.publicHost()) ||
                !CONTENT_TYPE.equals(r.contentType()) ||
                r.idempotencyKey() == null ||
                !IDEM.matcher(r.idempotencyKey()).matches() ||
                r.rawBody().length == 0 ||
                r.rawBody().length > 16 * 1024) {
            throw new IllegalArgumentException("Bad signed request");
        }
    }

    public static Parsed parseAuthorization(String header) {
        // HTTP adapter must reject duplicate Authorization occurrences first.
        if (header == null || header.length() > 512) {
            throw new IllegalArgumentException("Bad Authorization header");
        }
        Matcher match = AUTH.matcher(header);
        if (!match.matches()) {
            throw new IllegalArgumentException("Bad auth-param syntax");
        }
        Claims claims = new Claims(
                match.group(1), match.group(2),
                match.group(3), match.group(4));
        validateClaims(claims);
        return new Parsed(
                claims, strictDecode(match.group(5), TAG, 32));
    }

    public static byte[] canonicalBytes(Request r, Claims c)
            throws GeneralSecurityException {
        validateRequest(r);
        validateClaims(c);
        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(r.rawBody());
        String canonical = String.join("\n",
                CONTRACT,
                "POST",
                TARGET,
                "host:" + r.publicHost(),
                "content-type:" + r.contentType(),
                "idempotency-key:" + r.idempotencyKey(),
                "environment:" + ENV,
                "audience:" + AUDIENCE,
                "auth-scheme:hmac-v1",
                "client:" + c.clientId(),
                "keyid:" + c.keyId(),
                "ts:" + c.timestamp(),
                "nonce:" + c.nonce(),
                "body-sha256:" + B64.encodeToString(digest));
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] computeTag(
            byte[] temporarySecret, Request r, Claims c)
            throws GeneralSecurityException {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(temporarySecret, "HmacSHA256"));
            return mac.doFinal(canonicalBytes(r, c));
        } finally {
            // Best-effort cleanup of this clone; JVM/provider may keep copies.
            Arrays.fill(temporarySecret, (byte) 0);
        }
    }

    private static boolean timestampOk(long t, long serverEpoch) {
        if (serverEpoch < 0 || serverEpoch > MAX_TIMESTAMP) {
            return false;
        }
        long delta = t - serverEpoch;
        return delta >= -WINDOW_SECONDS && delta <= WINDOW_SECONDS;
    }

    // For client/test only. Server never signs as external caller.
    public static String signForClient(
            KeyRecord signingKey, Request r,
            Claims c, Clock clientClock)
            throws GeneralSecurityException {
        if (signingKey == null || c == null ||
                !ENV.equals(signingKey.ref().environment()) ||
                !AUDIENCE.equals(signingKey.ref().audience()) ||
                !signingKey.ref().clientId().equals(c.clientId()) ||
                !signingKey.ref().keyId().equals(c.keyId()) ||
                !signingKey.maySign(clientClock.instant()) ||
                !timestampOk(parseEpochSeconds(c.timestamp()),
                             clientClock.instant().getEpochSecond())) {
            throw new IllegalArgumentException("Key not allowed to sign");
        }
        byte[] tag = computeTag(signingKey.secret(), r, c);
        return "HMAC-V1 client=\"" + c.clientId() +
                "\", keyid=\"" + c.keyId() +
                "\", ts=\"" + c.timestamp() +
                "\", nonce=\"" + c.nonce() +
                "\", sig=\"" + B64.encodeToString(tag) + "\"";
    }

    public static Optional<String> authenticate(
            Request incoming, String authorizationValue,
            Clock serverClock, KeyDirectory keys, NonceStore nonceStore)
            throws GeneralSecurityException {
        final Parsed parsed;
        try {
            parsed = parseAuthorization(authorizationValue);
            validateRequest(incoming);
        } catch (IllegalArgumentException badRequest) {
            return Optional.empty();
        }

        // Single serverNow snapshot for request freshness and key expiry.
        Instant now = serverClock.instant();
        long signedTs = parseEpochSeconds(parsed.claims().timestamp());
        if (!timestampOk(signedTs, now.getEpochSecond())) {
            return Optional.empty();
        }

        // Exact lookup: there is no "try current then previous" fallback.
        KeyRef ref = new KeyRef(
                ENV, AUDIENCE, parsed.claims().clientId(),
                parsed.claims().keyId());
        Optional<KeyRecord> found = keys.find(ref);
        if (found.isEmpty()) return Optional.empty();

        KeyRecord record = found.get();
        if (!ref.equals(record.ref()) ||
                record.principal() == null ||
                !record.mayVerify(now)) {
            return Optional.empty();
        }

        byte[] expected = computeTag(
                record.secret(), incoming, parsed.claims());
        if (!MessageDigest.isEqual(expected, parsed.receivedTag())) {
            return Optional.empty();
        }

        // Claim AFTER correct key + HMAC, but BEFORE business side effect.
        // Do NOT include keyId in replay namespace.
        final boolean fresh;
        try {
            fresh = nonceStore.claim(
                    ENV, AUDIENCE, record.ref().clientId(),
                    parsed.claims().nonce(), NONCE_TTL_SECONDS);
        } catch (RuntimeException storeUnavailable) {
            return Optional.empty(); // Fail closed.
        }
        if (!fresh) return Optional.empty();

        return Optional.of(record.principal()); // Authn; authz still required.
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        Instant cutover = Instant.parse("2026-11-28T00:00:00Z");
        Instant oldExpiry = cutover.plusSeconds(120);
        Clock beforeCutover = Clock.fixed(
                cutover.minusSeconds(10), ZoneOffset.UTC);
        Clock atCutover = Clock.fixed(cutover, ZoneOffset.UTC);
        Clock justBeforeExpiry = Clock.fixed(
                oldExpiry.minusMillis(1), ZoneOffset.UTC);
        Clock exactlyAtExpiry = Clock.fixed(
                oldExpiry, ZoneOffset.UTC);

        SecureRandom random = new SecureRandom();
        byte[] rawK1 = new byte[32];
        byte[] rawK2 = new byte[32];
        random.nextBytes(rawK1);
        random.nextBytes(rawK2);

        KeyRef refK1 = new KeyRef(ENV, AUDIENCE, "partner-17", "k1");
        KeyRef refK2 = new KeyRef(ENV, AUDIENCE, "partner-17", "k2");

        // A client snapshot before cutover was permitted to sign with k1.
        KeyRecord oldSigner = new KeyRecord(
                refK1, "svc:partner-17", KeyState.ACTIVE,
                cutover.minusSeconds(86400), cutover,
                oldExpiry, oldExpiry, rawK1);

        // Server snapshot after cutover permits only verifying k1.
        KeyRecord previous = new KeyRecord(
                refK1, "svc:partner-17", KeyState.PREVIOUS,
                cutover.minusSeconds(86400), cutover,
                oldExpiry, oldExpiry, rawK1);
        KeyRecord current = new KeyRecord(
                refK2, "svc:partner-17", KeyState.ACTIVE,
                cutover, cutover.plusSeconds(3600),
                cutover.plusSeconds(7200),
                cutover.plusSeconds(7200), rawK2);
        Arrays.fill(rawK1, (byte) 0);
        Arrays.fill(rawK2, (byte) 0);

        Map<KeyRef, KeyRecord> registry =
                Map.of(refK1, previous, refK2, current);
        KeyDirectory directory =
                ref -> Optional.ofNullable(registry.get(ref));

        // TEST ONLY: local set; no TTL, cross-process sharing or durability.
        Set<String> seen = ConcurrentHashMap.newKeySet();
        NonceStore nonces = (env, aud, client, nonce, ttl) ->
                seen.add(env + "|" + aud + "|" + client + "|" + nonce);

        Request request = new Request(
                "POST", TARGET, PUBLIC_HOST, CONTENT_TYPE,
                "order-2026-001",
                "{\"orderId\":\"O-42\",\"amountMinor\":120000}"
                        .getBytes(StandardCharsets.UTF_8));

        Claims oldClaims = new Claims(
                "partner-17", "k1",
                Long.toString(beforeCutover.instant().getEpochSecond()),
                freshNonce(random));
        String oldHeader = signForClient(
                oldSigner, request, oldClaims, beforeCutover);

        // The previous key verifies an already signed request in overlap.
        if (!"svc:partner-17".equals(authenticate(
                request, oldHeader, atCutover, directory, nonces)
                .orElse(null))) {
            throw new AssertionError("Previous-key verification failed");
        }

        // The previous record is not allowed to SIGN new requests.
        if (previous.maySign(beforeCutover.instant()) ||
                previous.maySign(atCutover.instant())) {
            throw new AssertionError("Previous key signed a new request");
        }

        // Exact replay of oldHeader is rejected even though the MAC is valid.
        if (authenticate(request, oldHeader, atCutover,
                directory, nonces).isPresent()) {
            throw new AssertionError("Previous-key replay accepted");
        }

        // A fresh request from the CURRENT key is accepted.
        Claims newClaims = new Claims(
                "partner-17", "k2",
                Long.toString(atCutover.instant().getEpochSecond()),
                freshNonce(random));
        String newHeader = signForClient(
                current, request, newClaims, atCutover);
        if (!"svc:partner-17".equals(authenticate(
                request, newHeader, atCutover, directory, nonces)
                .orElse(null))) {
            throw new AssertionError("Current key rejected");
        }

        // Reusing nonce across key versions must NOT reset the replay gate.
        Claims crossVersionReuse = new Claims(
                "partner-17", "k2", newClaims.timestamp(),
                oldClaims.nonce());
        String crossVersionHeader = signForClient(
                current, request, crossVersionReuse, atCutover);
        if (authenticate(request, crossVersionHeader, atCutover,
                directory, nonces).isPresent()) {
            throw new AssertionError("Nonce reuse across keys accepted");
        }

        // Fresh, unclaimed old-key request to isolate MAC and expiry tests.
        Claims freshOldClaims = new Claims(
                "partner-17", "k1", oldClaims.timestamp(),
                freshNonce(random));
        String freshOldHeader = signForClient(
                oldSigner, request, freshOldClaims, beforeCutover);

        // Changing explicit keyId k1 to k2 cannot fall back to K1.
        String relabeled = freshOldHeader.replace(
                "keyid=\"k1\"", "keyid=\"k2\"");
        if (authenticate(request, relabeled, atCutover,
                directory, nonces).isPresent()) {
            throw new AssertionError("KeyId confusion accepted");
        }

        // Previous key passes just BEFORE its hard deadline.
        if (!"svc:partner-17".equals(authenticate(
                request, freshOldHeader, justBeforeExpiry,
                directory, nonces).orElse(null))) {
            throw new AssertionError("Previous key rejected before expiry");
        }

        // Another VALID old MAC with a nonce not yet claimed.
        Claims deadlineProbe = new Claims(
                "partner-17", "k1", oldClaims.timestamp(),
                freshNonce(random));
        String deadlineHeader = signForClient(
                oldSigner, request, deadlineProbe, beforeCutover);
        if (authenticate(request, deadlineHeader, exactlyAtExpiry,
                directory, nonces).isPresent()) {
            throw new AssertionError("Expired previous key accepted");
        }

        // Revocation overrides a deadline that has not yet passed.
        KeyRecord revokedPrevious = new KeyRecord(
                refK1, "svc:partner-17", KeyState.REVOKED,
                cutover.minusSeconds(86400), cutover,
                oldExpiry, oldExpiry, previous.secret());
        KeyDirectory afterRevoke = ref ->
                Optional.ofNullable(Map.of(
                        refK1, revokedPrevious,
                        refK2, current).get(ref));
        if (authenticate(request, deadlineHeader, atCutover,
                afterRevoke, nonces).isPresent()) {
            throw new AssertionError("Revoked previous key accepted");
        }

        // A missing key is rejected; no scan or trial of other secrets.
        String unknownIdHeader = deadlineHeader.replace(
                "keyid=\"k1\"", "keyid=\"unknown\"");
        if (authenticate(request, unknownIdHeader, atCutover,
                directory, nonces).isPresent()) {
            throw new AssertionError("Unknown key ID accepted");
        }

        System.out.println("Previous key HMAC policy: PASS");
    }
}
```

### 9.2. Behaviors demonstrated by the code

- `KeyState.PREVIOUS` means the record **can verify**, whereas `maySign` **never returns true**. The transition occurs in **K1's metadata**, without turning K1 into K2.
- `KeyRef` includes **environment + audience + clientId + keyId**; each request looks up one record. There is no `findAnyKeyMatchingSignature()`.
- `KeyRecord.mayVerify(now)` evaluates against the **server `Clock.instant()`**, with exclusive upper bounds; it never uses `Claims.timestamp` to extend a key's lifetime.
- The `Authorization` parser is a strict full-match profile with **one** `keyid`/`nonce`, rejecting extra or missing syntax. The HTTP adapter must still reject multiple occurrences of the header itself.
- 16-byte CSPRNG nonce → 22 Base64URL chars; 32-byte HMAC-SHA256 signature → 43 chars; both decode/re-encode canonically.
- `canonicalBytes` binds `keyid`, nonce, timestamp, and signed HTTP semantics. `MessageDigest.isEqual` compares **32 raw tag bytes**.
- `NonceStore` uses a namespace **excluding key ID**, preventing `k2` from refreshing a nonce already claimed by `k1`.
- `main` tests previous-key overlap, current key, replay, cross-key nonce reuse, key ID tampering, before/exact expiry, revocation, and unknown key. Cases use **fresh, unclaimed nonces** when isolating failure reasons.
- Key bytes in the demo come from `SecureRandom` as fixtures; **no real secrets** are hardcoded. `Arrays.fill` only reduces clone lifetime and does not promise full zeroization inside JVM/JCA.

### 9.3. Production requirements beyond this demo

This code is **pedagogical logic** only and does not connect to an HTTP server, secret manager, Redis, or database. For a real system, you must add:

1. A trusted HTTP adapter handling HTTP/1.1/2/3, duplicate `Authorization`, `Host`/`:authority`, framing, content encoding, raw target/body, and header limits.
2. `KeyDirectory` integrated with KMS/secret manager and the lifecycle source of truth; only pre-provisioned keys can be looked up; caches must support revocation/invalidation.
3. `NonceStore.claim` must be **atomic, shared, and sufficiently durable** across replicas/regions, with verified TTL and fail-closed on errors.
4. Key material delivered via least-privilege secret injection; never log raw keys or full `Authorization` headers, and never share a tenant's secret with another tenant.
5. Backend authorization based on the verified principal and actual resource/tenant; idempotency ledger/transactions protecting against duplicate logical operations.
6. Endpoints with high-risk side effects need rate limiting, body size limits, timeouts, KMS outage handling, auditing, and lockout policies.

**Never use the `ConcurrentHashMap` in `main` as a production nonce store:** it is not shared across JVMs, lacks TTL/durability, and does not protect against replay across failovers.

## 10. Previous key and replay protection during rotation

An observer replays a pre-cutover request carrying `k1`, timestamp `t`, nonce `N`, and tag `S1`. If K1 is PREVIOUS and before `verifyUntil`, **the HMAC is still valid**. To block replay, the verifier needs the **nonce store** as usual.

### Nonce scope should not be split by key version

This profile chooses:

```text
replayScope = (
    environment,
    audience,
    authenticatedClientId,
    nonce
)
```

**Do not** include `keyId` in the replay namespace when uniqueness across rotation is desired. If a client signs the same nonce N with both K1 and K2, it must count as **one used nonce** in that scope, not two independent processing opportunities.

Nonce identity uses the **exact canonical Base64URL text** or uniquely represented raw bytes; never lowercase, truncate, or guess-decode.

### Atomic claim, not GET then SET

Illustrative Redis command:

```redis
SET replay:<encoded-scope>:<nonce> 1 NX EX 605
```

`NX` and `EX` must execute within **the same atomic claim operation** over an appropriate consistency domain. SQL can use a **unique constraint** on `(environment,audience,clientId,nonce)` inside a transaction; **GET then SET** creates a race when two verifiers process the same request.

If Redis replication/failover loses an acknowledged key, a replay could be accepted again. Therefore evaluate durability/consistency in the real topology rather than just seeing `SET NX EX` in code.

### TTL from timestamp window, not key overlap

With request timestamp `t` accepted within a symmetric window `±W`:

\[
now-W\le t\le now+W
\]

A timestamp can be valid from `now=t-W` to `now=t+W` — a total span of **`2W`**. A fixed nonce TTL from claim time needs to cover at least **`2W + safetyMargin`** if the policy keeps that window.

For example, with `W=300s`, the lab TTL is `605s` with a 5-second margin in a simple setting. In practice, account for clock skew, Redis TTL resolution, replication/failover, and network delay.

**Do not set TTL to 120 seconds just because the previous key expires in 120 seconds.** Nonce retention and key lifecycle serve different goals; when scoped across K1/K2, another valid request can use the current key long after the previous key retires.

### Both replay gate and key-state check must fail closed

- K1 REVOKED → reject **before** nonce claim.
- K1 PREVIOUS, bad MAC → reject, **do not claim nonce**.
- K1 PREVIOUS, valid MAC, duplicate nonce → reject replay.
- Store timeout or uncertain claim outcome → do not execute side effects.
- K2 ACTIVE with a nonce N already used under K1 → reject if policy scope requires one nonce per client.

## 11. Retries, idempotency, and the previous key

A `201 Created` response lost after backend commit can trigger a client retry. If the initial attempt used `k1` and the retry uses `k2`:

```text
Logical operation:
    Idempotency-Key = order-2026-001
    business payload = {"orderId":"O-42","amountMinor":120000}

Attempt A:
    keyid=k1, timestamp=T1, nonce=N1, tag=HMAC(K1,M1)

Attempt B:
    keyid=k2, timestamp=T2, nonce=N2, tag=HMAC(K2,M2)

Same logical operation; different signed HTTP attempts.
```

The K2 request **has a fresh nonce and fresh MAC**, so it passes the replay gate. The backend must still use a **stable `Idempotency-Key`** bound to authenticated principal/tenant/operation/fingerprint so it does not create a second order.

| Issue | Control mechanism |
|---|---|
| Attacker replays **exact** k1 request | Nonce store rejects (while k1 is still verified) |
| Client re-signs same operation with k2 | Idempotency ledger recognizes the same logical operation |
| K1 expired before client received K2 | Reject authentication; client needs provisioning/rotation |
| K2 valid, but caller lacks permission on the order | Authorization denies |
| K1 compromised | Revoke K1 early; previous-key overlap does not mitigate exposure |
| K2 request carries a different body with the same idempotency key | Fingerprint conflict; do not silently return the old result |

### Should the previous key be used for automatic retries?

Do not let the SDK auto-downgrade to `k1` on every `401`; a `401` can stem from a stale timestamp, canonical mismatch, revoked key, or wrong owner. If clients repeatedly fall back to K1, rotation never finishes and can be steered via injected errors. Roll back only when **the operator/issuer has verified K1 is still safe and policy allows it**, bounded by time and audited.

## 12. Multiple replicas/regions: previous keys easily become stale keys

One verifier may keep K1 as `PREVIOUS` in cache while the key directory already marked it `REVOKED`. Another verifier refreshes sooner; someone holding K1 sees pass/fail depending on routing.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client / possible attacker with K1
    participant G as Gateway
    participant V1 as Verifier A (fresh state)
    participant V2 as Verifier B (stale cache)
    participant K as Key lifecycle source of truth
    K-->>V1: k1 REVOKED
    K-->>V2: Refresh delayed: k1 PREVIOUS
    C->>G: Signed request keyid=k1
    G->>V1: Routed request
    V1-->>G: Reject revoked key
    C->>G: Another signed request keyid=k1
    G->>V2: Routed request
    V2-->>G: Risk: old key accepted if no revocation barrier
    Note over V1,V2: Need bounded cache freshness / invalidation / quarantine
```

### Hazards to guard against

| Scenario | Consequence | Control |
|---|---|---|
| Verifier A has K2, B has not loaded K2 | New clients get sporadic 401s | Provision all verifiers before client cutover |
| B caches K1 PREVIOUS after emergency revoke | K1 remains usable at B | Revocation propagation, cache invalidation, quarantine/fail-closed |
| Restoring an old key directory backup | REVOKED K1 resurrects | Versioned/tombstoned revoke state, restore checks |
| Multi-region clock skew | One region still sees before `verifyUntil` | Clock health, drift alarms, readiness policy |
| KMS timeout during lookup | Unknown key state | Fail closed; never fall back arbitrarily to “known previous” |
| K1/K2 secrets overwritten under same key ID | Some nodes pick wrong bytes | Immutable `KeyRef` mapping; new key gets new ID |
| Regions have independent nonce stores | Same request accepted in two regions | Consistent nonce claim domain or fail closed |
| Traffic rerouted to a stale replica | Reverts to revoked previous key | Drain/remove stale node from load balancer |

**Comparing `verifyUntil` against the server clock** eliminates K1 after the deadline even if a state-update job did not run. However, it **does not replace revocation propagation** when K1 must be blocked **before** the deadline.

### Clock drift near the deadline

If `verifyUntil=00:02:00Z`, replica A reads `00:02:00.100Z`, and B reads `00:01:59.700Z`, B may still accept K1. Use time synchronization, monitor offsets, and apply a conservative policy when clocks are unhealthy; **do not claim `Clock.systemUTC()` provides perfectly synchronized time across machines**.

## 13. Gateway, HTTP parser, and key-selection confusion

HMAC previous-key verification is only safe if verifier and backend agree on the **exact signed data**.

| Input/behavior | Risk | Response |
|---|---|---|
| Two `Authorization` headers | One hop picks first, another picks last | Reject duplicates at ingress |
| Two `keyid` auth-params | Parsers differ on first vs last key ID | Reject via strict full grammar |
| `keyid` and `KEYID` | Auth-param names are case-insensitive, so duplicate | Reject |
| `keyid="k2"`, MAC computed with K1 | Verifier “falls back” to previous key | No fallback; reject MAC |
| Overly long/invalid Key ID | Lookup DoS / injection | Strict ASCII grammar/length |
| Client sends `X-Key-File: ...` | Remote secret path selection | Never use; secret source is server-provisioned |
| Gateway strips Authorization | Key ID/nonce/tag missing | Reject / fix route |
| Public→internal Host rewrite | MAC of public Host mismatches | Trusted original authority |
| Path/query rewrite | Verifier and backend act on different resources | Clear signing target and route semantics |
| JSON body reserialization | Raw body digest differs | Hash exact incoming body bytes |
| HTTP/2 `:authority` differs from HTTP/1.1 Host | Audience/key scope may diverge | Reject ambiguity |
| Client-forged `X-Forwarded-Host` | Causes wrong audience lookup | Strip/overwrite at trusted ingress |
| Automatic redirect | Forwards old auth to new host | Never forward cross-origin; re-sign after confirmation |
| Proxy retries exact POST request | Same nonce/tag | Replay gate rejects; SDK retries with idempotency |
| Backend accepts forged principal header | Bypasses key state/HMAC | Trust identity only from trusted verifier/hop |
| Ingress skips credential expiry check | Backend assumes “gateway authed” despite staleness | Enforce at designated trust boundary and protect internal path |

### Should `previousKeyId` be sent in the request so the server can look it up?

**Not under this profile.** The client sends **only the single `keyid`** actually used to sign the request. Do not send both `currentKeyId` and `previousKeyId` asking the server to choose. “Previous” is a **server-controlled state in the key directory**, not a privilege requested via header.

### Do not leak the previous secret via debugging

To troubleshoot rotation, log **filtered key ID and status** (or a hash/reference), request trace ID, and internal failure reason. Never log shared secrets, full `Authorization`, raw expected HMAC tags, bodies with PII, or key-store paths. Even though key ID is not a secret, combining client ID + key ID + timestamp can reveal rotation schedules or customer identity.

## 14. Previous key runbook: cutover, retire, and rollback

### Step 1 — Provision K2 first

- Generate an **independent 32-byte CSPRNG** secret for K2 per HMAC-SHA256 policy; use a secret manager/KMS/HSM with proper permissions.
- Create a new `KeyRef(...,k2)`, never overwriting `k1`; mark it `PREPARED`.
- Distribute metadata/secret to all verifiers; check owner/audience/algorithm policy and proxy infrastructure.
- Set `verifyUntil` on `k1` per overlap policy without exceeding `credentialExpiresAt`.

### Step 2 — Enable K2 then cut over clients

- Transition `k2` to `ACTIVE` in the key directory.
- Run a client canary signing with K2 through gateways and multiple verifiers; verify HMAC, nonce, and backend authorization.
- Once ready, switch clients to sign new requests with `k2`; previous record `k1` transitions to `PREVIOUS`.
- Older queued requests must fall within the verify-only window or be re-signed with K2 where possible.

### Step 3 — Monitor previous traffic

Monitor `hmac_verified_by_key{k1}`, `hmac_verified_by_key{k2}`, `key_state_rejected` errors, `MAC mismatch`, `nonce replay`, client/region versions, queue age, and remaining deadline. **Never extend the deadline indefinitely** to accommodate an un-updated client.

### Step 4 — End the overlap

- At `verifyUntil`, all verifiers must reject K1; do not wait on a millisecond-exact scheduled job if verification code already enforces the deadline.
- Update state to `REVOKED/EXPIRED`, invalidate caches, check failovers/backups, and protect audit logs.
- Remove K1 from active verification paths; handle key material per secret retention and destruction policies.

### Step 5 — Rollback only when safe

If K2 rollout hits a technical defect:

- Before K1 is revoked, you may decide to revert the signer to K1 **within the permitted window** after risk evaluation and approval. Each request is re-signed with a new nonce/timestamp; never reuse tags.
- Never “resurrect” K1 once marked `REVOKED` due to compromise; replace with `K3` if K2 is unusable.
- Never let verifiers/SDKs auto-fall back on unexplained `401`s.
- During rollback, ensure key states across all verifiers and SDK deployment policies are consistent so no node interprets the same key ID as a different secret.

### Emergency previous-key compromise

When evidence shows K1 is exposed, **terminate overlap immediately**: revoke K1 at the source of truth, invalidate/quarantine caches, audit requests verified with K1, migrate clients still relying on K1 to K2/K3, assess committed side effects, and scrub logs/backups containing the key.

**A nonce store cannot stop someone holding K1 from creating fresh nonces and fresh MACs.** A valid previous key represents real request-signing capability, so minimizing how long it stays accepted is a core security objective.

## 15. Previous key test matrix

| Test | Input/condition | Expected |
|---|---|---|
| K1 ACTIVE before cutover | Client signs K1, valid timestamp | Signs/verifies |
| K2 PREPARED | Request signed with K2 before activation | Reject key state |
| K1 moves to PREVIOUS | Previously signed K1 request arrives in overlap | Verifies if other checks pass |
| K1 PREVIOUS used for new signing in SDK | `maySign` when `state=PREVIOUS` | Reject signing policy |
| K2 ACTIVE after cutover | New request signed with K2 | Verifies |
| Previous 1 ms before cutoff | `ServerNow = verifyUntil - 1ms` | May verify |
| Previous exactly at `verifyUntil` | `ServerNow = verifyUntil` | **Reject** |
| Previous past `verifyUntil` | `ServerNow > deadline` | Reject |
| PREVIOUS but `credentialExpiresAt` earlier | `ServerNow >= expiresAt` | Reject |
| K1 REVOKED mid-overlap | K1 HMAC valid and fresh nonce | Reject before claim |
| Same key ID, secret overwritten | K1 mapping bytes replaced | Detect; use new key ID for new secret |
| K1 relabeled as K2 | Retain K1 tag | Reject; no fallback |
| K2 bad tag | Expected MAC with K2 mismatches | Reject; do not try K1 |
| Unknown key ID | `keyid=does-not-exist` | Reject |
| Key ID from another owner | A's K1 presented as B's key | Reject scoped lookup |
| Sandbox key ID on production | Different scope | Reject |
| Orders key ID on refunds | Different audience | Reject |
| Two `keyid` auth-params | Duplicate in Authorization | Parser rejects |
| Duplicate Authorization headers | Multiple occurrences | Ingress rejects |
| Non-canonical nonce/signature | Bad Base64URL pad bits, padding, or size | Reject |
| Timestamp too old/future | Outside `±W` | Reject even if K1 not expired |
| Exact replay of K1 request | Same timestamp/nonce/tag | Shared nonce store rejects |
| K1 nonce N reused with K2 | Re-signed K2 tag keeping N | Reject when nonce is scoped across versions |
| Nonce store unavailable | Timeout/uncertain claim | Fail closed |
| Two replicas claim same N | Two concurrent attempts | At most one atomic claim passes |
| Two-region eventual replication | Both regions accept N | Test exposes race and forces consistency policy |
| Uneven K2 rollout | Region B lacks K2 | Must detect before client switch |
| Stale cache after K1 revoke | One verifier still sees PREVIOUS | Must not keep serving risky requests |
| Backdated signed timestamp | K1 expired per `serverNow` | **Reject**; do not use `ts` to extend |
| Gateway rewrites Host/URI/body | Signed semantics altered | HMAC mismatch or reject |
| Gateway tries another key on error | K2 bad tag, server tries K1 | Test must catch bypass/fallback |
| Business retry with K2 | Stable `Idempotency-Key`, fresh nonce/tag | Ledger prevents duplicate side effect |
| Valid HMAC but wrong tenant | Principal A calls resource B | Authn passes; authz denies |
| K1 compromised | Holder of K1 signs fresh nonce | Emergency revoke; previous overlap does not protect |
| Distinct error responses per key | Attacker enumerates key state | Response policy hides key existence |

### Writing tests that isolate root causes

When testing an expired key, **pick a K1 nonce that has never been claimed and a timestamp still inside the window**; replaying an already-used request might reject for duplicate nonce rather than proving expiry logic works.

When testing a changed key ID, use a **fresh nonce** while both K1 and K2 are still verifiable by state; if the request fails due to key revocation, the test has not proven `keyId` binding inside the HMAC.

When testing cross-version nonces, compute a **fresh signature with K2** using a **nonce already claimed under K1** for the same authenticated principal/audience. If the store key includes `keyId`, the test will expose the split namespaces.

### Four test levels

1. **Unit:** `Clock.fixed`, key lifecycle `maySign/mayVerify`, timestamp/nonce/signature parsers, canonical HMAC full tag, exact deadline boundaries.
2. **Integration:** K1/K2 key directory states, cache invalidation, atomic/TTL nonce store, secret manager, key owner checks.
3. **E2E:** client signs requests through proxy/gateway to verifier and backend; verify raw Host/target/headers/body, authz/idempotency.
4. **Chaos:** KMS outage, stale replica caches, cross-region network partition, key directory/nonce failover, and key revocation under active traffic.

**STEP 4 of this module is documentation-only; the test code in this lesson represents goals for learners to execute, not already-executed proof that a production system is safe.**

## 16. Hands-on exercise: Previous key for Orders API

Context: `orders-api` receives HMAC-signed `POST /v1/orders` from `partner-17`; multiple Java verifier replicas sit behind an API gateway alongside a key directory/KMS and a shared nonce store. The system is preparing to transition `k1` to previous key when `k2` becomes current key. Timestamp window is `±300s`. A create-order command may be retried by the client after a lost response.

Implement and explain:

1. **Build the threat model:** attacker replays a signed K1 request, client leaks K1, replica caches old key state, and gateway rewrites metadata. Distinguish replay from a brand-new request signed by an attacker holding K1.
2. **Design `KeyRef`:** `(environment,audience,clientId,keyId)`, immutable secret mapping, owner/principal, PREPARED/ACTIVE/PREVIOUS/REVOKED, `signUntil`/`verifyUntil`/`credentialExpiresAt`.
3. **Choose overlap:** set T0/T1/T2 with a hard deadline, never infinite; ensure a K1 request signed before cutover arriving after expiry is rejected.
4. **Specify wire format:** single Authorization `HMAC-V1` containing client/keyid/ts/nonce/sig, strict 22/43-char Base64URL, signed method/URI/Host/Content-Type/Idempotency-Key/raw body.
5. **Write the Java client:** before T0 signs with K1, after T0 signs with K2; each HTTP attempt generates a fresh nonce/timestamp; never auto-downgrades if K2 errors.
6. **Write the Java verifier:** reads server `Clock.instant()`, looks up one exact `KeyRef`, checks `mayVerify`, computes HMAC-SHA256 over canonical bytes of the actual received request, and compares raw full tags via `MessageDigest.isEqual`.
7. **Test previous key:** K1 verifies during overlap, K1 cannot sign per policy, expired/revoked key rejects even with valid MAC.
8. **Test key confusion:** change `keyid=k1` to `k2` keeping tag, client B claims client A's K1, K2 wrong tag; zero fallback cases.
9. **Replay protection:** 16-byte CSPRNG / 22-char nonce, atomic claim after MAC, TTL spanning the timestamp window, and namespace not split by `keyId`.
10. **Concurrency testing:** two verifiers receive the same request/nonce concurrently, ensuring at most one nonce claim; test network partitions/failover.
11. **Cutover/rollback:** provision K2 to all replicas before signer, monitor K1 traffic, retire on deadline; approved rollback only when K1 is not compromised/revoked.
12. **Proxy/gateway:** duplicate Authorization, Host/authority mismatch, path/query rewrite, JSON body reserialization, forged forwarded headers, and backend bypass.
13. **Retry and idempotency:** K1 request created order then response lost; retry K2 with fresh nonce/tag but stable `Idempotency-Key` → no second order created.
14. **Authorization:** `partner-17` with valid HMAC under previous/current key still **cannot** manipulate another tenant's order if policy denies it.

**Completion criteria:** prove the path **explicit keyId → scoped previous/current record → server-clock lifetime policy → canonical HMAC verification → atomic nonce claim across versions → authenticated principal → authorization/idempotency**. Zero cases where **a bad MAC is rescued by previous-key fallback**, zero previous keys accepted **after the hard deadline**, and zero out-of-scope clients/tenants able to use K1.

---

## Key Takeaways

In `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, **Previous key** is the shared secret version **prior to the current key**, remaining verifiable only during a **finite rotation overlap** when actively permitted by policy. It is **not a backup key to probe when the current key's HMAC fails**. Use the signed key ID in the canonical request to **look up one exact `KeyRef`**, validate `PREVIOUS` state and deadline against the **server clock**, verify HMAC-SHA256 with **exact secret K1**, and only then **atomically claim the nonce** and return the principal. Once expired or revoked, **reject even if the tag is valid**. Safe rotation also requires rolling out K2 before the signer, a version-consistent nonce store, proxy/gateway controls, retry idempotency, secret protection, and **independent resource authorization**.
