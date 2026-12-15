# Rotation testing: Verifying Key ID and HMAC secret transition without downtime or security downgrade

A client signs `POST /v1/orders` with credential `partner-a-202611` and shared secret A. Operations wants to replace it with credential `partner-a-202702` and secret B. Client and server may run multiple concurrent versions, requests traverse multiple gateways, and some requests are retried after timeouts. Concluding **rotation succeeded** solely because “HMAC B works” risks missing severe defects: an SDK pairing **Key ID B with secret A**, a gateway caching stale state, credential A remaining accepted **after its revocation deadline**, or a retry of the same business intent creating a **second order**.

**Rotation testing** (*key rotation testing*) must prove the full lifecycle: **provision B → activate B → policy-bounded A/B overlap → client cutover → revoke A → monitor enforcement**, with explicit pass criteria for **exact credential, exact principal, exact audience, zero unexpected authentication loss, and zero extended grace for the old secret**. Rotation changes the **credential version**, not just the Key ID string in a header.

This lesson belongs to the **Key rotation** chapter, topic **Rotation testing**, module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module scope covers designing HTTP request authentication using **HMAC with a shared secret and a canonical request** containing method, URI, headers, or body per signing contract; signature verification, replay protection via timestamp/nonce, key lifecycle management, proxy/gateway testing, and distinguishing **authentication** from **authorization**. No special supplementary notes apply to this lesson. Formats, overlap durations, and states in examples are **illustrative contracts**, not mandatory standards for every API.

## 1. Objectives and completion criteria

After this lesson, you will be able to:

1. Write a test plan with **state-transition milestones and test oracles** for A/B from before B is ACTIVE through A's revocation.
2. Distinguish **Key ID**, secret, credential version, authenticated principal, and authorization; verify rotation preserves client/tenant/audience mappings.
3. Catch **mixed credential pairs**, key fallbacks, algorithm downgrades, unsigned key IDs, serialization/canonicalization bugs, and replays during secret swaps.
4. Design tests for **overlap**, **cutover**, **revocation**, **expiry**, registry/cache consistency, and event invalidation across multiple gateways.
5. Prove each HTTP attempt carries a **fresh nonce + appropriate fresh timestamp + fresh HMAC**, while **`Idempotency-Key` stays unchanged** for the same business intent across the switch to B.
6. Design fail-closed tests for secret manager/registry/nonce store failures, including while clients automatically retry.
7. Write and analyze a **Java 17** demo simulating HMAC-SHA256, staged rotation, `AtomicReference` credential pairs, replay, idempotency, and concurrency.
8. Distinguish what is proven at the **unit/component** level from what can only be proven by **multi-instance integration/chaos tests**.
9. Compile a report covering revocation commit time, the last gateway to stop accepting A, 401/403/409 counts, side effects, rollback, and evidence limits.

**Definition of done:** tests pass when every acceptance/rejection matches credential/contract state, zero requests are accepted under **wrong secrets or wrong principals**, zero out-of-policy duplicate business effects occur, and evidence confirms the old key is blocked within the **revocation enforcement SLA**. A single 200/201 response **is never enough** to prove these invariants.

## 2. What is rotation? Business scenario to test

A standard rotation may look like:

```text
principal = partner-a
tenant    = tenant-42
audience  = orders-api-prod

Time          key A / secret A       key B / secret B       client signer
T0 baseline   ACTIVE                 does not exist         A
T1 provision  ACTIVE                 PROVISIONED            A
T2 activate   ACTIVE                 ACTIVE                 A
T3 overlap    ACTIVE                 ACTIVE                 A or B
T4 cutover    ACTIVE (if policy)     ACTIVE                 B
T5 revoke A   REVOKED                ACTIVE                 B
T6 steady     REVOKED                ACTIVE                 B
```

Timings are set by operations and risk tolerance; **never default to 24-hour overlaps or accepting A indefinitely**.

| Concept | Role in rotation | Invariant to test |
| --- | --- | --- |
| **Key ID** | Identifies one credential version so the server fetches its secret. | A and B have **distinct IDs**; never reuse one ID for two secrets. |
| **Shared secret** | Secret bytes used for HMAC. | B is **independent of A**; signer and verifier use the secret of the **exact ID**. |
| **Credential registry** | Maps Key ID → `secretRef`, state, audience, principal, validity. | Never mis-map B to another principal or audience. |
| **Protocol version** | Canonical fields, HMAC algorithm, tag encoding. | Never auto-downgrade/guess versions during rotation; protocol changes need separate planning. |
| **Nonce store** | Claims each signed HTTP attempt. | Both A/B enforce anti-replay; never re-accept verbatim old requests due to rotation. |
| **Idempotency store** | Deduplicates **business intent**. | Never create duplicate orders when retrying under B for an intent committed under A. |
| **Authorization** | Permission to invoke method/resource/tenant. | Credential B must never accidentally receive broader scopes than A. |

**Rotation differs from compromise revocation:** scheduled rotation may include overlap; if secret A has been exposed, keeping A ACTIVE merely to avoid downtime violates security goals. When testing incident rotation, prioritize **revoking per incident policy**, accepting potential client disruption, and strictly verifying propagation.

## 3. Test oracle: which layers should be checked?

A test calling only `verifySignature()` misses infrastructure and business layers. Use **four observation layers**:

| Layer | What to verify | Evidence |
| --- | --- | --- |
| **Wire/protocol** | Client sends one Key ID, exact signed headers, raw URI/body, timestamp/nonce/signature; proxy preserves canonical input. | Synthetic HTTP captures with no real secrets, vectors, responses. |
| **Authentication** | Only ACTIVE/matching-audience credentials, valid HMAC with exact secret, fresh timestamp, and fresh nonce pass. | Registry revision, verifier decision codes, nonce outcomes. |
| **Identity/authorization** | A/B resolve to same client/tenant as expected; no scope escalation, no trusting client-claimed tenant. | Trusted principal, authorization decision, redacted security audits. |
| **Business** | Retrying same intent across A/B never duplicates side effects; revoked key cannot read cached results. | DB rows, unique business constraints, outbox, ledger, idempotency records. |

Example of an order-creation intent:

```text
Attempt A:
  keyId          = partner-a-202611
  nonce          = N1
  signature      = HMAC(secretA, canonical(..., keyId=A, nonce=N1))
  idempotencyKey = intent-K
  response       = 201 {"orderId":42}

Attempt B, retry after lost response:
  keyId          = partner-a-202702
  nonce          = N2 (N2 != N1)
  signature      = HMAC(secretB, canonical(..., keyId=B, nonce=N2))
  idempotencyKey = intent-K
  response       = 201 {"orderId":42}  (illustrative contract)

Oracle:
  same clientId/tenantId
  same intent-K + same business fingerprint
  business commits for intent-K == 1
  nonce N1 and N2 each claimed once
```

If the client resends the **verbatim Attempt A** (nonce N1, signature A), the verifier must **reject replay** per the anti-replay contract; never return a cached response by bypassing HMAC/nonce checks.

## 4. HMAC signing contract for the test suite

For deterministic test vectors, this lesson uses a **self-defined protocol `HMAC-SHA256-V2`** in which `Idempotency-Key` is signed. V2 is chosen because the idempotency key determines whether the backend executes a new side effect; if V1 does not sign that header, **never silently add it to canonical input while still calling it V1**.

```http
POST /v1/orders?channel=partner HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-202702
X-Timestamp: 2026-11-28T03:00:00Z
X-Nonce: Az73FMePq9MALwzFK2_tPQ
Idempotency-Key: 3e97fc94-8a32-4e02-9411-b89e88fe2cb6
X-Signature: v2=<BASE64_FULL_HMAC_SHA256>

{"sku":"BK-42","quantity":2}
```

`<...>` markers are placeholders, **not real MACs**. Illustrative contract:

| Field | Rule |
| --- | --- |
| Scheme | First line `HMAC-SHA256-V2`, JCA algorithm `HmacSHA256`. |
| Audience | `orders-api-prod` from trusted router and credential registry, **never** from client `X-Audience`. |
| Method/raw target | `POST` and `/v1/orders?channel=partner`, preserving **raw path/query** per contract. |
| `Content-Type` | Single value `application/json`. `Content-Encoding` disallowed in demo. |
| `X-Key-Id` | Single lowercase ASCII ID matching `[a-z0-9][a-z0-9._-]{0,63}`, signed verbatim. |
| `X-Timestamp` | UTC `YYYY-MM-DDTHH:mm:ssZ`, signed, ±300 s window. |
| `X-Nonce` | 16-byte CSPRNG, **unpadded** Base64URL, 22 characters, signed. |
| `Idempotency-Key` | Standard lowercase UUID, single value, signed; preserved across retries for same intent. |
| Body | Lowercase hex SHA-256 over **actually received raw body bytes**. |
| Canonical bytes | UTF-8, LF between lines, **no trailing LF**. |
| Signature | `v2=` + **standard padded** Base64 of **full 32-byte HMAC-SHA256** (44 chars after prefix). |

Sample canonical request:

```text
HMAC-SHA256-V2
orders-api-prod
POST
/v1/orders?channel=partner
content-type:application/json
x-key-id:partner-a-202702
x-timestamp:2026-11-28T03:00:00Z
x-nonce:Az73FMePq9MALwzFK2_tPQ
idempotency-key:3e97fc94-8a32-4e02-9411-b89e88fe2cb6
sha256:<LOWERCASE_SHA256_HEX_OF_RAW_BODY>
```

\[
D=\operatorname{SHA256}(\mathrm{rawBodyBytes}),\qquad
T=\operatorname{HMAC}_{\mathrm{SHA256}}(K_{\mathrm{keyId}},\operatorname{UTF8}(C)),\qquad
S=\texttt{v2=}\Vert\operatorname{Base64}(T).
\]

The server must build the canonical string from the **request actually received at the trust boundary**, never trusting a client-sent canonical string. Never **try multiple secrets, versions, path normalizations, or JSON reserializations** until a MAC matches.

### Why is signing the Key ID especially important during rotation?

If a client signs:

```text
x-key-id:partner-a-202611
signature: v2=<MAC_WITH_SECRET_A>
```

and a proxy or attacker alters it to:

```text
x-key-id:partner-a-202702
signature: v2=<OLD_SIGNATURE_FOR_A>
```

the server must look up B, construct canonical input containing **Key ID B**, and verify HMAC with **secret B**. Never fall back to A. Signing the Key ID binds the credential version to the payload, yet **does not replace issuing an independent secret B**: if A and B shared a secret, someone holding it could **mint** a fresh signature for ID B.

## 5. Staged rotation plan: checkpoints and expected outcomes

```mermaid
flowchart LR
    A["Baseline\nA ACTIVE"] --> B["Provision\nB PROVISIONED"]
    B --> C["Activate\nA + B ACTIVE"]
    C --> D["Overlap\nSDK A/B mixed traffic"]
    D --> E["Cutover\nSDK B only"]
    E --> F["Revoke A\nregistry revision n+1"]
    F --> G["Enforcement\nall verifiers reject A"]
    G --> H["Steady state\nB ACTIVE; monitor"]
```

| Checkpoint | Test action | PASS evidence |
| --- | --- | --- |
| **P0 — Baseline** | A ACTIVE, B does not exist. | Valid A passes; unknown B fails; principal/scope exact. |
| **P1 — Provision** | B stored as `PROVISIONED`, not yet ACTIVE. | Valid HMAC signed with B **is still rejected**; A works. |
| **P2 — Activate** | B transitions to `ACTIVE`, revision increments; A still ACTIVE. | B signed with **secret B** passes; A still passes if overlap allowed. |
| **P3 — Overlap** | Interleave A/B across multiple clients/gateways. | Zero credential mis-mapping; no abnormal 401 spikes outside policy. |
| **P4 — Cutover** | Client signer switches to B via atomic snapshot. | New attempts consistently pair ID B + secret B; zero mixed pairs. |
| **P5 — Revoke A** | Registry commits `REVOKED(A)`, emits invalidation. | A fails even with known secret A and fresh nonce/timestamp; B still passes. |
| **P6 — Propagation** | Send fixtures to every gateway/region. | **Zero A acceptances** past SLA; report last-acceptance evidence. |
| **P7 — Steady** | Test TTLs/restarts/caches/cleanup post-cutover. | No A resurrection, no ID recycling; B continues passing. |

**Key takeaway:** `P5=registry commit` and `P6=all verifiers enforced` **are not the same instant** in distributed systems using caches and asynchronous invalidation. Every test report must separate these two states.

### Bounded overlap

Overlap prevents downtime, but also increases a client's number of ACTIVE credentials. Policy must state:

- **When does B become ACTIVE?** Inclusive `validFrom`.
- **When does A lose validity?** Exclusive `validUntil` or explicit revocation timestamp.
- **Who approves extending/shortening overlap?** Control plane with auditing, never an HTTP request header.
- **Is rollback to A permitted?** Only when A is **unrevoked and uncompromised**, per change policy.
- **Does client/tenant mapping change?** Rotation normally **preserves** the principal; entitlement changes must be tested separately.

## 6. Mandatory negative test matrix at boundaries

| Input/action | Expected |
| --- | --- |
| `X-Key-Id=B` signed with **secret A**. | `INVALID_SIGNATURE`; do not try A / no downgrade. |
| `X-Key-Id=A` signed with secret B. | `INVALID_SIGNATURE`; do not try B. |
| B provisioned but not yet activated. | `INVALID_CREDENTIAL`; do not grant principal even with valid MAC. |
| A revoked, yet request signed before revocation is still fresh. | Reject per revocation policy; do not “grandfather” signed requests. |
| A revoked, attacker knows secret A and generates **fresh nonce**. | Reject due to credential state, not relying on nonce store. |
| Swap ID A→B in request while keeping old MAC. | MAC mismatch because ID is signed. |
| Valid Key ID, wrong scheme/audience/version. | Policy reject; never probe secrets from other environments. |
| Key ID reused for secret C after revocation. | Control plane blocks ID recycling. |
| A/B mapped to wrong tenant or broader scope. | Test fails; block activation of B. |
| Credential registry unavailable. | `UNAVAILABLE`/5xx, fail closed; never use stale cache outside policy. |
| Nonce store unavailable. | `UNAVAILABLE`; never accept request merely because HMAC passed. |
| Two requests with identical signed nonce hit two gateways. | Shared atomic nonce store claims at most one. |
| Client retries after timeout under B with same intent K. | Fresh nonce/signature; dedupe by **principal/tenant/intent**. |
| Client replays verbatim request A. | Replay rejected even while key A is ACTIVE/overlapping. |
| Gateway still caches A ACTIVE post-revocation. | Test exposes stale acceptance, measures lag and SLA. |
| `X-Key-Id` header duplicated / value case-folded. | Reject duplicate/grammar error before lookup; never pick first/last. |

**Do not collapse all failures to 401 in internal test oracles.** Externally you may return a generic authentication error to limit key probing, but tests must distinguish **inactive credential**, **invalid signature**, **timestamp**, **nonce replay**, **authorization denied**, and **dependency unavailable**.

## 7. Client SDKs and “mixed credential pairs”

Common hot-reload bug:

```java
// UNSAFE: the two values may come from two different config versions.
String keyId = config.getCurrentKeyId();   // B
byte[] keyBytes = config.getCurrentSecret(); // still A
```

The verifier looks up B and computes the expected MAC using B, while the client signs with A: this is not a random cryptographic glitch, it is a **credential selection race**. Never fix it by making the server try both A and B.

Better pattern:

```java
record SigningCredential(String keyId, byte[] secret) {
    SigningCredential {
        secret = secret.clone();
    }
    @Override
    public byte[] secret() {
        return secret.clone();
    }
}

// Atomically swap the whole snapshot reference rather than two separate fields.
java.util.concurrent.atomic.AtomicReference<SigningCredential> current =
        new java.util.concurrent.atomic.AtomicReference<>(
                new SigningCredential("partner-a-202611", testSecretA));

// After B is provisioned and ACTIVE per policy:
current.set(new SigningCredential("partner-a-202702", testSecretB));

// Start ONE HTTP attempt:
SigningCredential selected = current.get();
String keyIdForHeader = selected.keyId();
byte[] keyForMac = selected.secret();
// Use selected across canonical input, HTTP headers, and MAC.
```

This is an **illustrative snippet**; `testSecretA` and `testSecretB` are fake bytes. Production requires a secret manager/opaque handle and should avoid storing secrets in `String`. `byte[]` may be copied by JCA/JVM so clearing copies is best-effort only.

### SDK concurrency test

1. Create signing credentials A/B with distinct secrets.
2. While one thread toggles `current.set(A)` and `current.set(B)`, multiple threads sign requests using **a single snapshot** obtained from `get()`.
3. Each attempt uses its own nonce; verify while **both A and B are ACTIVE**.
4. Assert: **every request signed from a valid snapshot** verifies; zero “ID B with MAC A” mismatches.
5. Revoke A **after** the overlap phase; attempts still picking A are now rejected, reflecting expected rollout state rather than a signer race.

**Never take B being ACTIVE as proof the SDK finished migrating.** Use client-side telemetry (without exposing secrets) or verifier stats **by credential fingerprint/version** to verify A traffic truly drops.

## 8. Replay, nonces, timestamps, and idempotency across rotation

Four frequently confused values:

| Value | Meaning | Same business intent, retrying under B? |
| --- | --- | --- |
| **Key ID** | Credential version/secret selected for the attempt. | May switch A → B. |
| **X-Timestamp** | Signing time of the attempt for freshness checks. | Must stay fresh; usually regenerated. |
| **X-Nonce** | Identifies **one HTTP attempt** for anti-replay. | **New, never reused**. |
| **Idempotency-Key** | Identifies **one business intent**. | **Preserved** when payload/fingerprint match the same intent. |

### Per-key replay protection

A replay key can be `(trustedAudience, keyId, nonce)`. During overlap, identical nonces under A and B **are not necessarily** the same signed request; each attempt must carry a valid signature under its exact secret. If policy forbids reusing a nonce **across two keys of the same client**, namespace by **authenticated principal** instead of key ID. Document the rule explicitly in the protocol/threat model.

With `±300s` freshness, if a nonce is claimed at signed timestamp `T`, retain it until at least `T + allowedPast + safetyMargin`; a request with a future-skewed signed timestamp can arrive from `T-300s` to `T+300s`. A fixed **300s TTL from earliest claim** can allow replays while the timestamp is still fresh.

**Revocation does not mean wiping the nonce store.** Clearing all replay state during rotation lets already-signed requests under **an ACTIVE B** be accepted a second time.

### Idempotency should not depend on Key ID during rotation

If idempotency scope is `(keyId, idempotencyKey)`, an order intent `K` under A retried under B can create **two orders**. Consider scoping by `(audience, authenticatedClientId, tenantId, Idempotency-Key)`, with a request fingerprint covering method/raw target/content-type/body digest, **excluding Key ID, nonce, and signature**. Check fingerprint conflicts, `IN_PROGRESS` states, and atomic business commits.

Distinguish:
- **Replaying verbatim request A:** nonce A already claimed → authentication rejects.
- **Retrying intent K under B:** fresh nonce B, fresh signature B → B authentication passes, idempotency returns **prior result** after authorization.
- **Same K with altered body:** HMAC B may still pass, yet idempotency should return **409 conflict** per contract, **without** executing the new payload.
- **Different principal with same string K:** must never read the other principal's cached result; scope strictly.

## 9. Key rotation in distributed systems: where multi-node testing is essential

```mermaid
sequenceDiagram
    participant O as Operator / Control plane
    participant R as Credential registry
    participant G1 as Gateway A
    participant G2 as Gateway B
    participant C as Client signer
    participant N as Shared nonce store
    participant B as Backend

    O->>R: Activate key B (revision n)
    R-->>G1: Invalidate/update B
    R-->>G2: Invalidate/update B
    C->>G1: POST signed B + nonce N1
    G1->>R: Lookup B ACTIVE
    G1->>N: Claim N1
    G1->>B: Trusted principal
    B-->>C: 201
    O->>R: Revoke key A (revision n+1)
    R-->>G1: Invalidate A
    Note over G2: Event to B may be delayed
    C->>G2: POST signed A + fresh nonce
    G2->>R: Policy check or stale-cache detection
    G2-->>C: Reject A per enforcement contract
```

**You must test the gap between registry commit and gateway enforcement**, especially under:
- Positive caches holding `ACTIVE A` too long; missed invalidations.
- Duplicate or out-of-order invalidation events; newer revisions must not be overwritten by older events.
- Registry failovers/replica lag, zone partitions, nodes restarting with stale snapshots.
- Secret manager returning key B while a gateway still sees metadata B as `PROVISIONED`.
- Edge gateway verifies, while backend trusts a forged `X-Authenticated-Client` header or rewrites routes.
- HTTP/1.1↔HTTP/2 lowercasing field **names** (normal) while field **values** like IDs stay intact.
- CDN/proxies auto-retrying POSTs; old signatures with reused nonces must not be re-accepted.
- Multi-region topologies with unshared anti-replay stores.

A unit test using a `synchronized Map` inside **one JVM** does not prove cache/registry/replay-store correctness **across instances**. The hands-on exercise below illustrates the decision core; production testing also demands real topology and fault injection.

## 10. Java 17: Demo testing rotation, replay, and idempotency

The program below uses **JDK 17**, requiring no Spring, Redis, or external libraries. It **simulates** HTTP ingress via `SignedRequest` and two tiers:

- **Authentication**: exact registry lookup `(trustedAudience,keyId)`; checks `ACTIVE` state, validity/version, full HMAC tag, signed timestamp, and atomic nonce claim.
- **Business**: **in-JVM** idempotency store scoped by authenticated principal/audience and intent key, checking fingerprints; prevents creating a second order when retrying with a different credential.

The demo covers **key A ACTIVE**, **key B PROVISIONED then ACTIVE**, independent secrets, signer picking `AtomicReference<SigningCredential>`, mixed-pair attempts, tampered signed headers, replay, conflicts, revoking A, continuing B, registry/nonce outages, client disablement, concurrent signer cutover, and two requests racing on the same nonce. All keys in code are **fake bytes**.

> **Limitations:** The demo's `HashMap + synchronized` cannot prove distributed systems, crash recovery, or outbox/payment side effects. It opens no HTTP sockets and assumes ingress already blocked duplicate headers, bad framing, and raw-target confusion. It uses no production secrets and logs no raw key bytes. Missing integration tests are detailed in the next section.

Save as `KeyRotationHmacTestDemo.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeParseException;
import java.util.Arrays;
import java.util.Base64;
import java.util.HashMap;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicReference;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class KeyRotationHmacTestDemo {
    private static final String SCHEME = "HMAC-SHA256-V2";
    private static final String AUDIENCE = "orders-api-prod";
    private static final String TARGET = "/v1/orders?channel=partner";
    private static final String CONTENT_TYPE = "application/json";
    private static final String SIGNATURE_PREFIX = "v2=";
    private static final long WINDOW_SECONDS = 300;
    private static final long NONCE_MARGIN_SECONDS = 30;

    private KeyRotationHmacTestDemo() {}

    public enum KeyState { PROVISIONED, ACTIVE, REVOKED }

    public enum AuthStatus {
        AUTHENTICATED, BAD_REQUEST, INVALID_CREDENTIAL,
        INVALID_SIGNATURE, NOT_FRESH, REPLAY, UNAVAILABLE
    }

    public record Principal(
            String clientId, String tenantId, Set<String> scopes) {
        public Principal {
            scopes = Set.copyOf(scopes);
        }
    }

    public record AuthResult(
            AuthStatus status, Principal principal, String credentialId) {
        public AuthResult {
            if ((status == AuthStatus.AUTHENTICATED)
                    != (principal != null && credentialId != null)) {
                throw new IllegalArgumentException(
                        "Authenticated principal invariant");
            }
        }
        static AuthResult deny(AuthStatus status) {
            return new AuthResult(status, null, null);
        }
        static AuthResult allow(Principal principal, String keyId) {
            return new AuthResult(AuthStatus.AUTHENTICATED,
                    principal, keyId);
        }
    }

    public record Credential(
            String keyId, String clientId, String tenantId,
            String audience, String scheme, KeyState state,
            Instant validFrom, Instant validUntil, long revision,
            byte[] secret, Set<String> scopes) {
        public Credential {
            secret = secret == null ? null : secret.clone();
            scopes = Set.copyOf(scopes);
        }
        @Override
        public byte[] secret() {
            return secret == null ? null : secret.clone();
        }
        @Override
        public String toString() {
            return "Credential[REDACTED]";
        }
        Credential transitionTo(KeyState next) {
            return new Credential(
                    keyId, clientId, tenantId, audience, scheme,
                    next, validFrom, validUntil, revision + 1,
                    next == KeyState.REVOKED ? null : secret(),
                    scopes);
        }
    }

    public record SigningCredential(String keyId, byte[] secret) {
        public SigningCredential {
            secret = secret.clone();
        }
        @Override
        public byte[] secret() {
            return secret.clone();
        }
        @Override
        public String toString() {
            return "SigningCredential[REDACTED]";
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
        @Override
        public String toString() {
            return "SignedRequest[REDACTED]";
        }
    }

    public record RegistryKey(String audience, String keyId) {}

    public static class RegistryUnavailable extends Exception {}
    public static class NonceUnavailable extends Exception {}

    public interface CredentialRegistry {
        Credential find(String trustedAudience, String keyId)
                throws RegistryUnavailable;
        boolean clientEnabled(String clientId)
                throws RegistryUnavailable;
    }

    /** Atomic mutations within ONE JVM; not a distributed registry. */
    public static final class LocalRegistry
            implements CredentialRegistry {
        private final Map<RegistryKey, Credential> entries =
                new HashMap<>();
        private final Set<String> disabledClients = new HashSet<>();
        private boolean online = true;

        public synchronized void register(Credential candidate) {
            RegistryKey key = new RegistryKey(
                    candidate.audience(), candidate.keyId());
            if (entries.containsKey(key)) {
                throw new IllegalStateException("Key ID cannot be reused");
            }
            entries.put(key, candidate);
        }

        public synchronized void activate(String audience, String keyId) {
            RegistryKey key = new RegistryKey(audience, keyId);
            Credential old = entries.get(key);
            if (old == null || old.state() != KeyState.PROVISIONED) {
                throw new IllegalStateException("Invalid activation");
            }
            entries.put(key, old.transitionTo(KeyState.ACTIVE));
        }

        public synchronized void revoke(String audience, String keyId) {
            RegistryKey key = new RegistryKey(audience, keyId);
            Credential old = entries.get(key);
            if (old == null) {
                throw new IllegalArgumentException("Unknown credential");
            }
            if (old.state() == KeyState.REVOKED) {
                return;  // Idempotent, terminal state.
            }
            // Tombstone stores NO secret; old client copies may remain.
            entries.put(key, old.transitionTo(KeyState.REVOKED));
        }

        public synchronized void disableClient(String clientId) {
            disabledClients.add(clientId);
        }

        public synchronized void setOnline(boolean online) {
            this.online = online;
        }

        @Override
        public synchronized Credential find(
                String audience, String keyId)
                throws RegistryUnavailable {
            if (!online) {
                throw new RegistryUnavailable();
            }
            return entries.get(new RegistryKey(audience, keyId));
        }

        @Override
        public synchronized boolean clientEnabled(String clientId)
                throws RegistryUnavailable {
            if (!online) {
                throw new RegistryUnavailable();
            }
            return !disabledClients.contains(clientId);
        }
    }

    public interface NonceStore {
        boolean claim(String key, Instant expiresAt, Instant now)
                throws NonceUnavailable;
    }

    /** Only demonstrates a per-JVM atomic claim. */
    public static final class LocalNonceStore implements NonceStore {
        private final Map<String, Instant> expiries = new HashMap<>();

        @Override
        public synchronized boolean claim(
                String key, Instant expiresAt, Instant now) {
            expiries.entrySet().removeIf(
                    e -> !e.getValue().isAfter(now));
            if (!expiresAt.isAfter(now) || expiries.containsKey(key)) {
                return false;
            }
            expiries.put(key, expiresAt);
            return true;
        }
    }

    private static boolean validKeyId(String keyId) {
        return keyId != null
                && keyId.matches("[a-z0-9][a-z0-9._-]{0,63}");
    }

    private static boolean validIdempotencyKey(String key) {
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

    private static Instant timestampUtc(String timestamp) {
        if (timestamp == null || !timestamp.matches(
                "[0-9]{4}-[0-9]{2}-[0-9]{2}T"
                + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z")) {
            throw new IllegalArgumentException("Invalid timestamp format");
        }
        try {
            Instant parsed = Instant.parse(timestamp);
            if (!parsed.toString().equals(timestamp)) {
                throw new IllegalArgumentException(
                        "Noncanonical timestamp");
            }
            return parsed;
        } catch (DateTimeParseException invalid) {
            throw new IllegalArgumentException(
                    "Invalid timestamp value", invalid);
        }
    }

    /** Request fields are assumed to be validated at HTTP ingress. */
    private static boolean validShape(SignedRequest r) {
        if (r == null || !"POST".equals(r.method())
                || !TARGET.equals(r.rawTarget())
                || !CONTENT_TYPE.equals(r.contentType())
                || !validKeyId(r.keyId())
                || !validNonce(r.nonce())
                || !validIdempotencyKey(r.idempotencyKey())
                || r.body() == null || r.body().length > 8192) {
            return false;
        }
        try {
            timestampUtc(r.timestamp());
            return true;
        } catch (IllegalArgumentException invalid) {
            return false;
        }
    }

    private static String sha256Hex(byte[] body)
            throws GeneralSecurityException {
        return HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));
    }

    private static byte[] canonical(
            String audience, SignedRequest r)
            throws GeneralSecurityException {
        String value = String.join("\n",
                SCHEME, audience, r.method(), r.rawTarget(),
                "content-type:" + r.contentType(),
                "x-key-id:" + r.keyId(),
                "x-timestamp:" + r.timestamp(),
                "x-nonce:" + r.nonce(),
                "idempotency-key:" + r.idempotencyKey(),
                "sha256:" + sha256Hex(r.body()));
        return value.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmac(
            byte[] secret, byte[] message)
            throws GeneralSecurityException {
        if (secret == null || secret.length < 32) {
            // Demo provisioning policy, NOT a universal JCA rule.
            throw new GeneralSecurityException(
                    "Test credential must be at least 32 bytes");
        }
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(message);
    }

    private static byte[] decodeTag(String wire) {
        if (wire == null || wire.length() != 47
                || !wire.startsWith(SIGNATURE_PREFIX)) {
            return null;
        }
        String encoded = wire.substring(SIGNATURE_PREFIX.length());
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

    /**
     * Test signer reads ONE immutable snapshot; keyId and secret
     * cannot be taken from different credential versions.
     */
    public static SignedRequest signForTest(
            SigningCredential selected, String timestamp,
            String nonce, String idempotencyKey, byte[] body)
            throws GeneralSecurityException {
        SignedRequest draft = new SignedRequest(
                "POST", TARGET, CONTENT_TYPE, selected.keyId(),
                timestamp, nonce, idempotencyKey, body, null);
        if (!validShape(draft)) {
            throw new IllegalArgumentException("Invalid test fixture");
        }

        byte[] keyCopy = selected.secret();
        try {
            String signature = SIGNATURE_PREFIX
                    + Base64.getEncoder().encodeToString(
                    hmac(keyCopy, canonical(AUDIENCE, draft)));
            return new SignedRequest(
                    draft.method(), draft.rawTarget(),
                    draft.contentType(), draft.keyId(), timestamp,
                    nonce, idempotencyKey, body, signature);
        } finally {
            Arrays.fill(keyCopy, (byte) 0); // Best effort only.
        }
    }

    public static final class Verifier {
        private final String trustedAudience;
        private final CredentialRegistry registry;
        private final NonceStore nonces;
        private final Clock clock;

        public Verifier(String trustedAudience,
                CredentialRegistry registry, NonceStore nonces,
                Clock clock) {
            this.trustedAudience = trustedAudience;
            this.registry = registry;
            this.nonces = nonces;
            this.clock = clock;
        }

        public AuthResult authenticate(SignedRequest r) {
            if (!validShape(r)) {
                return AuthResult.deny(AuthStatus.BAD_REQUEST);
            }
            Credential c;
            Instant now = clock.instant();
            try {
                c = registry.find(trustedAudience, r.keyId());
                if (c == null || c.state() != KeyState.ACTIVE
                        || !SCHEME.equals(c.scheme())
                        || !trustedAudience.equals(c.audience())
                        || !r.keyId().equals(c.keyId())
                        || now.isBefore(c.validFrom())
                        || !now.isBefore(c.validUntil())
                        || !registry.clientEnabled(c.clientId())) {
                    return AuthResult.deny(
                            AuthStatus.INVALID_CREDENTIAL);
                }
            } catch (RegistryUnavailable unavailable) {
                return AuthResult.deny(AuthStatus.UNAVAILABLE);
            }

            byte[] supplied = decodeTag(r.signature());
            if (supplied == null) {
                return AuthResult.deny(AuthStatus.INVALID_SIGNATURE);
            }

            byte[] keyCopy = c.secret();
            try {
                byte[] expected =
                        hmac(keyCopy, canonical(trustedAudience, r));
                if (!MessageDigest.isEqual(expected, supplied)) {
                    // Do NOT try another credential or protocol version.
                    return AuthResult.deny(
                            AuthStatus.INVALID_SIGNATURE);
                }
            } catch (GeneralSecurityException providerFailure) {
                return AuthResult.deny(AuthStatus.UNAVAILABLE);
            } finally {
                if (keyCopy != null) {
                    Arrays.fill(keyCopy, (byte) 0);
                }
            }

            Instant signedTime = timestampUtc(r.timestamp());
            if (signedTime.isBefore(
                        now.minusSeconds(WINDOW_SECONDS))
                    || signedTime.isAfter(
                        now.plusSeconds(WINDOW_SECONDS))) {
                return AuthResult.deny(AuthStatus.NOT_FRESH);
            }

            String nonceKey = "replay:v2:" + trustedAudience
                    + ":" + c.keyId() + ":" + r.nonce();
            Instant expires = signedTime.plusSeconds(
                    WINDOW_SECONDS + NONCE_MARGIN_SECONDS);
            try {
                if (!nonces.claim(nonceKey, expires, now)) {
                    return AuthResult.deny(AuthStatus.REPLAY);
                }
            } catch (NonceUnavailable unavailable) {
                return AuthResult.deny(AuthStatus.UNAVAILABLE);
            }

            // Authenticated principal comes from registry, not key ID
            // naming or client-supplied X-Client-Id/X-Tenant-Id.
            return AuthResult.allow(
                    new Principal(c.clientId(), c.tenantId(), c.scopes()),
                    c.keyId());
        }
    }

    public record Response(int status, String body, boolean reused) {}
    public record Scope(String audience, String clientId,
            String tenantId, String idempotencyKey) {}
    private record Saved(String fingerprint, Response result) {}

    /**
     * One-JVM simplified idempotency. In production use DB
     * transaction/unique constraints and outbox/recovery.
     */
    public static final class IdempotentOrders {
        private final Map<Scope, Saved> done = new HashMap<>();
        private int committed = 0;

        public synchronized Response create(
                Principal principal, SignedRequest r) {
            Scope scope = new Scope(
                    AUDIENCE, principal.clientId(),
                    principal.tenantId(), r.idempotencyKey());
            String fingerprint;
            try {
                fingerprint = String.join("\n",
                        r.method(), r.rawTarget(),
                        r.contentType(), sha256Hex(r.body()));
            } catch (GeneralSecurityException unavailable) {
                throw new IllegalStateException(
                        "Hash provider unavailable");
            }
            Saved previous = done.get(scope);
            if (previous != null) {
                if (!fingerprint.equals(previous.fingerprint())) {
                    return new Response(409,
                            "{\"error\":\"idempotency_conflict\"}",
                            false);
                }
                return new Response(
                        previous.result().status(),
                        previous.result().body(), true);
            }
            int orderId = ++committed;
            Response created = new Response(
                    201, "{\"orderId\":" + orderId + "}", false);
            done.put(scope, new Saved(fingerprint, created));
            return created;
        }

        public synchronized int committedOrders() {
            return committed;
        }
    }

    public static final class Gateway {
        private final Verifier verifier;
        private final IdempotentOrders orders;

        public Gateway(Verifier verifier, IdempotentOrders orders) {
            this.verifier = verifier;
            this.orders = orders;
        }

        public Response handle(SignedRequest request) {
            AuthResult auth = verifier.authenticate(request);
            if (auth.status() != AuthStatus.AUTHENTICATED) {
                int code = auth.status() == AuthStatus.UNAVAILABLE
                        ? 503 : auth.status() == AuthStatus.BAD_REQUEST
                        ? 400 : 401;
                return new Response(
                        code, "{\"error\":\"authentication_failed\"}",
                        false);
            }
            if (!auth.principal().scopes().contains("orders:create")) {
                return new Response(
                        403, "{\"error\":\"forbidden\"}", false);
            }
            return orders.create(auth.principal(), request);
        }
    }

    private static void expect(int expected, Response response,
            String label) {
        if (response.status() != expected) {
            throw new AssertionError(label + ": expected "
                    + expected + ", got " + response.status());
        }
    }

    public static void main(String[] args) throws Exception {
        // Fake keys only. NEVER use actual production credentials.
        byte[] secretA = new byte[32];
        byte[] secretB = new byte[32];
        byte[] secretC = new byte[32];
        Arrays.fill(secretA, (byte) 0x41);
        Arrays.fill(secretB, (byte) 0x42);
        Arrays.fill(secretC, (byte) 0x43);

        SigningCredential pairA =
                new SigningCredential("partner-a-202611", secretA);
        SigningCredential pairB =
                new SigningCredential("partner-a-202702", secretB);
        SigningCredential pairC =
                new SigningCredential("partner-c-202611", secretC);

        Instant from = Instant.parse("2026-01-01T00:00:00Z");
        Instant until = Instant.parse("2028-01-01T00:00:00Z");
        Credential a = new Credential(
                pairA.keyId(), "partner-a", "tenant-42",
                AUDIENCE, SCHEME, KeyState.ACTIVE,
                from, until, 1L, secretA, Set.of("orders:create"));
        Credential b = new Credential(
                pairB.keyId(), "partner-a", "tenant-42",
                AUDIENCE, SCHEME, KeyState.PROVISIONED,
                from, until, 1L, secretB, Set.of("orders:create"));
        Credential c = new Credential(
                pairC.keyId(), "partner-c", "tenant-99",
                AUDIENCE, SCHEME, KeyState.ACTIVE,
                from, until, 1L, secretC, Set.of("orders:create"));

        LocalRegistry registry = new LocalRegistry();
        registry.register(a);
        registry.register(b);
        registry.register(c);

        Clock clock = Clock.fixed(
                Instant.parse("2026-11-28T03:00:30Z"),
                ZoneOffset.UTC);
        SecureRandom random = new SecureRandom();
        LocalNonceStore nonces = new LocalNonceStore();
        IdempotentOrders orders = new IdempotentOrders();
        Verifier verifier = new Verifier(
                AUDIENCE, registry, nonces, clock);
        Gateway gateway = new Gateway(verifier, orders);

        String timestamp = "2026-11-28T03:00:00Z";
        byte[] body = "{\"sku\":\"BK-42\",\"quantity\":2}"
                .getBytes(StandardCharsets.UTF_8);
        String businessIntent = UUID.randomUUID().toString();

        // P0: A ACTIVE. First request commits one order.
        SignedRequest firstA = signForTest(
                pairA, timestamp, newNonce(random),
                businessIntent, body);
        Response first = gateway.handle(firstA);
        expect(201, first, "P0 first request under A");
        if (first.reused() || orders.committedOrders() != 1) {
            throw new AssertionError("Initial order invariant failed");
        }

        // P1: B PROVISIONED but must not authenticate yet,
        // even when its test signer knows secret B.
        SignedRequest pendingB = signForTest(
                pairB, timestamp, newNonce(random),
                businessIntent, body);
        expect(401, gateway.handle(pendingB), "P1 B provisioned");
        if (orders.committedOrders() != 1) {
            throw new AssertionError("Provisioned B ran business");
        }

        // P2: Activate B; both A and B allowed during overlap.
        registry.activate(AUDIENCE, pairB.keyId());
        SignedRequest firstB = signForTest(
                pairB, timestamp, newNonce(random),
                businessIntent, body);
        Response retryB = gateway.handle(firstB);
        expect(201, retryB, "P2 B activated");
        if (!retryB.reused()
                || !retryB.body().equals(first.body())
                || orders.committedOrders() != 1) {
            throw new AssertionError("Cross-key idempotency failed");
        }
        SignedRequest freshA = signForTest(
                pairA, timestamp, newNonce(random),
                businessIntent, body);
        Response overlapA = gateway.handle(freshA);
        expect(201, overlapA, "P3 A overlap");
        if (!overlapA.reused()) {
            throw new AssertionError("A should see previous intent");
        }

        // P3: Key ID B with secret A must not be rescued by fallback.
        SigningCredential wrongPair = new SigningCredential(
                pairB.keyId(), secretA);
        SignedRequest mixed = signForTest(
                wrongPair, timestamp, newNonce(random),
                businessIntent, body);
        expect(401, gateway.handle(mixed), "mixed key ID and secret");

        // Attacker modifies signed Key ID but retains original MAC.
        SignedRequest swapped = new SignedRequest(
                firstA.method(), firstA.rawTarget(),
                firstA.contentType(), pairB.keyId(),
                firstA.timestamp(), firstA.nonce(),
                firstA.idempotencyKey(), firstA.body(),
                firstA.signature());
        expect(401, gateway.handle(swapped), "swapped signed Key ID");

        // Same intent K with DIFFERENT body is a business conflict,
        // even when the new HMAC is perfectly valid.
        byte[] changed = "{\"sku\":\"BK-42\",\"quantity\":3}"
                .getBytes(StandardCharsets.UTF_8);
        SignedRequest conflict = signForTest(
                pairB, timestamp, newNonce(random),
                businessIntent, changed);
        expect(409, gateway.handle(conflict), "changed intent payload");
        if (orders.committedOrders() != 1) {
            throw new AssertionError("Conflict created a second order");
        }

        // Replaying same signed attempt is an AUTH rejection; cannot
        // bypass nonce validation via stored idempotency result.
        expect(401, gateway.handle(firstB), "replay of B attempt");

        // P4: SDK uses ONE immutable snapshot per request.
        AtomicReference<SigningCredential> current =
                new AtomicReference<>(pairA);
        current.set(pairB); // Atomic cutover.
        SignedRequest afterCutover = signForTest(
                current.get(), timestamp, newNonce(random),
                businessIntent, body);
        expect(201, gateway.handle(afterCutover), "SDK cutover to B");

        // Exercise concurrent signers during A/B overlap:
        // each attempt reads a single keyId+secret snapshot.
        ExecutorService pool = Executors.newFixedThreadPool(3);
        CountDownLatch start = new CountDownLatch(1);
        Callable<Void> changer = () -> {
            start.await();
            for (int i = 0; i < 400; i++) {
                current.set((i & 1) == 0 ? pairA : pairB);
            }
            current.set(pairB);
            return null;
        };
        Callable<Void> sender = () -> {
            start.await();
            SecureRandom localRandom = new SecureRandom();
            for (int i = 0; i < 80; i++) {
                SigningCredential selected = current.get();
                SignedRequest signed = signForTest(
                        selected, timestamp, newNonce(localRandom),
                        businessIntent, body);
                Response response = gateway.handle(signed);
                expect(201, response, "concurrent rotation signer");
                if (!response.body().equals(first.body())) {
                    throw new AssertionError(
                            "Concurrent retry changed order");
                }
            }
            return null;
        };
        try {
            Future<Void> switcher = pool.submit(changer);
            Future<Void> sender1 = pool.submit(sender);
            Future<Void> sender2 = pool.submit(sender);
            start.countDown();
            switcher.get();
            sender1.get();
            sender2.get();
        } finally {
            pool.shutdownNow();
        }
        if (orders.committedOrders() != 1) {
            throw new AssertionError("Overlap created duplicate effect");
        }

        // Same signed B request raced across two threads:
        // one accepted, one replay rejected by local atomic nonce.
        SignedRequest raced = signForTest(
                pairB, timestamp, newNonce(random),
                businessIntent, body);
        ExecutorService replayPool = Executors.newFixedThreadPool(2);
        CountDownLatch replayStart = new CountDownLatch(1);
        Callable<Response> replayTask = () -> {
            replayStart.await();
            return gateway.handle(raced);
        };
        try {
            Future<Response> f1 = replayPool.submit(replayTask);
            Future<Response> f2 = replayPool.submit(replayTask);
            replayStart.countDown();
            Response x = f1.get();
            Response y = f2.get();
            int accepted = (x.status() == 201 ? 1 : 0)
                    + (y.status() == 201 ? 1 : 0);
            int rejected = (x.status() == 401 ? 1 : 0)
                    + (y.status() == 401 ? 1 : 0);
            if (accepted != 1 || rejected != 1) {
                throw new AssertionError("Nonce race was not atomic");
            }
        } finally {
            replayPool.shutdownNow();
        }
        if (orders.committedOrders() != 1) {
            throw new AssertionError("Nonce race created new order");
        }

        // P5: Revoke A; a new signed A request must be rejected.
        registry.revoke(AUDIENCE, pairA.keyId());
        SignedRequest signedAfterRevoke = signForTest(
                pairA, timestamp, newNonce(random),
                businessIntent, body);
        expect(401, gateway.handle(signedAfterRevoke),
                "P5 revoked A");
        if (orders.committedOrders() != 1) {
            throw new AssertionError("Revoked A reached business");
        }

        // Revoked key ID is terminal; never recycle it.
        try {
            registry.register(a);
            throw new AssertionError("Recycled revoked Key ID");
        } catch (IllegalStateException expected) {
            // Correct: registry refused the old key identifier.
        }

        // P6: B remains ACTIVE, same principal/business intent.
        SignedRequest stillB = signForTest(
                pairB, timestamp, newNonce(random),
                businessIntent, body);
        Response afterRevokeB = gateway.handle(stillB);
        expect(201, afterRevokeB, "P6 B after A revoked");
        if (!afterRevokeB.reused()
                || !afterRevokeB.body().equals(first.body())
                || orders.committedOrders() != 1) {
            throw new AssertionError("B did not preserve business intent");
        }

        // Registry outage means 503, NOT "try old A".
        registry.setOnline(false);
        SignedRequest whenOffline = signForTest(
                pairB, timestamp, newNonce(random),
                businessIntent, body);
        expect(503, gateway.handle(whenOffline),
                "registry unavailable");
        registry.setOnline(true);

        // Independent nonce-store outage must also fail closed.
        NonceStore offlineNonce = (key, expiresAt, now) -> {
            throw new NonceUnavailable();
        };
        Gateway nonceDown = new Gateway(
                new Verifier(AUDIENCE, registry, offlineNonce, clock),
                orders);
        SignedRequest freshForOutage = signForTest(
                pairB, timestamp, newNonce(random),
                businessIntent, body);
        expect(503, nonceDown.handle(freshForOutage),
                "nonce store unavailable");

        // Signed timestamp older than 300 seconds is rejected.
        SignedRequest tooOld = signForTest(
                pairB, "2026-11-28T02:55:29Z", newNonce(random),
                businessIntent, body);
        expect(401, gateway.handle(tooOld), "timestamp not fresh");

        // Disabling the WHOLE client is distinct from revoking A.
        registry.disableClient("partner-a");
        SignedRequest disabledB = signForTest(
                pairB, timestamp, newNonce(random),
                businessIntent, body);
        expect(401, gateway.handle(disabledB), "client disabled");

        // Independent client C may use same string intent key, but
        // must never read partner-a's previous idempotency response.
        SignedRequest otherClient = signForTest(
                pairC, timestamp, newNonce(random),
                businessIntent, body);
        Response newClientResult = gateway.handle(otherClient);
        expect(201, newClientResult, "other principal scope");
        if (newClientResult.reused()
                || newClientResult.body().equals(first.body())
                || orders.committedOrders() != 2) {
            throw new AssertionError("Cross-principal data leak");
        }

        System.out.println(
                "Rotation, overlap, cutover, revoke, retry, "
                + "concurrency and outages: PASS");
        System.out.println("Orders committed = "
                + orders.committedOrders());
    }
}
```

### Expected output

```text
javac KeyRotationHmacTestDemo.java
java KeyRotationHmacTestDemo

Rotation, overlap, cutover, revoke, retry, concurrency and outages: PASS
Orders committed = 2
```

**Two orders** in the demo: one intent by `partner-a` (multiple retries under A and B all return the same `orderId`), and one independent intent by `partner-c` using **the same `Idempotency-Key` string** under a different principal/tenant. Replaying verbatim requests, revoked keys, conflicts, mixed pairs, and registry/nonce-store outages **do not** create additional orders.

### What the program proves and does not prove

| Scope | Proven by the demo | Not yet proven |
| --- | --- | --- |
| **Signing snapshot** | Each attempt signs with ID and secret from the same `SigningCredential`. | Real SDK has no interceptor/hot-reload mutating data post-signing. |
| **HMAC + Key ID** | B signed with B passes; B ID + secret A fails; no fallback. | Every gateway/proxy in production shares exact canonical behavior. |
| **Rotation state** | `PROVISIONED` B fails, `ACTIVE` B passes, `REVOKED` A fails in demo registry. | Revocation propagated across all regions/edge caches. |
| **Replay** | Two threads sharing `LocalNonceStore` accept at most one attempt. | Shared atomic nonces across JVMs/gateways/regions. |
| **Idempotency** | One JVM dedupes the same intent across two Key IDs of the same principal. | Crash recovery, DB transactions, payment/outbox dedup. |
| **Failure handling** | Registry/nonce store outages fail closed. | Real failovers, timeout/retry policies, cache consistency. |
| **Security boundary** | Principal comes from registry; checks run before business logic. | Ingress blocks duplicates, backend cannot be bypassed, full per-resource authorization. |

**Note:** `LocalRegistry` checks state at one instant prior to computing HMAC. If revocation commits right after lookup and before passing the principal, an **in-flight race** remains. The demo does not claim to solve that race; production needs an explicit in-flight/point-of-use contract and dedicated tests. `LocalNonceStore` and `IdempotentOrders` lack durable transactions; the code is purely pedagogical.

## 11. Complete rotation test matrix

The test suite below uses the convention **Key A and B belong to the same client/tenant**, with distinct secrets; `A=ACTIVE` before cutover, `B=PROVISIONED` then transitions to `ACTIVE`; finally `A=REVOKED`. All authentication tests generate **real MACs with fake secrets** and **fresh nonces**; to test replay, resend the **exact signed request**.

| ID | State/stimulus | Expected outcome |
| --- | --- | --- |
| `ROT-01` | Baseline A ACTIVE, valid scheme/audience/freshness. | HMAC A passes and principal is exact. |
| `ROT-02` | B not yet created; request declares Key ID B. | Unknown credential; no fallback to A. |
| `ROT-03` | B is `PROVISIONED`; MAC with secret B is still valid. | Reject unactivated credential; do not claim nonce. |
| `ROT-04` | B just became ACTIVE at inclusive `validFrom`. | May authenticate B if remaining checks pass. |
| `ROT-05` | B one time unit before `validFrom`. | Reject. |
| `ROT-06` | A/B both ACTIVE in overlap with matching key/secret. | Both pass, yielding **same `clientId`/`tenantId` and expected scopes**. |
| `ROT-07` | Key ID B, HMAC computed with secret A. | Reject signature; do not try A. |
| `ROT-08` | Key ID A, HMAC computed with secret B. | Reject signature; do not try B. |
| `ROT-09` | Change Key ID A→B while keeping MAC A. | Reject; Key ID is a signed field. |
| `ROT-10` | Alter `Idempotency-Key` after signing. | Reject MAC; business intent unchanged. |
| `ROT-11` | B has wrong audience or protocol version. | Policy reject; never downgrade or jump registries. |
| `ROT-12` | SDK reads Key ID B and secret A during hot reload. | Test catches mixed pair; fix with atomic snapshot. |
| `ROT-13` | SDK swaps A/B pair continuously under multi-thread signing. | Each attempt uses **one snapshot**, verifying under its exact key. |
| `ROT-14` | Full request A replayed during overlap. | Nonce replay rejected; never return cached order before auth. |
| `ROT-15` | Retry intent K under B with new nonce, identical body. | HMAC B passes, **no new side effect created**, same result. |
| `ROT-16` | Same intent K under B with different body, validly signed. | Business conflict `409` per illustrative contract; no new effect. |
| `ROT-17` | Request B with same nonce, different timestamp and fresh MAC. | Rejected if nonce scope already claimed under `(audience,keyId,nonce)`. |
| `ROT-18` | A/B happen to use same nonce, each signed with its own secret. | Under **per-key nonce policy**, may count as two attempts; consider principal-wide policy. |
| `ROT-19` | Nonce store times out when B HMAC passes. | `UNAVAILABLE`, fail closed, zero business commits. |
| `ROT-20` | Registry times out during overlap/cutover. | `UNAVAILABLE`, never probe old secrets or fall back anonymously. |
| `ROT-21` | Valid HMAC with timestamp outside window. | Reject `NOT_FRESH` even while credential is ACTIVE. |
| `ROT-22` | A reaches exact exclusive `validUntil`. | Reject; do not accept just because signed pre-expiry. |
| `ROT-23` | Revoke A then send new signed A request with fresh nonce. | Reject credential policy despite valid MAC. |
| `ROT-24` | Key B remains ACTIVE after revoking A. | B continues passing; exact principal and scopes. |
| `ROT-25` | Client-level disablement after revoking A. | B is blocked too, not just A. |
| `ROT-26` | Revoked A re-registered with another secret. | Control plane rejects ID recycling. |
| `ROT-27` | API gateway A receives invalidation, gateway B has not. | Detect stale acceptance; measure revocation enforcement lag. |
| `ROT-28` | Newer revision invalidation event arrives before older event. | Never overwrite `REVOKED` with stale `ACTIVE`. |
| `ROT-29` | Node restarts, cache holds stale A ACTIVE state. | Reconcile policy/watermark before admitting requests. |
| `ROT-30` | Region partitioned, unable to read revocation policy. | Fail closed or adhere to **designed** consistency policy; never silently accept past SLA. |
| `ROT-31` | Proxy changes header **name** `X-Key-Id` to `x-key-id`. | Valid if only field-name casing changed; signed per canonical name. |
| `ROT-32` | Proxy uppercases Key ID **value**. | Reject grammar/MAC per V2. |
| `ROT-33` | Two `X-Key-Id` or two `Idempotency-Key` headers differing in name case. | Ingress rejects duplicates; never pick first/last. |
| `ROT-34` | Proxy rewrites signed raw URI/query, JSON body, or `Content-Type`. | MAC mismatch or trust-boundary rejection; never probe variants. |
| `ROT-35` | Proxy changes `Host`/`:authority` leading to different audience. | Trusted-route binding and registry audience block cross-service misuse. |
| `ROT-36` | Client sends forged `X-Authenticated-Client`. | Backend ignores external header; principal comes from verifier. |
| `ROT-37` | A/B credentials map to different tenants. | Test **fails** before activating B; prevent cross-tenant drift. |
| `ROT-38` | B accidentally granted `orders:admin` while A had only `orders:create`. | Policy diff test fails; never escalate privileges via rotation. |
| `ROT-39` | A/B have valid full MACs, client lacks order-creation scope. | Authentication may pass; authorization still returns `403`. |
| `ROT-40` | Credential B exists in credential store, secret manager lacks B. | Fail closed/alert; never read A to verify B. |
| `ROT-41` | Client B has signing bug right after cutover while A is unrevoked. | Roll back to A **only if change/security policy permits**. |
| `ROT-42` | Secret A compromised and A REVOKED, B signer broken. | **Never re-enable A**; fix B / issue C per incident runbook. |
| `ROT-43` | Request authenticated under A pre-revocation, job commits post-revocation. | Outcome follows **in-flight policy**; test point-of-use if required. |
| `ROT-44` | Revoke A commits, admin response lost. | Idempotent retry/reconciliation; never revert to ACTIVE. |
| `ROT-45` | SDK logs debug secrets A/B, full signatures, or canonical requests. | Security test fails; audit allowlists, rotate if real secrets exposed. |
| `ROT-46` | Rotate under high load with circuit breakers/tracing active. | Never bypass HMAC/authorization; meet latency/error budgets. |
| `ROT-47` | Secret B accidentally equals secret A bytes. | Provisioning/material-independence policy test fails; signing Key ID does not isolate secrets. |
| `ROT-48` | Two different principals use identical idempotency key K. | Independent scopes; never expose each other's cached responses. |

**Distinguish three outcomes:** request **authenticated**, request **authorized**, and business **created a side effect**. Test `ROT-15` can yield two authentication accepts yet **one** business commit; `ROT-14` yields only one authentication accept because the old nonce is blocked.

## 12. Concurrency testing, fault injection, and consistency

### 12.1. Setting up an integration test with at least two verifiers

```text
Client A/B signer
   → Load balancer / API Gateway
       ├── Verifier-1 (registry cache v12)
       └── Verifier-2 (registry cache v12)
   → Shared credential registry (revisioned)
   → Shared atomic nonce store
   → Business service + transactional idempotency DB + outbox
```

Sequential test plan:

1. Provision **fake credentials A/B** with independent secrets, identical principal, and declared scope; never use production credentials.
2. Record baseline `A ACTIVE` with fresh signed requests through both verifiers.
3. Activate B in the registry, record **commit revision/timestamp**, and send B attempts to each verifier until state matches SLA.
4. Use a **barrier** to launch hundreds of client requests interleaving A/B during overlap; each attempt has its own CSPRNG nonce and a pre-designed set of `Idempotency-Key`s.
5. Assert principal/tenant/scope, status codes, and **committed business effect counts**, not merely successful HMACs.
6. Cut over client to B; track traffic share by **credential fingerprint/version** (never logging secrets) to catch any callers still on A.
7. Commit A revocation and emit invalidation; send fresh signed A requests with fresh nonces to every verifier via a **benign test endpoint**, measuring **last acceptance / first denial**.
8. Maintain B traffic to verify revoking A **does not accidentally block B**.
9. Repeat across node restarts, rolling deploys, failovers, cache refreshes, lost invalidation events, clock skew, and retries after lost responses.
10. Evaluate against **SLA/consistency policy**, marking `NOT_COVERED` for any unverified component.

**Never use `Thread.sleep(24h)` to test expiry** or “wait to see if a race triggers”: inject clocks in unit/component tests and use precise fault injection/barriers in integration tests.

### 12.2. Fault injection by cut point

| Injected fault | Observation | Invariant to verify |
| --- | --- | --- |
| B provisioned but not yet ACTIVE. | SDK B already sending requests. | Do not accept B early; no fallback to A. |
| B ACTIVE, gateway has not refreshed registry. | B receives `401` in one region. | Error stays within propagation policy; no auto-bypass. |
| B secret manager unavailable. | Unable to compute/verify HMAC. | Fail closed; never use A to verify B. |
| SDK hot reloads between `getKeyId` and `getSecret`. | Mixed pair under bad design. | Atomic snapshot eliminates this race. |
| A revoke commits, invalidation event lost. | Gateway keeps stale A ACTIVE. | Detection, bounded latency, or fail closed per SLA. |
| Invalidation `REVOKED@102` arrives before `ACTIVE@101`. | Out-of-order delivery. | Monotonic revisions; never resurrect A. |
| Gateways A and B have skewed clocks. | Timestamp freshness diverges. | Monitoring, policy drift alerts; never “widen window” arbitrarily. |
| Shared nonce store fails over during overlap. | Uncertain whether a request was claimed. | Never blindly retry business or wipe replay state; fail closed. |
| Idempotency DB commits, HTTP response lost. | Client switches A→B and retries intent K. | Exactly one business effect; returns stored result/recovers. |
| Worker crashes after business commit before saving idem result. | Incomplete record if separate transactions. | Transaction/outbox/reconciliation prevents duplicates. |
| Gateway verifies A, operator revokes A before backend commit. | In-flight auth completed. | Point-of-use/in-flight contract upheld; do not assume edge check suffices. |
| Registry primary switch/replica lag. | Divergent states/revisions read. | Never accept stale ACTIVE outside consistency policy. |
| Client cuts over to B, then B revoked for compromise. | Both keys may become unusable. | Never revive compromised A; issue C / contain per incident. |

### 12.3. A dangerous race example

```text
T0 Registry: A ACTIVE, revision 100
T1 Gateway-1 caches A ACTIVE, revision 100
T2 Admin revokes A -> registry revision 101
T3 Gateway-2 receives revision 101, rejects A
T4 Gateway-1 misses invalidation; still accepts signed A
T5 Production dashboard says "rotation complete"
```

If `T4` happens **outside the revocation enforcement SLA**, never report PASS merely because the registry says REVOKED. Audit cache TTLs, subscriber health, version watermarks, reconciliation, and gateway/backend channels. **One final state check at the verifier** narrows the race, but **does not prevent** revocation occurring immediately afterward; strong in-flight guarantees require point-of-use coordination.

## 13. Testing time boundaries and key lifecycles

A credential may carry constraints:

```text
validFrom <= verifierNow < validUntil
state = ACTIVE
trustedAudience = credential.audience
protocol = allowedScheme
clientAccount = ENABLED
```

Test **exact boundaries**:

| Scenario | Expected |
| --- | --- |
| `now = validFrom - 1ms` | Credential unusable. |
| `now = validFrom` | Valid time-wise, if ACTIVE. |
| `now = validUntil - 1ms` | Valid per policy. |
| `now = validUntil` | Expired; reject. |
| A revoked with 10 minutes left in validity. | Reject immediately per policy; expiry never “saves” A. |
| B ACTIVE before `validFrom` due to provisioning bug. | Still reject. |
| Key ID B present in one region's registry before ACTIVE state. | Region must not pass solely due to secret's presence. |
| Server clock skews ±a few seconds. | Behavior stays consistent with signed freshness and credential validity; alert on NTP drift. |

**The decision timestamp must be explicitly defined.** For instance, use the server clock at start of verification or a policy snapshot at a checkpoint; never confuse `signedTimestamp` with `credential.validFrom/Until`: a client-signed timestamp never extends an expired or revoked credential's usable life.

### Rotation and replay TTLs are not shared

- **Credential expiry/revocation:** determines whether a key may authenticate right now.
- **Nonce TTL:** prevents reusing a signed attempt during the freshness window.
- **Idempotency retention:** duration supporting business retries for an intent.

Never apply a single 300-second TTL to all three just because all three store state. Revocation never authorizes wiping the nonce store, and idempotency retention can far exceed overlap/rotation duration.

## 14. Retries, idempotency, and commit outcomes during rotation

An HTTP retry must assume the **initial attempt's outcome is unknown**:

```mermaid
sequenceDiagram
    participant C as Client signer
    participant V as HMAC verifier
    participant I as Idempotency store
    participant B as Business DB

    C->>V: Attempt 1: key A, nonce N1, idem K, MAC A
    V->>V: Credential A ACTIVE, MAC/freshness/nonce pass
    V->>I: Reserve K under principal partner-a
    I->>B: Commit order and idempotency result atomically
    B-->>I: orderId = 42
    Note over C,I: Response lost AFTER commit
    C->>C: Cutover A to B
    C->>V: Attempt 2: key B, nonce N2, same idem K, MAC B
    V->>V: Credential B ACTIVE, new nonce, MAC/freshness pass
    V->>I: Lookup same principal + K + same fingerprint
    I-->>C: Same result orderId = 42, no second commit
```

**Three mandatory testing principles:**

1. **Every attempt authenticated independently:** Retrying under B must never skip MAC/nonce checks because `Idempotency-Key` is present. Retries using a revoked A must be rejected **before** reading cached responses.
2. **Scope by principal/tenant, not credential Key ID:** A and B share an owner, while key ID is a secret version that changes during rotation.
3. **At-most-once business effects require durable atomicity/recovery**, not merely an in-memory `HashMap` from the demo. For payments/emails, use provider idempotency, transactional outbox, consumer dedup, or reconciliation.

### Bugs to actively probe for

```java
// WRONG: rotation splits the same intent K into two namespaces.
String cacheScope = keyId + ":" + idempotencyKey;

// MORE APPROPRIATE, once both HMAC and authorization pass:
String cacheScope = audience + ":" + authenticatedClientId
        + ":" + tenantId + ":" + idempotencyKey;
```

This is scope pseudocode, **not a complete production key structure**: you need unambiguous serialization, policy-compliant hashing/HMAC, unique indexes, request fingerprints, and retention.

## 15. Rollback, revocation, and incident rotation

Rollback during rotation is often confused with “re-enabling an old secret”:

| Scenario | What can be done? | What must not be done? |
| --- | --- | --- |
| B just became ACTIVE while client SDK B is unready; A is still ACTIVE and safe. | Per change policy, client may **temporarily revert to A**, fix B, and keep bounded overlap. | Never extend overlap indefinitely or skip auditing. |
| A was REVOKED after planned cutover. | Fix B or issue **key C / secret C** to recover. | Never recycle Key ID A or re-enable revoked secret A. |
| A exposed in logs; urgent move to B needed. | Contain, revoke A per incident policy, activate valid B, and audit privileges. | Never keep A ACTIVE due to rising 401 metrics; never use nonce TTL instead of revocation. |
| Key B provisioned to wrong tenant/scope. | Halt/revoke B, fix provisioning, issue C; audit business impact. | Never treat a valid HMAC under B as valid authorization. |
| B's secret manager temporarily out. | Fail closed, shed traffic / recover ops; consult change policy for A **if still safe**. | Never try secret A to verify requests declaring B. |
| Regions hold inconsistent registry snapshots. | Measure/fix propagation, reconcile revisions, apply controlled availability plan. | Never relax credential validation or skip state checks due to infra errors. |

**Secret exposure changes priorities:** even if A is still ACTIVE for overlap, an attacker holding A can **sign fresh timestamps and nonces**. Once compromise is confirmed, rotation must follow **incident revocation**, not routine maintenance.

### Is the key material truly independent?

Security tests should confirm secret B was provisioned from an appropriate random source and differs from A; production applications should **not log or compare raw secrets** to generate evidence. Use provisioning metadata/audits or controlled checks inside the secret manager/HSM under least privilege. A Key ID is not a secret, and signing Key ID creates zero secret isolation if two credentials **actually share the same secret**.

## 16. Metrics, auditing, and alerts during rollout

A rollout can track:

| Signal | Interpretation | Security note |
| --- | --- | --- |
| `auth_attempts_by_credential_version` | How many attempts still use A/B over time. | Avoid raw Key ID as high-cardinality metric label; use version buckets or permitted pseudonyms. |
| `invalid_signature_rate` | Catches mixed key pairs / SDK canonicalization bugs. | Never log supplied/expected HMACs. |
| `invalid_credential_rate` | Catches B not yet ACTIVE, A revoked, or propagation lag. | Distinguish internal reason codes; keep external responses generic. |
| `nonce_replay_rejections` | Catches clients resending verbatim attempts. | Never log raw nonces/full requests. |
| `credential_registry_lookup_latency_ms` | Shows cache/failover/secret-manager impact. | Never log `secretRef`/raw configs. |
| `registry_cache_revision_skew` | Registry revision lag across gateways. | Never allow stale ACTIVE beyond SLA. |
| `credential_revocation_enforcement_lag_ms` | From revocation commit until last verifier stops accepting A. | Define clear measurement method and coverage. |
| `idempotency_reused_results` | Post-B retries returning prior outcomes. | Verify identical business effect counts and conflict errors. |
| `business_duplicate_intents_total` | Alerts on duplicate orders/payments. | Never rely solely on HTTP 201 counts as proof. |
| `authz_denied_total` | Verifies B does not alter tenant/scope behavior post-cutover. | Never merge into a single bucket with authn failures. |

### Illustrative audit event

```json
{
  "eventType": "CREDENTIAL_ROTATION_CHECK",
  "changeId": "change-2026-281",
  "audience": "orders-api-prod",
  "credentialRef": "fp-v1:masked",
  "credentialStage": "REVOKED",
  "registryRevision": 1194,
  "gatewayId": "gw-b",
  "authOutcome": "REJECTED",
  "observedAtUtc": "2026-11-28T03:10:01Z"
}
```

Never log secrets A/B, raw canonical requests, full signatures, `Authorization` headers, nonces, or sensitive bodies. `credentialRef` can be a pseudonym using a **dedicated, versioned, ACL-protected audit HMAC key**, separate from request-signing HMAC keys. Logs provide checkpoint evidence rather than replacing registry state and DB ledgers.

### “Rotation complete” indicators must be conditional

A dashboard showing **100% B traffic** can hide a gateway still caching A ACTIVE or an idle client that sent zero requests during the measurement window. Require **explicit revoked-A negative probes at every verifier**, revision evidence, and SLAs—never merely “A traffic dropped to zero”.

## 17. CI plan and handoff evidence

| Tier | Suggested cadence | What to test |
| --- | --- | --- |
| **Unit** | Every PR | Signer snapshots, exact lookup, canonical bytes, timestamp/nonce, state transitions, key ID signing, identity mapping. |
| **Component** | Every PR or nightly | Fake/real-container registry, activation/revocation, revisions, positive/negative caches, bounded TTLs. |
| **API integration** | Every release | HTTPS, real gateway/HTTP client, HTTP/1.1/2, duplicate headers, raw URI/body, authn/authz. |
| **Concurrency** | Nightly or scheduled | Signer hot-reload A/B, nonce atomicity, same-intent retries, multi-instance consistency. |
| **Fault injection** | Nightly or pre-infra changes | Registry/secret manager outages, stale caches, lost invalidations, failovers, post-commit lost responses. |
| **Security/incident drill** | Periodic | Compromised key revocation, generic responses, zero secret logs, last-acceptance SLA, client suspension. |
| **Load/soak** | Per SLO | Rotation under rising fixture traffic; latency/error budgets and memory/cache pressure. |

**Test data:** use dedicated test credentials only, random secrets or **fixed dummy bytes** for test vectors, harmless HTTP bodies, isolated test IDs, injectable clocks, and safe fixture cleanup. Never wipe the production nonce store to rerun regressions. Never enable raw request logging to compare MACs.

### Reproducible report template

```text
Scenario: Planned HMAC key rotation A -> B
Environment: integration / sandbox
Audience: orders-api-prod (fixture)
Principal: partner-a (synthetic)
Key A reference: <AUDIT_FINGERPRINT_A>
Key B reference: <AUDIT_FINGERPRINT_B>
Protocol: HMAC-SHA256-V2
Registry revision B activated: <REVISION>
Overlap start: <UTC>
Client cutover commit: <UTC>
Registry revision A revoked: <REVISION>
All verifier instances probed: <GATEWAY_IDS>
Last A acceptance after revoke: <TIME_OR_NONE>
Revocation enforcement SLA: <POLICY_VALUE>
B HMAC verify after A revoke: PASS / FAIL
Authz/tenant equivalence A vs B: PASS / FAIL
Same intent K, A then B retry: PASS / FAIL
Business side effects for intent K: <COUNT>
Replay/nonce store shared: PASS / FAIL / NOT_COVERED
Registry outages/partial failover: PASS / FAIL / NOT_COVERED
Proxy duplicate/raw target handling: PASS / FAIL / NOT_COVERED
Overall result: PASS / FAIL / NOT_COVERED
```

`<...>` are placeholders, not executed results. If the suite **has not** traversed a real proxy or multi-region topology, record `NOT_COVERED` rather than claiming production readiness.

## 18. Scenario exercises

### Exercise 1 — Valid secret B yet still 401

B has the right secret and a properly computed signature; registry B is still `PROVISIONED`. Why does authentication fail?

**Hint:** Credential state is a precondition for authentication. Secret possession and valid HMAC **are insufficient** when policy is not yet ACTIVE.

### Exercise 2 — B ID, A secret

SDK hot reload reads `X-Key-Id=B` from new config while holding secret A from old config. The team wants verifiers to probe both A and B on every request to “avoid downtime”. Where is this wrong?

**Hint:** Breaks credential version binding, policy/auditing, and expands attack surface. Use `AtomicReference<SigningCredential>` or atomic snapshots, keeping exact server lookup on B and rejecting MAC mismatches.

### Exercise 3 — Client switches to B, but gateway B has not updated

One gateway has B `ACTIVE`, while another still does not know B. Where is the fault, and what must the test record?

**Hint:** Registry/cache propagation. Record commit revision/time, per-gateway observed revisions, expected activation SLA, and fail-closed behavior—never fix signatures by trying another key.

### Exercise 4 — Key A revoked, request still fresh

A is revoked at `03:01Z`; an A-signed request timestamped `03:00Z` arrives at `03:01:05Z` with a valid MAC and fresh nonce. Should it be accepted?

**Hint:** No, under a contract where revocation takes effect at the verifier. A fresh timestamp never overrides revocation policy.

### Exercise 5 — Retry across Key IDs

POST A committed order 42, then the client lost the response; it retries with B, a fresh nonce, and the same `Idempotency-Key`. The backend creates order 43. Where is the bug?

**Hint:** Idempotency scoped by Key ID or broken transaction/recovery. Scope by authenticated principal/tenant/intent plus fingerprint, backed by durable business uniqueness/atomic results.

### Exercise 6 — “Rotation complete” from metrics

Traffic using A hits 0 after 10 minutes. Can you conclude A is blocked across all gateways?

**Hint:** No. Client A might be offline; gateways might still hold stale `ACTIVE` caches. Require explicit negative A probes, registry revisions, and enforcement SLAs.

### Exercise 7 — Identical signed nonces under A and B

During overlap, A and B send the same nonce, each with its own valid signature. Must request B always be blocked?

**Hint:** Depends on nonce namespace. Scoped by `(audience,keyId,nonce)`, they are two credential scopes; if the contract requires principal-wide uniqueness, claim by authenticated principal rather than guessing.

### Exercise 8 — B receives extra admin privileges

A held only `orders:create`, while B was accidentally provisioned with `orders:admin`. HMAC B passes. Did rotation pass?

**Hint:** No. Test principal/tenant/scope/policy diffs and resource-level authorization; rotating keys must never grant new privileges.

### Exercise 9 — Secret A appears in logs

The team provisioned B but has not cut over yet. Should they extend A's overlap by 7 days to avoid downtime?

**Hint:** Must follow incident policy. An exposed secret allows signing fresh requests with fresh nonces/timestamps. Contain/revoke A, switch safely to B or issue C; assess blast radius vs. availability rather than blindly extending overlap.

### Exercise 10 — Invalidation events arrive out of order

A gateway receives `REVOKED(A)@revision105` followed by `ACTIVE(A)@revision104`. What bug occurs if applying last-arrived?

**Hint:** Re-activates a revoked key from a stale event. State application must enforce monotonic revisions and reconcile with the registry.

### Exercise 11 — Transaction commits post-revocation

A authenticated at the gateway before the operator revoked it, yet business commits after revocation. Did the HMAC verifier fail?

**Hint:** Depends on the **in-flight revocation contract**. To forbid business side effects post-revocation, add point-of-use authorization/transaction barriers rather than relying solely on initial verification.

### Exercise 12 — 503 errors during rotation

The registry is unavailable, and the verifier uses cached secret A to verify requests declaring ID B. Why must this stop?

**Hint:** Wrong credential identity, risks using revoked keys, and degrades security. Fail closed or follow a designed cache-freshness recovery policy; never substitute another secret on dependency failure.

## 19. Rotation testing checklist and conclusion

Before marking a rotation test suite **PASS**:

- [ ] Milestone plan `PROVISIONED → ACTIVE → overlap → cutover → REVOKED` with explicit owners, change IDs, and timestamps.
- [ ] Credential B has a **distinct Key ID + independent secret** from A; zero ID/secret reuse within the trust domain.
- [ ] Registry maps A/B to the exact authenticated client, tenant, audience, scheme, and scopes **without privilege escalation**.
- [ ] B cannot authenticate while `PROVISIONED` or before `validFrom`; A is blocked at exclusive `validUntil` or upon revocation.
- [ ] Canonical HMAC signs **Key ID**, audience, method, raw target, selected headers, body digest, timestamp/nonce, and `Idempotency-Key` if part of the contract.
- [ ] Signer and verifier both use the **exact Key ID + secret pair of the attempt**, never probing other secrets or downgrading versions.
- [ ] SDK selects an **atomic** credential snapshot per HTTP attempt, never reading two uncoordinated fields during hot reload.
- [ ] Full HMAC-SHA256 tags are verified via proper byte comparison; HTTP ingress blocks duplicate security headers and URI/body ambiguity.
- [ ] A/B overlap passes independently when policy permits; every attempt has fresh timestamp/nonce/signature without bypassing the replay store.
- [ ] Nonce store claims atomically across the shared topology; TTL aligns with signed timestamp freshness and is never cleared on rotation.
- [ ] Business intent retries across A/B keep a **stable `Idempotency-Key`**, deduplicating by authenticated principal/tenant with **at-most-one** business effect.
- [ ] Same idempotency key with altered fingerprint returns conflict; distinct principals cannot read each other's cached results.
- [ ] Cutover to B is proven via both client signer and filtered verifier telemetry, not solely by registry B `ACTIVE`.
- [ ] Revocation of A carries revision/time audits, cache invalidation/reconciliation, and **measured enforcement SLAs** across all required gateways.
- [ ] Revoked A is rejected even with valid MAC and fresh nonce; B keeps working when only A is revoked.
- [ ] Failovers, lost/out-of-order invalidations, stale caches, and node restarts never resurrect A.
- [ ] Registry/KMS/nonce store unavailability **fails closed**, never using A to verify B requests or blindly granting principals.
- [ ] In-flight revocation policy is explicit; if business commits post-revocation are forbidden, test point-of-use/transactional controls.
- [ ] Proxies/gateways protect trusted audience, preserve signed values, and never trust caller-sent forwarded/identity headers.
- [ ] Authentication ≠ authorization: valid HMAC with B must still pass scope, tenant, and resource checks.
- [ ] Planned rollback to A is allowed only when A **is still ACTIVE and safe**; never re-enable keys revoked due to compromise.
- [ ] Never log shared secrets A/B, full signatures, raw canonical requests, or sensitive bodies while debugging rotation.
- [ ] Test across **at least two instances** if production runs clustered, including fault injection and business ledger/outbox assertions.
- [ ] Reports record `PASS/FAIL/NOT_COVERED` per boundary, separating **registry commit** from **observed enforcement**.

**Conclusion:** **Key rotation testing is far more than successfully signing with a new secret.** A trustworthy process must prove **exact Key ID/secret/version on every attempt**, atomic client cutover, bounded overlap, old-key revocation enforced across gateways within SLA, intact HMAC/freshness/nonce protections, unchanged principal privileges, and **retries of the same business intent creating zero duplicate side effects**. Java 17 unit evidence validates only the core logic; production readiness also requires **HTTP gateways, shared stores, multi-instance concurrency, cache consistency, failure injection, and business ledgers**.
