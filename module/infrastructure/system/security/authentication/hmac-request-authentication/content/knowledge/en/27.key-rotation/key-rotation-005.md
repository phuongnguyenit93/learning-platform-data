# Dual verification: verifying both old and new keys concurrently during HMAC rotation

**Dual verification** in **key rotation** is the phase during which a service **allows requests to be verified using two valid credential versions**, typically the **old key** and the **new key**, over a controlled transition interval. The goal is to let clients gradually migrate to the new secret while legitimate requests continue to be accepted, without service disruption and without disabling HMAC authentication.

This lesson belongs to the **Key rotation** chapter of module **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION**. The module scope covers designing HTTP request authentication with **HMAC and a shared secret**, signing a **canonical request** containing method, URI, and signed headers/body; verifying signatures, preventing replay with timestamps/nonces, managing key rotation, testing proxies/gateways, and distinguishing **authentication** from **authorization**. The direct topic of this lesson is **dual verification at the verifier**: permitting **two currently valid key IDs**, while for **each individual request selecting only the exact key it declared and signed with**.

> **Critical invariant:** “Accepting requests signed with the old key **or** the new key” does **not** mean “try all secrets until one matches”. Under a contract with `keyId`, the verifier looks up **one exact record** by `(audience, authenticated-scope-client, keyId)`, checks that record's state/time/scope, and computes the HMAC. Unknown, revoked, expired, or bad-signature requests **must never fall back to another key**.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain dual verification, the **overlap window**, and the difference between **dual-key acceptance** and “verifying two keys on a single request”.
2. Design **old/new credential records** with `keyId`, distinct secrets, `ACTIVE/RETIRING/REVOKED` states, validity windows, and scope by audience/client/route.
3. Select the secret using the **signed key ID** instead of brute-forcing across every secret or falling back to a default secret.
4. Plan a rollout of **provision → activate new key → dual verification → client cutover → retire/revoke old key**, with readiness checks and safe rollback.
5. Maintain **one nonce replay namespace for the same client/audience** while key IDs change; check TTL against the signed timestamp.
6. Analyze in-flight requests, clock skew, stale key caches, revocation propagation, multi-region setups, and KMS outages.
7. Write a Java 17 example using `Mac`/`MessageDigest.isEqual`, a two-version keyring, timestamps/nonces, and tests for replay across rotation.
8. Distinguish valid key authentication from **business authorization** and **idempotency** when a client retries with the new secret.

## 2. What does dual verification actually verify?

Suppose `partner-42` holds two credentials:

| Attribute | Old credential | New credential |
| --- | --- | --- |
| Client ID | `partner-42` | `partner-42` |
| Key ID | `key-2026-11` | `key-2026-12` |
| Secret | Secret A, kept confidential | Secret B **distinct from** A, kept confidential |
| Audience | `payments-api` | `payments-api` |
| Algorithm | `HmacSHA256` | `HmacSHA256` |
| State during overlap | `RETIRING` or `ACTIVE` | `ACTIVE` |
| Verify | Permitted during grace period | Permitted |
| Signing new requests on client | Should stop after cutover | Preferred |

Un-updated client A may send:

~~~http
POST /v1/payments?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-42
X-Key-Id: key-2026-11
X-Timestamp: 1795831200
X-Nonce: 00112233445566778899aabbccddeeff
X-Content-SHA256: <lowercase-hex-sha256-body>
X-Signature: <base64-hmac-sha256-tag-using-secret-A>

{"orderId":"ord-123","amount":50000}
~~~

Updated client B sends:

~~~http
POST /v1/payments?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-42
X-Key-Id: key-2026-12
X-Timestamp: 1795831201
X-Nonce: ffeeddccbbaa99887766554433221100
X-Content-SHA256: <lowercase-hex-sha256-body>
X-Signature: <base64-hmac-sha256-tag-using-secret-B>

{"orderId":"ord-123","amount":50000}
~~~

Items in `<...>` are placeholders, not real wire values. Each request uses a **consistent key ID/secret** with a distinct timestamp and nonce. The verifier can authenticate both requests **if each satisfies all policies**, yet two requests for the same business action must not necessarily create **two payments**: authorization and idempotency must be handled separately.

### 2.1. Three easily confused meanings of “dual verification”

| Interpretation | Matches this lesson? | Explanation |
| --- | --- | --- |
| **A single API accepts signatures from two active key versions.** | **Yes** | Both key IDs belong to the client/audience's allowed set during overlap. |
| **Every request must carry two signatures and both must be valid.** | No | That is a different **dual-signature / multi-signature protocol**, not standard key rotation. |
| **A request declares key A, and the server tries A, B, C until a tag matches.** | **No** | Violates signed key ID binding, creates fallback/downgrade paths, and widens blast radius. |

In certain **legacy protocols lacking key IDs**, a system may test **at most two fixed candidate keys during migration** under strict policy for the same client/scope. That is a **compatibility exception** requiring its own protocol version, bounded window, timing/CPU testing, and early retirement; never silently turn on `try-all-secrets` for a contract that already has `X-Key-Id`.

### 2.2. Why two independent secrets are necessary

Rotation is meaningful only when the **new key material genuinely differs from the old key material**. If two different key IDs point to the same secret, changing `keyId` does not reduce exposure from the old key. Even during temporary alias migrations using the same secret, recognize that it is **not yet full cryptographic rotation**, and key ID must still be inside the canonical input to prevent swapping aliases across policies.

## 3. Threat model during the overlap period

During dual verification, the system **temporarily accepts two credentials**, which can expand the surface:

~~~mermaid
flowchart TD
    A["Client provisioned with secret A or B"] --> R["HTTP signed canonical request"]
    R --> V["Verifier selects exact (clientId, keyId)"]
    V --> O["Old ACTIVE / RETIRING"]
    V --> N["New ACTIVE"]
    O --> M["Old secret HMAC + key policy"]
    N --> P["New secret HMAC + key policy"]
    M --> T["Timestamp + atomic nonce + authz"]
    P --> T
    X["Attacker steals old secret"] --> Y["Signs new requests with old key during overlap"]
    Y --> O
~~~

If an attacker already holds the **old secret**, they can generate new requests with valid timestamps and nonces **as long as the old key continues to be accepted**. Thus dual verification is an **availability measure for planned rotation**, **not** a safe way to extend the life of a key that **has been compromised**.

| Scenario | Risk | Mitigation |
| --- | --- | --- |
| Planned rotation, old secret unexposed | Old requests still arrive while clients update. | Short overlap, strict state and deadline control. |
| Old secret exposed | Attacker still signs new HMACs with old secret. | **Revoke immediately**; do not keep planned overlap. |
| Old key revoked, cache stale | A verifier still sees the key as ACTIVE. | Invalidation/revoke barrier, SLA monitoring, fail closed when uncertain. |
| Signed key ID can be altered | Switches to a key with a different policy. | Sign client ID/key ID/audience in canonical and verify exact key. |
| Gateway/region lacks new key | New-key requests get inconsistent 401s. | Provision-before-use; readiness/version barrier, traffic gating. |
| Nonce cache partitioned by key ID | Same nonce gets re-accepted under new key. | Scope nonces by **(audience, authenticated client ID, nonce)**. |
| Repeated rotations reuse key IDs | Policy, cache, and audit ambiguity; risk of wrong secret. | Immutable IDs/versions; never reuse revoked key IDs. |

## 4. Signing contract: key ID must be in the canonical request

For study and testing, this lesson defines **HMAC-DUAL-VERIFY-V1**. This is an **illustrative profile** for one API, not a universal HTTP HMAC RFC.

| Component | Specification |
| --- | --- |
| Method | `POST`, case-sensitive in canonical. |
| Raw target | `/v1/payments?currency=VND`; preserve the exact path/query the backend executes. |
| Audience | `payments-api`, derived from server policy, never trusting caller-sent `X-Audience`. |
| Client ID | `partner-42`, `X-Client-Id` header occurring exactly once. |
| Key ID | `key-2026-11` or `key-2026-12`, `X-Key-Id` header occurring exactly once. |
| Signing algorithm | `HmacSHA256` per server policy; reject arbitrary algorithm headers. |
| Timestamp | Canonical ASCII Unix epoch seconds, `[1-9][0-9]{0,18}`. |
| Freshness | `now-300 <= ts <= now+60`, evaluated against **server clock**, inclusive. |
| Nonce | 16 random CSPRNG bytes, 32 lowercase hex characters. |
| Body digest | SHA-256 over actually received body bytes, 64 lowercase hex characters. |
| Signature | HMAC-SHA256 **full 32-byte tag**, basic padded Base64, **44 ASCII characters**, trailing `=`. |
| Key lookup | Exact `(environment, audience, claimedClientId, signedKeyId)`. |
| Nonce claim | After valid HMAC, atomically by `(audience, authenticatedClientId, nonce)`, **never by key ID**. |

Canonical request when signing with the old key:

~~~text
HMAC-DUAL-VERIFY-V1
POST
/v1/payments?currency=VND
audience:payments-api
x-client-id:partner-42
x-key-id:key-2026-11
x-timestamp:1795831200
x-nonce:00112233445566778899aabbccddeeff
content-type:application/json
x-content-sha256:<sha256-of-original-body-bytes>
~~~

When signing with the new key, change the **`x-key-id` line to the new key ID**, use the **new secret**, a fresh timestamp/nonce, and recompute the HMAC. Canonical lines are joined by **LF (`0x0A`)**, **UTF-8** encoded, with **no trailing LF**.

### 4.1. Why not sign the raw signature itself?

`X-Signature` holds the HMAC output and therefore **must not** be placed inside the canonical input: that would create a circular reference. The client signs **security metadata fields** (especially client ID, key ID, timestamp, and nonce) together with request method/URI/body, and passes the encoded tag in a header.

### 4.2. Key ID is not an authenticated identity

Before HMAC verification, `X-Client-Id` and `X-Key-Id` are only **lookup hints**. The verifier fetches the secret using that locator after validating format, without **yet asserting** who sent the request. Only once active key policy and HMAC tag pass is the client ID trusted for claiming the nonce, checking authorization, and managing idempotency.

### 4.3. Why not try the old key when the new-key tag fails?

Suppose a request declares `key-2026-12` while its tag was computed with secret A of `key-2026-11`. If the verifier tries to “rescue” the request by trying secret A:

- The policy “new key ID requires new secret” is no longer enforced.
- Fallback code could continue accepting the old secret past its deadline or revocation.
- Accurate visibility into whether clients have truly cut over is lost.
- A registry-wide loop risks matching a secret from the wrong audience or client.
- CPU grows with key count, creating timing/enumeration signals and DoS risk.

**Right approach:** look up exact `key-2026-12`; if the tag mismatches, **reject**. Do not try A.

## 5. Planning the overlap between old and new keys

A safe planned rotation typically follows these milestones:

~~~mermaid
sequenceDiagram
    participant O as Rotation controller
    participant K as Key registry/KMS
    participant V as Verifier fleet
    participant C as Client signer
    O->>K: Provision B, keyId=key-2026-12, STAGED
    K-->>V: Distribute B + policy, still STAGED
    V-->>O: Readiness attest by config/version
    O->>K: Activate B with conditional state transition
    O-->>C: Permit signing new requests with B (cutover)
    par Overlap
        C->>V: Request key-2026-11 (old, still valid)
        C->>V: Request key-2026-12 (new, still valid)
    end
    O->>C: Stop signing new requests with A; wait in-flight/grace
    O->>K: Retire/revoke A after deadline
    V-->>O: Monitor zero/low old-key usage, revocation propagation
~~~

### 5.1. Phases and recommended states

| Phase | Old key | New key | Client signer | Verifier |
| --- | --- | --- | --- | --- |
| 0. Before rotation | `ACTIVE` | Does not exist | Signs A | Verifies A |
| 1. Provision/stage | `ACTIVE` | `STAGED` | Signs A | Verifies A; **rejects B** |
| 2. Activate new | `ACTIVE` | `ACTIVE` | May start signing B | Accepts A or B per **signed key ID** |
| 3. Client cutover | `RETIRING` | `ACTIVE` | Signs **new** requests with B; curtails A | Accepts A for in-flight, accepts B |
| 4. Old verify cutoff | `REVOKED` or expired | `ACTIVE` | Signs B only | **Rejects A**, verifies B |
| 5. Post-rotation | No longer valid | `ACTIVE` | Uses B only | No fallback to A |

The state name `RETIRING` is a choice of this lesson; some systems only have `ACTIVE`/`REVOKED` plus a deadline. Regardless of model, separate **client permission to sign new requests** from **server permission to continue verifying the old key for in-flight traffic**.

### 5.2. Sample timeline and grace period

Suppose:

~~~text
P (pastWindow)           = 300 seconds
F (futureTolerance)      = 60 seconds
M (safety margin)        = 10 seconds
Client final old signing = 2026-11-28 03:00:00 UTC
Old verification cutoff  = 2026-11-28 03:07:00 UTC  (example)
~~~

A **7-minute** grace here is an example for a system with a confirmed SLA; **do not** assume every system only needs 7 minutes. Account for client clock skew, queue/network delays, gateway retries, system load, batch workers, max request age, rate limits, customer communication, and retry successability.

When a client signs `ts=03:00:00`, under the freshness contract it can be accepted until `03:05:00` (aside from verifier policy). Yet clients may have slight clock drift or last-send may differ from last-sign, so **verify cutoff** must reflect real operational contracts rather than an arbitrary formula.

**Never** extend overlap if the old key is suspected exposed: in an incident, revoke promptly and require signing with a safe key once distributed, accepting that retries or business reconciliation may be needed.

### 5.3. Do not change the HMAC algorithm at the same time unless necessary

Changing secret/key ID is rotation. Simultaneously changing `HmacSHA256`, URI normalization, Base64 encoding, or the signed-header set is a separate **protocol migration** that is hard to debug. Keep the canonical version/algorithm stable during dual verification, maintain shared A/B test vectors, and rotate only key ID/secret; if a protocol change is mandatory, use a **versioned contract** and an independent rollout, never “try every algorithm until one matches”.

## 6. Verifier keyring: two valid versions, one key per request

Consider the key registry:

~~~text
KeyLocator = (prod, payments-api, partner-42, key-2026-11)
    state = RETIRING
    verifyAllowedUntil = cutoff
    secretRef = internal-key-A

KeyLocator = (prod, payments-api, partner-42, key-2026-12)
    state = ACTIVE
    activeFrom = activated-at
    secretRef = internal-key-B
~~~

**Never** accept `secretRef` from an HTTP client such as a self-declared file path or KMS ARN. `kid` is only validated and mapped through a server-controlled registry.

~~~mermaid
flowchart TD
    R["HTTP request + signed clientId, kid, ts, nonce"] --> P["Strict parse, reject duplicate security headers"]
    P --> I["Select audience/route from server policy"]
    I --> L["Exact lookup (env,audience,clientId,kid)"]
    L --> K{"Key record?"}
    K -->|Unknown / registry unavailable| X["Reject / fail closed"]
    K -->|Found| S{"ACTIVE/RETIRING + time + scope?"}
    S -->|No| X
    S -->|Yes| C["Canonical request including exact signed kid"]
    C --> M["HMAC with secret of exact key record"]
    M --> V{"Full tag matches?"}
    V -->|No| X
    V -->|Yes| T{"Signed ts fresh + nonce atomic claim?"}
    T -->|No| X
    T -->|Yes| A["Authenticated identity -> authorization + idempotency"]
~~~

### 6.1. Pick the exact key from the start

In code:

~~~java
KeyLocator locator = new KeyLocator(
    serverEnvironment,
    serverAudience,
    requestClaimedClientId,
    requestSignedKeyId
);
KeyRecord selected = trustedRegistry.lookup(locator);

if (selected == null || !selected.canVerifyAt(serverNow)) {
    return REJECT;
}

byte[] expected = hmacSha256(
    selected.secret(), canonicalRequestBytes
);
return fullTagMatches(expected, suppliedTag) ? NEXT_CHECK : REJECT;
~~~

**Never** swap `selected` to secret A after HMAC with B fails. Likewise, never let the same `kid` map to two different secrets across replicas without versioning.

### 6.2. Supporting legacy requests without a key ID

If forced to serve a legacy protocol:

1. Establish a **separate scheme/version** for legacy; do not mix it with V1 having `kid`.
2. Permit **at most a tiny, fixed key set belonging to the same client/audience** during grace.
3. Consider computing all candidate MACs before deciding, rather than short-circuiting on the first match, to reduce match-position leakage—while still evaluating I/O, message length, and the whole pipeline without promising strict end-to-end constant time.
4. Enforce CPU limits, rate limiting, and a legacy acceptance duration; set a retirement deadline.
5. Never widen probing to every client's secrets, and never fall back to an unscoped/default key.

Once signed `X-Key-Id` is fully deployed, **never** let the legacy branch run when a client omits `X-Key-Id` to downgrade.

## 7. Nonce replay guard must be shared across both key IDs

A common bug in dual verification is building the nonce key like this:

~~~text
WRONG:
    nonceKey = audience + clientId + keyId + nonce

CORRECT for this contract:
    nonceKey = encodeTuple(audience, authenticatedClientId, nonce)
~~~

Suppose a request using the old key with nonce `N` was accepted. Later, a sender (capable of signing with the new key) generates **a different HMAC tag** while **reusing `N`**. If the nonce store includes `keyId` in its namespace, the new key gets an empty slot and can claim `N` again. Scoped by `(audience,clientId,nonce)`, the second attempt **must be rejected** within the retention window.

**Note:** an attacker who does not know the new secret **cannot re-sign** the request to change `kid`; however, a buggy client, multi-instance client, or attacker holding both keys can construct a new request with the same nonce. Nonce design should not rely on assumptions about who holds which secret.

### 7.1. Timestamp, nonce, and signed freshness

The example contract uses:

~~~text
P = pastWindowSeconds    = 300
F = futureTolerance      = 60
M = safetyMargin         = 10

fresh(ts, now) := now - P <= ts <= now + F
~~~

Timestamp `ts` is **signed epoch seconds**, and `now` comes from the **verifier server clock**. A request with `ts` can be fresh from `now=ts-F` to `now=ts+P`, spanning **P+F=360 seconds**.

The nonce record must be retained at least until after:

~~~text
expiresAt >= signedTimestamp + P + M
~~~

or using a conservative **relative TTL** at claim time:

~~~text
TTL = P + F + M = 370 seconds
~~~

Do not use a TTL of `P=300` from the earliest possible claim: the nonce could vanish while the request is still fresh. The nonce store needs **conditional atomic insert** (e.g., Redis `SET key 1 NX PX 370000` or a SQL unique insert), must not evict/delete early, and must not lose records across failover beyond the durability SLA.

### 7.2. Choosing namespaces in multi-tenant services

With credentials scoped by client and audience, this lesson's nonce key is `(audience, authenticatedClientId, nonce)`. If a system has tenant-specific identities or multiple trust domains, partition further **based on the authenticated identity**, never adding `kid` casually to reset replay history during rotation.

### 7.3. Authentication differs from business idempotency

A client retrying a payment intent after a timeout should:

~~~text
Same Idempotency-Key: kept unchanged (and signed in canonical).
New timestamp: newly generated within server time window.
New nonce: generated via CSPRNG for the retry request.
New HMAC: re-signed with the currently active credential.
~~~

The replay guard only prevents reusing the **nonce**, whereas **idempotency** prevents **double side effects** when the client changes nonce/key ID on retry. A dual-verification implementation does not by itself provide exactly-once payments.

## 8. Key state, validity, and revocation during overlap

A verifier policy:

~~~text
acceptCredential(key, serverVerificationInstant) =
    state IN {ACTIVE, RETIRING}
    AND environment/audience/clientId/kid match selected locator
    AND allowedAlgorithm == HmacSHA256
    AND allowedMethod/route match this request
    AND activeFrom <= serverVerificationInstant
    AND serverVerificationInstant < expiresAt
    AND NOT revoked
~~~

**Key validity is evaluated at server verification time**, never at the client's signed timestamp, to prevent resurrecting revoked/expired keys with backdated requests.

### 8.1. Why can RETIRING still verify?

During overlap, clients have been instructed to **stop signing new requests** with A, yet requests signed with A before cutover may sit in queues, encounter network delays, or be retried by proxies. Allowing `RETIRING` to verify for a **bounded** interval makes transitions less error-prone. This is a conditional policy, not a mandatory property of every system.

### 8.2. When must you REVOKE immediately?

If the old key shows signs of **compromise**, continued verification under the old key lets an attacker sign new requests. Planned grace should therefore be **shortened or terminated** per incident policy. Never use `RETIRING` to delay revocation just to avoid 401s.

### 8.3. Never reuse a key ID after revocation

A revoked key ID must preserve a **tombstone/audit** per retention; never assign an old ID to another secret or roll back a registry snapshot turning `REVOKED → ACTIVE`. Such inconsistency causes key confusion, cache staleness, and broken forensics.

### 8.4. Never evaluate ACTIVE expiry using the signed timestamp

Suppose the old key expires at `2026-11-28T03:07:00Z`. If a request carries signed timestamp `03:06:59` but arrives at the server at `03:07:01`, the verifier **rejects** per key validity even though the timestamp is still fresh. Evaluating `signedTs < expiresAt` instead would let someone holding the old secret keep sending requests with stale timestamps inside the freshness window after the key was deactivated.

## 9. Java 17: dual-key verifier with exact key ID, HMAC, and replay

The example below is a single file **`DualVerificationExample.java`**, using only the Java 17 standard library. It includes:

- Two **distinct** random secrets, key IDs `key-2026-11` and `key-2026-12`.
- Registry with states `STAGED → ACTIVE → RETIRING → REVOKED`; read-only snapshot records, state transitions via conditional map operations in the demo.
- Signer signing method, raw target, audience, client/key ID, timestamp, nonce, content type, and body SHA-256.
- Verifier performing **exact lookup of signed kid**, checking state/time, full 32-byte HMAC tag, and freshness, then atomically claiming the nonce by **audience/client/nonce**.
- Tests for concurrent old/new active keys, old ID with new secret's tag, unknown/revoked keys, body tampering, cross-client impersonation, nonce replay across rotation, clock boundaries, registry/nonce outages, and **8 concurrent requests** sharing a nonce across two key IDs.

**This is a pedagogical single-JVM example.** `KeyRegistry` and `NonceStore` lack persistent storage/distributed consensus. Production requires trusted ingress, a secret manager/KMS/HSM, a shared atomic nonce store, TTLs, auditing, authorization, idempotency, and a replication/failover policy.

### 9.1. Complete program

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
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.Callable;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicBoolean;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class DualVerificationExample {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final String ENV = "prod";
    private static final String AUD = "payments-api";
    private static final String CLIENT = "partner-42";
    private static final String METHOD = "POST";
    private static final String TARGET = "/v1/payments?currency=VND";
    private static final String TYPE = "application/json";
    private static final String OLD = "key-2026-11";
    private static final String NEW = "key-2026-12";
    private static final long PAST = 300L;
    private static final long FUTURE = 60L;
    private static final long MARGIN = 10L;

    enum State { STAGED, ACTIVE, RETIRING, REVOKED }

    enum Result {
        VERIFIED, MALFORMED, STALE_TIMESTAMP, UNKNOWN_KEY,
        KEY_NOT_ACTIVE, BAD_SIGNATURE, REPLAY, STORE_UNAVAILABLE
    }

    record Locator(
        String environment, String audience, String clientId, String keyId
    ) {}

    record KeyRecord(
        Locator locator, byte[] secret, State state,
        Instant activeFrom, Instant expiresAt
    ) {}

    record Request(
        String method, String target, String clientId, String keyId,
        String timestamp, String nonce, String contentType,
        String bodySha256, String signature, byte[] body
    ) {}

    static final class KeyRegistry {
        private final ConcurrentHashMap<Locator, KeyRecord> keys =
            new ConcurrentHashMap<>();
        private volatile boolean available = true;

        void register(KeyRecord record) {
            if (keys.putIfAbsent(record.locator(), record) != null) {
                throw new IllegalStateException(
                    "Never overwrite a registered key ID");
            }
        }

        // Demo local atomic state transition; not distributed CAS.
        // A revoked key ID may never be revived by an old snapshot.
        boolean transition(Locator loc, State expected, State target) {
            AtomicBoolean updated = new AtomicBoolean(false);
            keys.computeIfPresent(loc, (k, old) -> {
                if (old.state() != expected) {
                    return old;
                }
                boolean allowed = switch (expected) {
                    case STAGED -> target == State.ACTIVE
                        || target == State.REVOKED;
                    case ACTIVE -> target == State.RETIRING
                        || target == State.REVOKED;
                    case RETIRING -> target == State.REVOKED;
                    case REVOKED -> false;
                };
                if (!allowed) {
                    return old;
                }
                updated.set(true);
                return new KeyRecord(old.locator(), old.secret(),
                    target, old.activeFrom(), old.expiresAt());
            });
            return updated.get();
        }

        KeyRecord lookup(Locator loc) {
            if (!available) {
                throw new IllegalStateException("Key store unavailable");
            }
            return keys.get(loc);
        }

        void setAvailable(boolean value) {
            available = value;
        }
    }

    // ONLY within one JVM; no replication, TTL cleanup, or durability.
    static final class NonceStore {
        private final ConcurrentHashMap<String, Long> expiryByKey =
            new ConcurrentHashMap<>();
        private volatile boolean available = true;

        void setAvailable(boolean value) {
            available = value;
        }

        boolean claim(String audience, String client, String nonce,
                long now, long expiry) {
            if (!available) {
                throw new IllegalStateException("Nonce store unavailable");
            }
            if (expiry <= now) {
                return false;
            }
            // Length-prefixed tuple: no ambiguous delimiters and NO kid.
            String scope =
                audience.length() + ":" + audience +
                client.length() + ":" + client +
                nonce.length() + ":" + nonce;
            AtomicBoolean created = new AtomicBoolean(false);
            expiryByKey.compute(scope, (key, previous) -> {
                if (previous != null && previous > now) {
                    return previous;
                }
                created.set(true);
                return expiry;
            });
            return created.get();
        }
    }

    static byte[] secret() {
        byte[] bytes = new byte[32];
        RANDOM.nextBytes(bytes);
        return bytes;
    }

    static String nonce() {
        byte[] bytes = new byte[16];
        RANDOM.nextBytes(bytes);
        return HexFormat.of().formatHex(bytes);
    }

    static boolean validId(String value) {
        return value != null &&
            value.matches("[a-z0-9][a-z0-9-]{0,39}");
    }

    static Long timestamp(String text) {
        if (text == null ||
            !text.matches("[1-9][0-9]{0,18}")) {
            return null;
        }
        try {
            return Long.parseLong(text);
        } catch (NumberFormatException overflow) {
            return null;
        }
    }

    static boolean fresh(long signedTs, long serverNow) {
        try {
            return signedTs >= Math.subtractExact(serverNow, PAST)
                && signedTs <= Math.addExact(serverNow, FUTURE);
        } catch (ArithmeticException overflow) {
            return false;
        }
    }

    static String sha256Hex(byte[] data)
            throws GeneralSecurityException {
        return HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(data));
    }

    static byte[] hmacSha256(byte[] secret, String canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(
            canonical.getBytes(StandardCharsets.UTF_8));
    }

    static String canonical(Request r, String actualBodyHash) {
        if (r == null || !METHOD.equals(r.method())
            || !TARGET.equals(r.target())
            || !TYPE.equals(r.contentType())
            || !validId(r.clientId())
            || !validId(r.keyId())
            || timestamp(r.timestamp()) == null
            || r.nonce() == null
            || !r.nonce().matches("[0-9a-f]{32}")
            || actualBodyHash == null
            || !actualBodyHash.matches("[0-9a-f]{64}")) {
            throw new IllegalArgumentException(
                "Invalid HMAC-DUAL-VERIFY-V1 fields");
        }
        return String.join("\n",
            "HMAC-DUAL-VERIFY-V1",
            r.method(), r.target(),
            "audience:" + AUD,
            "x-client-id:" + r.clientId(),
            "x-key-id:" + r.keyId(),
            "x-timestamp:" + r.timestamp(),
            "x-nonce:" + r.nonce(),
            "content-type:" + r.contentType(),
            "x-content-sha256:" + actualBodyHash);
    }

    static byte[] strictSignature(String encoded) {
        // HMAC-SHA256 full 32B -> padded Basic Base64 44 characters.
        if (encoded == null ||
            !encoded.matches("[A-Za-z0-9+/]{43}=")) {
            return null;
        }
        try {
            byte[] bytes = Base64.getDecoder().decode(encoded);
            if (bytes.length != 32 ||
                !Base64.getEncoder().encodeToString(bytes)
                    .equals(encoded)) {
                return null;
            }
            return bytes;
        } catch (IllegalArgumentException bad) {
            return null;
        }
    }

    static Request sign(
            byte[] secret, String kid, Clock signingClock,
            String nonce, byte[] body) throws GeneralSecurityException {
        String ts =
            Long.toString(signingClock.instant().getEpochSecond());
        String digest = sha256Hex(body);
        Request unsigned = new Request(
            METHOD, TARGET, CLIENT, kid, ts, nonce,
            TYPE, digest, "", body.clone());
        String signature = Base64.getEncoder().encodeToString(
            hmacSha256(secret, canonical(unsigned, digest)));
        return new Request(
            METHOD, TARGET, CLIENT, kid, ts, nonce,
            TYPE, digest, signature, body.clone());
    }

    static Result verify(
            Request r, KeyRegistry registry,
            NonceStore nonces, Clock clock)
            throws GeneralSecurityException {
        if (r == null || r.body() == null
            || r.body().length > 65536
            || !validId(r.clientId())
            || !validId(r.keyId())) {
            return Result.MALFORMED;
        }
        Long ts = timestamp(r.timestamp());
        byte[] supplied = strictSignature(r.signature());
        if (ts == null || supplied == null) {
            return Result.MALFORMED;
        }
        Instant verifiedAt = clock.instant();
        long now = verifiedAt.getEpochSecond();
        if (!fresh(ts, now)) {
            return Result.STALE_TIMESTAMP;
        }

        final String message;
        try {
            String computedDigest = sha256Hex(r.body());
            if (!computedDigest.equals(r.bodySha256())) {
                return Result.BAD_SIGNATURE;
            }
            message = canonical(r, computedDigest);
        } catch (IllegalArgumentException invalid) {
            return Result.MALFORMED;
        }

        // Claimed client ID + signed kid are only lookup hints until
        // the MAC validates. No attempt to try other keys on mismatch.
        Locator locator =
            new Locator(ENV, AUD, r.clientId(), r.keyId());
        final KeyRecord key;
        try {
            key = registry.lookup(locator);
        } catch (IllegalStateException outage) {
            return Result.STORE_UNAVAILABLE;
        }
        if (key == null) {
            return Result.UNKNOWN_KEY;
        }
        if (!locator.equals(key.locator())
            || !(key.state() == State.ACTIVE
                 || key.state() == State.RETIRING)
            || key.secret() == null
            || key.secret().length < 32
            || key.activeFrom() == null
            || key.expiresAt() == null
            || verifiedAt.isBefore(key.activeFrom())
            || !verifiedAt.isBefore(key.expiresAt())) {
            return Result.KEY_NOT_ACTIVE;
        }

        byte[] expected = hmacSha256(key.secret(), message);
        if (expected.length != 32 ||
            !MessageDigest.isEqual(expected, supplied)) {
            return Result.BAD_SIGNATURE;
        }

        final long expiresAt;
        try {
            expiresAt = Math.addExact(ts,
                Math.addExact(PAST, MARGIN));
        } catch (ArithmeticException overflow) {
            return Result.STALE_TIMESTAMP;
        }
        // Replay namespace deliberately omits kid across rotation.
        try {
            return nonces.claim(AUD, r.clientId(), r.nonce(),
                    now, expiresAt)
                ? Result.VERIFIED : Result.REPLAY;
        } catch (IllegalStateException outage) {
            return Result.STORE_UNAVAILABLE; // fail closed.
        }
    }

    static Request changeKeyIdWithoutResigning(
            Request r, String changedKid) {
        return new Request(
            r.method(), r.target(), r.clientId(), changedKid,
            r.timestamp(), r.nonce(), r.contentType(),
            r.bodySha256(), r.signature(), r.body());
    }

    static Request changeClientWithoutResigning(
            Request r, String changedClient) {
        return new Request(
            r.method(), r.target(), changedClient, r.keyId(),
            r.timestamp(), r.nonce(), r.contentType(),
            r.bodySha256(), r.signature(), r.body());
    }

    static Request changeBodyWithoutResigning(
            Request r, byte[] body) {
        return new Request(
            r.method(), r.target(), r.clientId(), r.keyId(),
            r.timestamp(), r.nonce(), r.contentType(),
            r.bodySha256(), r.signature(), body);
    }

    static void require(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    static void rfc4231TestVector() throws Exception {
        byte[] key = new byte[20];
        Arrays.fill(key, (byte) 0x0b);
        String expected =
            "b0344c61d8db38535ca8afceaf0bf12" +
            "b881dc200c9833da726e9376c2e32cff7";
        require(expected.equals(
            HexFormat.of().formatHex(hmacSha256(key, "Hi There"))),
            "HMAC-SHA256 RFC 4231 vector");
    }

    public static void main(String[] args) throws Exception {
        rfc4231TestVector();
        Instant t0 = Instant.parse("2026-11-28T02:00:00Z");
        Clock beforeOverlap = Clock.fixed(t0, ZoneOffset.UTC);
        Clock overlap = Clock.fixed(
            t0.plusSeconds(300), ZoneOffset.UTC);

        byte[] oldSecret = secret();
        byte[] newSecret = secret();
        byte[] body =
            "{\"orderId\":\"ord-123\",\"amount\":50000}"
                .getBytes(StandardCharsets.UTF_8);
        Locator oldLoc = new Locator(ENV, AUD, CLIENT, OLD);
        Locator newLoc = new Locator(ENV, AUD, CLIENT, NEW);
        KeyRegistry registry = new KeyRegistry();
        registry.register(new KeyRecord(
            oldLoc, oldSecret, State.ACTIVE,
            t0.minusSeconds(3600), t0.plusSeconds(7200)));
        registry.register(new KeyRecord(
            newLoc, newSecret, State.STAGED,
            t0.plusSeconds(300), t0.plusSeconds(14400)));

        // Valid MAC under STAGED key must NOT pass verification.
        Request staged = sign(
            newSecret, NEW, beforeOverlap, nonce(), body);
        require(verify(staged, registry, new NonceStore(),
                beforeOverlap) == Result.KEY_NOT_ACTIVE,
            "STAGED must not be accepted");

        // Old key works before and during overlap.
        Request oldBefore = sign(
            oldSecret, OLD, beforeOverlap, nonce(), body);
        require(verify(oldBefore, registry,
                new NonceStore(), beforeOverlap) == Result.VERIFIED,
            "Old key before cutover must verify");

        // Simulated control plane: new key provisioned/readiness complete.
        require(registry.transition(
                newLoc, State.STAGED, State.ACTIVE),
            "New key must activate exactly once");
        require(!registry.transition(
                newLoc, State.STAGED, State.ACTIVE),
            "Second state transition must not overwrite");
        require(registry.transition(
                oldLoc, State.ACTIVE, State.RETIRING),
            "Old key enters verification grace period");

        Request oldDuring = sign(
            oldSecret, OLD, overlap, nonce(), body);
        Request newDuring = sign(
            newSecret, NEW, overlap, nonce(), body);
        NonceStore shared = new NonceStore();
        require(verify(oldDuring, registry,
                shared, overlap) == Result.VERIFIED,
            "Dual acceptance: old key in RETIRING");
        require(verify(newDuring, registry,
                shared, overlap) == Result.VERIFIED,
            "Dual acceptance: new key in ACTIVE");

        // Show wire contract but DO NOT send HTTP.
        HttpRequest sample = HttpRequest.newBuilder(
                URI.create("https://api.example.test" + TARGET))
            .header("Content-Type", newDuring.contentType())
            .header("X-Client-Id", newDuring.clientId())
            .header("X-Key-Id", newDuring.keyId())
            .header("X-Timestamp", newDuring.timestamp())
            .header("X-Nonce", newDuring.nonce())
            .header("X-Content-SHA256", newDuring.bodySha256())
            .header("X-Signature", newDuring.signature())
            .POST(HttpRequest.BodyPublishers.ofByteArray(
                newDuring.body()))
            .build();
        require(METHOD.equals(sample.method()),
            "HTTP sample method");

        // Exact nonce replay under same key.
        require(verify(oldDuring, registry,
                shared, overlap) == Result.REPLAY,
            "Old key exact replay must fail");

        // Critical: same client/audience/nonce under a DIFFERENT key
        // remains a replay even when tag and signed kid are both new.
        Request sameNonceNewKey = sign(
            newSecret, NEW, overlap, oldDuring.nonce(), body);
        require(verify(sameNonceNewKey, registry,
                shared, overlap) == Result.REPLAY,
            "Rotation must not reset claimed nonce history");

        // Claim old kid, sign tag with new secret: must NOT try all keys.
        Request wrongSecretForOldId = sign(
            newSecret, OLD, overlap, nonce(), body);
        require(verify(wrongSecretForOldId, registry,
                new NonceStore(), overlap) == Result.BAD_SIGNATURE,
            "Old kid + new secret is NOT a valid fallback");

        // Tamper signed kid while keeping old signature: no fallback.
        Request alteredKid =
            changeKeyIdWithoutResigning(oldDuring, NEW);
        require(verify(alteredKid, registry,
                new NonceStore(), overlap) == Result.BAD_SIGNATURE,
            "Unsigned change of kid must fail HMAC");

        // Unknown kid must fail even when signed with a known secret.
        Request unknownKid = sign(
            oldSecret, "key-2026-99", overlap, nonce(), body);
        require(verify(unknownKid, registry,
                new NonceStore(), overlap) == Result.UNKNOWN_KEY,
            "Unknown kid must never try old/new by trial");

        // Caller cannot impersonate another client by rewriting ID.
        Request changedClient =
            changeClientWithoutResigning(newDuring, "partner-77");
        require(verify(changedClient, registry,
                new NonceStore(), overlap) == Result.UNKNOWN_KEY,
            "Cross-client key lookup must not borrow partner-42 key");

        // Tampered body must be rejected without consuming nonce.
        Request untaken = sign(
            newSecret, NEW, overlap, nonce(), body);
        byte[] corrupt = untaken.body().clone();
        corrupt[0] ^= 1;
        NonceStore bodyGuard = new NonceStore();
        require(verify(changeBodyWithoutResigning(untaken, corrupt),
                registry, bodyGuard, overlap)
                == Result.BAD_SIGNATURE,
            "Body tampering must fail");
        require(verify(untaken, registry,
                bodyGuard, overlap) == Result.VERIFIED,
            "Bad MAC must not burn nonce");

        // Test timestamp freshness boundaries using the new active key.
        for (long offset : new long[] {-300L, +60L}) {
            Clock signedClock = Clock.offset(
                overlap, Duration.ofSeconds(offset));
            Request boundary = sign(
                newSecret, NEW, signedClock, nonce(), body);
            require(verify(boundary, registry, new NonceStore(),
                    overlap) == Result.VERIFIED,
                "Inclusive timestamp boundary " + offset);
        }
        for (long offset : new long[] {-301L, +61L}) {
            Clock signedClock = Clock.offset(
                overlap, Duration.ofSeconds(offset));
            Request outside = sign(
                newSecret, NEW, signedClock, nonce(), body);
            require(verify(outside, registry, new NonceStore(),
                    overlap) == Result.STALE_TIMESTAMP,
                "Reject timestamp boundary " + offset);
        }

        // Concurrent claims across BOTH key versions, same nonce:
        // one passes even though valid signatures use different keys.
        NonceStore contested = new NonceStore();
        String contestedNonce = nonce();
        ExecutorService pool = Executors.newFixedThreadPool(8);
        CountDownLatch ready = new CountDownLatch(8);
        CountDownLatch release = new CountDownLatch(1);
        List<Future<Result>> results = new ArrayList<>();
        try {
            for (int i = 0; i < 8; i++) {
                Request signed = (i % 2 == 0)
                    ? sign(oldSecret, OLD, overlap,
                        contestedNonce, body)
                    : sign(newSecret, NEW, overlap,
                        contestedNonce, body);
                results.add(pool.submit((Callable<Result>) () -> {
                    ready.countDown();
                    release.await();
                    return verify(signed, registry, contested, overlap);
                }));
            }
            ready.await();
            release.countDown();
            int verified = 0;
            int replays = 0;
            for (Future<Result> f : results) {
                Result result = f.get();
                if (result == Result.VERIFIED) {
                    verified++;
                } else if (result == Result.REPLAY) {
                    replays++;
                } else {
                    throw new AssertionError(
                        "Unexpected concurrent result: " + result);
                }
            }
            require(verified == 1 && replays == 7,
                "Exactly one of 8 same-nonce requests may pass");
        } finally {
            release.countDown();
            pool.shutdownNow();
        }

        // Old key's verification time window is independent of ts.
        Clock atOldExpiry = Clock.fixed(
            t0.plusSeconds(7200), ZoneOffset.UTC);
        Request lateOld = sign(
            oldSecret, OLD, atOldExpiry, nonce(), body);
        require(verify(lateOld, registry,
                new NonceStore(), atOldExpiry)
                == Result.KEY_NOT_ACTIVE,
            "Old key expires at exclusive expiresAt");

        // Revoke old; all old-key requests fail even when HMAC is valid.
        require(registry.transition(
                oldLoc, State.RETIRING, State.REVOKED),
            "Old key must be revocable");
        require(!registry.transition(
                oldLoc, State.REVOKED, State.ACTIVE),
            "Revoked key must never be reactivated");
        require(verify(oldDuring, registry,
                new NonceStore(), overlap)
                == Result.KEY_NOT_ACTIVE,
            "Revoked old key must not be accepted");
        Request newAfterRevoke = sign(
            newSecret, NEW, overlap, nonce(), body);
        require(verify(newAfterRevoke, registry,
                new NonceStore(), overlap) == Result.VERIFIED,
            "New key remains valid after old key revoked");

        // Outage must not be treated as unknown/default-key success.
        registry.setAvailable(false);
        require(verify(newAfterRevoke, registry,
                new NonceStore(), overlap)
                == Result.STORE_UNAVAILABLE,
            "Key registry outage must fail closed");
        registry.setAvailable(true);
        NonceStore down = new NonceStore();
        down.setAvailable(false);
        require(verify(newAfterRevoke, registry,
                down, overlap) == Result.STORE_UNAVAILABLE,
            "Nonce store outage must fail closed");

        System.out.println(
            "PASS: dual verification, rotation, exact key ID, replay");
    }
}
~~~

### 9.2. Key principles in the example

**First — dual acceptance at the registry, never try-all-keys:**

~~~java
Locator locator = new Locator(
    ENV, AUD, r.clientId(), r.keyId()
);
KeyRecord key = registry.lookup(locator);
if (key == null) {
    return Result.UNKNOWN_KEY;
}
byte[] expected = hmacSha256(key.secret(), message);
if (!MessageDigest.isEqual(expected, supplied)) {
    return Result.BAD_SIGNATURE;
}
~~~

In production, you must also check `state/time/algorithm/scope` and full tag length as shown in the complete program above. Never select a key by “trying MACs across all keys and returning the first match”.

**Second — nonce namespace excludes key ID:**

~~~java
String scope =
    audience.length() + ":" + audience +
    client.length() + ":" + client +
    nonce.length() + ":" + nonce;
~~~

`ConcurrentHashMap.compute` in the demo provides atomic updates **within one process**, not replacing Redis `SET NX PX`, SQL unique inserts, or a shared consistent store across competing gateways/regions.

**Third — expiration is based on server verify time:** `verifiedAt` is used to check `activeFrom/expiresAt` and key state. Signed timestamp serves only for **freshness**; an attacker holding the old secret must not be able to “backdate time” to make a revoked key work again.

### 9.3. Intentional limitations of the code

- `Request` models already-parsed fields; it **cannot** detect two `X-Key-Id`, `X-Nonce`, or `X-Signature` headers merged by a proxy. Trusted ingress must reject ambiguity and oversized/CRLF inputs before building the record.
- `KeyRegistry` is an in-JVM `ConcurrentHashMap`, **lacking** KMS/IAM, replication, distributed CAS, or durable audit.
- `NonceStore` lacks background cleanup/persistence and multi-region consistency; it only illustrates local atomic updates. Production must configure TTL per timestamp policy and handle failover/eviction.
- `sign` takes a raw secret; production signers must use a secret manager/keystore and avoid debug/log/heap dumps exposing bytes. A fresh `Mac` instance is used per operation; never share mutable state across threads.
- The example illustrates planned rotation; if the old key is compromised, **revoke immediately**, rather than keeping an overlap for “smoothness”.
- There is no real business payment logic: **authorization** and **idempotency** must be added before executing side effects.
- `String.matches`, `Base64`, and `MessageDigest.isEqual` illustrate strict parsing/comparison; the entire HTTP pipeline **is not guaranteed constant-time** merely because one byte comparison is safe.

## 10. Deployment readiness, caches, and multi-region

### 10.1. Provision-before-use

A reasonably reliable sequence:

1. Provision the new key in the key manager/KMS; attach the right client ID, audience, environment, and allowed routes.
2. Stage the key in a state **disallowing verification**, while distributing the record/key reference to the verifier fleet and signer over a secure channel.
3. Run health checks **by config version**, MAC test vectors, and key access permissions on every gateway that will receive traffic.
4. Once ready, **activate the new key** at the authoritative control plane with compare-and-set/versioning.
5. Observe canary requests and the share of the new `kid`; guide clients through cutover.
6. Keep the old key `ACTIVE/RETIRING` only until the published **deadline**; monitor remaining old-key usage.
7. Revoke/expire old key and invalidate verifier caches; confirm the new key continues processing normally.

**Readiness ACKs do not prove global data-plane consistency** during pod scale-out, failovers, or network partitions. If zero false rejections are required when activating both, use routing/version barriers or appropriate strong consistency. If the system cannot guarantee this, document the availability SLA and fail closed when the required state cannot be observed.

### 10.2. Positive and negative caches

| Cache type | Risk in dual verification | Design |
| --- | --- | --- |
| `ACTIVE` key record cache | Old key revoked, yet cache keeps accepting requests. | TTL/invalidation meeting revocation SLA, version/epoch checks. |
| `STAGED` key record cache | New key activated, yet one verifier keeps rejecting. | Propagation + readiness + canary/monitoring. |
| `NOT_FOUND` negative cache | New ID just provisioned, yet replica keeps stale `NOT_FOUND`. | Short TTL, versioned invalidation, bounds. |
| `kid`-only cache | Another client's identical ID gets mixed up. | Cache by exact locator `(env,audience,clientId,kid)`. |
| Overly broad secret material | Gateway compromise exposes many customers' keys. | Workload identity, least privilege, partitioning, KMS `VerifyMac` if feasible. |
| Key manager outage → default key | Security bypass during outage. | Fail closed; distinguish `NOT_FOUND` from `UNAVAILABLE`. |

### 10.3. Active-active multi-region

If traffic is distributed across regions A and B:

~~~text
Region A: old=RETIRING, new=ACTIVE
Region B: old=ACTIVE, new=STAGED
~~~

This not only breaks new-key requests; it can also make revocation **inconsistent**. Enforce control-plane consistency or route traffic through verifiers on sufficiently recent versions. Nonce replay protection **also needs a shared/consistent authority**: two independent nonce stores would let the same nonce be claimed once in A and once in B.

### 10.4. Operation timeout is not authentication success

If KMS `VerifyMac`, registry lookup, or the nonce store times out, the verifier has **no** proof the request is valid. That condition must never be treated as “key still active” or “nonce fresh”. Depending on the API, return a generic service error (e.g., 503), and **never execute side effects**.

## 11. Proxies/gateways and parser differentials in dual verification

~~~mermaid
sequenceDiagram
    participant C as Client signer
    participant P as Untrusted proxy
    participant G as Trusted gateway
    participant K as Scoped key registry
    participant N as Shared nonce store
    participant B as Backend
    C->>P: Signed method, raw path, headers/body + kid A or B
    P->>G: Forward / retry / possible rewrite
    G->>G: Reject duplicate key ID, nonce, timestamp, sig
    G->>K: Lookup exact scoped kid and state
    alt Old ACTIVE/RETIRING
        K-->>G: Old key (scope + validity)
    else New ACTIVE
        K-->>G: New key (scope + validity)
    else Unknown/expired/revoked
        K-->>G: Deny / not found
        G-->>C: Authn failure
    end
    G->>G: Recompute HMAC over same canonical request
    G->>N: Signed ts freshness + atomic nonce claim
    N-->>G: CREATED / REPLAY
    G->>B: Verified identity + original signed semantics
    B->>B: Authorization + idempotency
~~~

| Issue | Risk | Mitigation |
| --- | --- | --- |
| Two `X-Key-Id` headers with different casing | Gateway reads A, backend reads B. | Reject duplicate security field lines at trusted ingress. |
| Competing HMAC `Authorization` and `X-Key-Id` | One tier reads kid from auth-param, another from header. | Pick one source per scheme; reject ambiguity, no fallback. |
| Proxy alters raw path/query order | HMAC signs one action, backend executes another. | Sign/verify exact semantic raw method+target; align trust boundary. |
| Proxy compresses/decompresses body | Body bytes or `Content-Encoding` differ at verify time. | Clear representation contract; verify the actual processed bytes. |
| Proxy retries exact request | Same tag/ts/nonce resent. | Atomic nonce claim; never waive due to dual-key state. |
| Gateway verifies, backend exposed publicly | HMAC bypassed. | Block direct backend access, mTLS/internal auth, strip spoofed headers. |
| Gateway accidentally uses old secret on unknown kid | Downgrades outside overlap. | Exact lookup and fail closed. |
| Rotation uses gateway keyring while backend uses another | Two tiers interpret policy inconsistently. | One authoritative verification boundary and config version. |

### 11.1. One authoritative authentication point

If the gateway already verified HMAC and claimed the nonce, the backend must not blindly **claim the same nonce a second time** and reject it as a replay without a coordinated protocol. Designate a single **verification boundary** or design a **signed internal assertion**/mTLS with clear semantics; the backend must never trust `X-Verified: true` from the Internet.

### 11.2. Authentication does not replace authorization

A `partner-42` request validly signed with either the old or new key proves only a valid credential and message integrity under the HMAC contract. It **does not** permit transferring another tenant's funds or exceeding limits. The backend must independently check tenant, resource, action, scope, risk policy, and idempotency.

## 12. Error responses, telemetry, and auditing with two keys

Internal errors should be clearly differentiated:

~~~text
UNKNOWN_KEY_ID          -> exact locator has no record
KEY_NOT_ACTIVE          -> staged / expired / revoked / wrong scope
BAD_SIGNATURE           -> exact key record found, but HMAC mismatches
STALE_TIMESTAMP         -> signed ts outside freshness policy
REPLAY                  -> nonce already claimed for same client/audience
KEY_STORE_UNAVAILABLE   -> registry/KMS error
NONCE_STORE_UNAVAILABLE -> replay store error
~~~

However, the **public API** can return a generic authentication error (e.g., 401 with `WWW-Authenticate: HMAC-V1 realm="payments-api"` for the illustrative scheme) to avoid offering a **key enumeration oracle**. For infrastructure outages, a 503 response may be used per contract; still **fail closed**.

### 12.1. Do not create timing oracles via fallback

If an unknown `kid` triggers probing multiple keys or a bad HMAC takes markedly different time from an unknown `kid`, attackers can infer registry details. Mitigations:

- Constrain key ID alphabet/length and lookup latency.
- Never return valid key ID lists, secret metadata, or detailed policy to the Internet.
- Compare **full tag bytes** with `MessageDigest.isEqual` after strict Base64 decoding.
- Do not promise **end-to-end constant-time**: key lookup, policy, HTTP parsing, nonce store, and network still vary in timing.
- Evaluate dummy HMAC for unknown `kid` **only if the threat model requires it**, bounding CPU/DoS and always rejecting; never turn a dummy key into a valid default key.

### 12.2. What should auditing record?

A minimal rotation/verification record:

~~~json
{
  "event": "hmac_verification",
  "environment": "prod",
  "audience": "payments-api",
  "clientScope": "partner-42",
  "keyVersionClass": "new",
  "decision": "VERIFIED",
  "registryVersion": "v42",
  "requestId": "req-opaque-123"
}
~~~

Logs/metrics should use **cardinality-controlled classes or scoped IDs**, never creating metric labels from raw attacker-supplied `kid`. Never log shared secrets, full signatures, raw `Authorization` headers, canonical strings containing PII, or sensitive bodies. Lifecycle audits require the authenticated actor, timestamp, old/new state, and approval; store per retention/immutability policies.

### 12.3. Signals worth alerting on

| Metric | Why it matters |
| --- | --- |
| Old-key traffic % by client | Tracks client cutover and deadline readiness. |
| New-key unknown/staged errors by gateway | Propagation skew, cache invalidation lag, or premature rollout. |
| Bad HMAC spike right after activation | Wrong secret/encoding/canonicalization, proxy rewrite, or key ID mismatch. |
| Replay spike during key swap | Nonce reuse across client instances or active attack. |
| Revoked-key verification attempts | Un-updated client or credential abuse. |
| Registry/KMS unavailable/timeouts | Cannot verify; must fail closed and restore availability. |
| Nonce store duplicates/evictions | Replay risk from misconfigured TTL/consistency. |
| Clock skew / outside window | Key `activeFrom` and signed freshness evaluated inconsistently. |
| Gateway registry version drift | Key state may differ across replicas. |

## 13. Dual verification test matrix

The tests below describe expectations for the **signed `kid` contract**. The Java example verifies local logic; multi-region/Redis/KMS/HTTP parsing must be integration-tested on the real system.

| Test case | Action | Expected result |
| --- | --- | --- |
| Old ACTIVE before rotation | Sign with old secret and old kid | Valid HMAC and nonce → **ACCEPT**. |
| New STAGED | Sign validly with new secret before activation | **Reject**, even if MAC mathematically matches. |
| Activate new | Registry transitions `STAGED→ACTIVE` after readiness | Verifier allows new kid within time/scope. |
| Dual overlap | Send requests A and B with distinct nonces | **Both ACCEPT** if each satisfies policy. |
| Old RETIRING | Old request still within grace | Verified up to cutoff if contract allows. |
| Old REVOKED | Valid old tag, but key revoked | **Reject** before nonce/business. |
| Old expired | `serverNow == expiresAt` | **Reject**, exclusive end. |
| New key continues | Revoke old, sign validly with new | New requests keep getting accepted. |
| Wrong secret for claimed kid | Claim old kid, sign with new secret | **`BAD_SIGNATURE`**, no fallback. |
| Unknown kid | Claim non-existent ID, full-length tag | Reject unknown; do not try A/B. |
| Same ID reused | Re-register same locator with different secret | Registry **rejects**; no overwrite. |
| Spoofed client ID | Swap `X-Client-Id` to another customer | Scoped lookup fails or MAC fails. |
| Different audience | Payments key used on admin API | Reject per audience/server policy. |
| Tampered key ID | Replace old kid with new kid, keep tag | MAC FAILS. |
| Tampered body | Alter JSON bytes, keep signature | MAC FAILS; do not claim nonce. |
| Timestamp -300 | Signed ts at past boundary | Freshness PASSES if key also active. |
| Timestamp -301 | One second past boundary | Reject stale. |
| Timestamp +60 | Signed ts at future boundary | Freshness PASSES. |
| Timestamp +61 | Too far in future | Reject. |
| Replay old key | Resend exact old request | Nonce store **REPLAY**. |
| Same nonce, new kid | Use new secret to re-sign same nonce already claimed under old | **REPLAY** within same audience/client. |
| 8 concurrent old/new | Eight valid signatures sharing one nonce across two keys | **One** ACCEPT, **seven** REPLAY at authoritative nonce store. |
| Nonce TTL too short | Evict nonce while request is still fresh | Test catches double-claim. |
| Redis/SQL atomic nonce | Multi-process claim on same tuple | At most one CREATED if store satisfies consistency contract. |
| Redis failover lost write | Nonce lost after ACK | Exposes durable replay gap. |
| Registry outage | Secret lookup times out | FAIL CLOSED; never use default key. |
| Nonce store outage | Unknown whether nonce was claimed | FAIL CLOSED; never treat as miss. |
| Stale negative-cache | New key active, verifier still caches `NOT_FOUND` | Detect; invalidation/readiness/version barrier. |
| Revocation lag | One region still sees old key ACTIVE | Detect; bound propagation per SLA/threat model. |
| Client retries new nonce | Same business intent, new timestamp/key | HMAC may pass; **idempotency** blocks duplicate side effect. |
| Authn passes, authz fails | Client holds valid secret, lacks resource permission | **403/business deny**, do not execute. |
| Duplicate `X-Key-Id` | Two field lines with differing case | Reject at ingress. |
| HTTP/1.1 ↔ HTTP/2 proxy | Raw method/path/query/body passes through gateway | Verifier/backend share exact semantics, no ambiguity. |

### Self-assessment questions

1. Does dual verification mean the API accepts **two key versions**, or that every request must contain **two signatures**?
2. Why must a request declaring `key-2026-12` but signed with secret A of `key-2026-11` be rejected, instead of trying secret A to “help” the client?
3. What is the difference between **new key STAGED**, **ACTIVE**, and **old key RETIRING** during overlap?
4. If the old secret has been exposed, does dual verification help, or does it extend an attacker's ability to craft new requests?
5. Why is `(audience,clientId,keyId,nonce)` not an appropriate nonce namespace in the example?
6. With `P=300,F=60,M=10`, why is a 300-second TTL from the earliest claim insufficient?
7. If the new key is active on gateway A while still staged on B, should a default secret be used on B to prevent 401s?
8. Once the old key is revoked, may a request with a pre-revocation signed timestamp and valid MAC still be accepted?
9. Why does a client retrying with a fresh nonce and fresh signature during rotation still need an **`Idempotency-Key`** for payments?
10. Does successful authentication with the new key replace tenant/resource authorization?

## 14. Implementation checklist

- [ ] Explicitly define planned rotation, active/retiring/revoked policy, overlap window, and old-verify cutoff deadline; compromised keys must be revoked per incident policy.
- [ ] Use a **new secret distinct from the old secret** and an immutable key ID/version; never reuse revoked IDs.
- [ ] Provision the new key through secret manager/KMS/HSM with least-privilege access, authenticated client onboarding, and no key bytes in source/logs.
- [ ] Stage the new key and distribute the exact client/audience/environment/method/route/algorithm to the verifier fleet **before activating**.
- [ ] Check readiness/version across every traffic-serving gateway; perform atomic/idempotent activation, monitor eventual propagation, and run canaries.
- [ ] For each request, select the exact **signed key ID** and verify with **one** permitted secret record. Never try all keys, default/fallback keys, or downgrade to legacy.
- [ ] Signed canonical input includes **clientId, keyId, timestamp, nonce**, method, raw URI/query, content type, and body digest; full 32-byte HMAC-SHA256 tag.
- [ ] Parse strictly; reject malformed/duplicate security headers and ambiguous auth-params, standard padded full-tag Base64; compare with `MessageDigest.isEqual`.
- [ ] Check `key.state∈{ACTIVE,RETIRING}`, server-verified `activeFrom <= now < expiresAt`, and not revoked; never use `signedTs` to extend key validity.
- [ ] Check signed timestamp freshness via `now-P <= ts <= now+F`; atomically claim the nonce **after** HMAC PASS.
- [ ] Scope the nonce namespace by **(audience, authenticatedClientId, nonce)**, **excluding keyId**, preserving replay history across rotation.
- [ ] Retain nonce TTL past `signedTs+P+margin` or relative TTL `P+F+margin`; avoid early eviction and test failover/durability.
- [ ] On KMS/registry/nonce store failures, **fail closed**; never “temporarily” waive authentication or skip the replay guard.
- [ ] Bound key caches, positive/negative caches, and active/revoke propagation by version/TTL and consistency SLA; monitor multi-region drift.
- [ ] Clients sign new requests only with the new key after cutover; define grace for in-flight old requests and a retire/revoke deadline.
- [ ] If forced to support legacy without key ID, isolate it in a short-lived **versioned compatibility path**, with no fallback on the V1 API.
- [ ] Proxies/gateways preserve signed request semantics, strip spoofed inbound identity headers, use internal mTLS hops, and block direct backend bypass.
- [ ] After authentication/replay guard, the backend enforces **authorization** by client/tenant/action/resource and **idempotency** for retries of the same business intent.
- [ ] Audit rotation, key state, config revision, signed kid usage, and HMAC/replay failures; redact secrets, signatures, and sensitive bodies, and never use raw attacker kids as metric labels.
- [ ] Integration-test concurrent old/new traffic, 8-way nonce races, unknown kid/bad tag, old revocation/expiry, registry outages, TTLs, multi-gateway key rollouts, and HTTP proxies.

**Conclusion:** **Dual verification** allows verifiers to **accept signatures from two valid key versions** during a controlled rotation phase, while still using **only the exact secret corresponding to each request's signed key ID**. Rotation success relies on provision-before-use, key readiness, consistent cutoff/revocation, exact canonical requests, and a **nonce replay store shared across both key IDs**. Any request passing HMAC, timestamp, and nonce must still undergo **authorization**; retries with the new secret must enforce **idempotency** to avoid duplicate side effects. Dual verification reduces disruption during **planned rotation** and never replaces immediate revocation when an old secret is compromised.
