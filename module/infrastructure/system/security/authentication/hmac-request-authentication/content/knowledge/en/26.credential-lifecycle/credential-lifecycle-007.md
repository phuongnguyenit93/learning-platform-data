# Credential Revocation: Revoking HMAC Credentials on Time, in Scope, and Verifiably

A partner calls an API using `X-Key-Id: partner-a-202611` and an HMAC-SHA256 signature. Today operations discovers that credential's shared secret appeared in an unauthorized log. Even though the server checks timestamps and nonces, anyone holding that secret can craft **brand-new requests** with a current timestamp, fresh nonce, and valid HMAC. To stop abuse, the system must **revoke the credential** — not merely delete logs, shorten nonce TTLs, or rename the Key ID.

**Credential revocation** is an issuer's decision rendering **a credential permanently disallowed from authenticating requests** as of its published effective time, even when a request's MAC is cryptographically valid. The hard part is not just flipping status from `ACTIVE` to `REVOKED`: there are also **gateway caches**, multiple regions, in-flight requests, registry outages, rotation overlaps, audits, and migrating clients to new credentials.

The **Credential revocation** lesson belongs to the **Credential lifecycle** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module scope covers designing HTTP request authentication using **HMAC with a shared secret** and canonical requests protecting method, URI, headers, or body; practicing signature verification, timestamp/nonce replay protection, key rotation management, proxy/gateway testing, and distinguishing **authentication** from **authorization**. This lesson focuses on revocation rules, distributed consistency boundaries, and verification checks needed so a revoked credential **genuinely stops being accepted**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **credential revocation**, secret rotation, credential expiry, client suspension, permission revocation (**authorization**), and audit data deletion.
2. Design a `PROVISIONED → ACTIVE → REVOKED` lifecycle where **`REVOKED` is terminal**, issuing a new key ID whenever issuing a new secret.
3. Describe exact eligibility criteria: **trusted audience, exact Key ID, state, validity window, protocol version, and principal status**.
4. Explain why a valid MAC, fresh timestamp, and unused nonce **cannot override a revocation order**; conversely, why a nonce store cannot remediate a leaked secret.
5. Analyze **revocation effective time**, revocation propagation SLA, stale caches, invalidations, failovers, region partitions, and races with in-flight requests.
6. Implement a **Java 17** example using HMAC-SHA256, signed Key ID, timestamp/nonce, a revisioned registry, key revocation, final state rechecking before returning a principal, and negative tests.
7. Build tests for **key rotation overlap**, revoking one key, disabling an entire client, error paths, concurrent replays, and gateways/proxies.
8. Establish a safe revocation runbook, post-revocation request investigation procedures, and secret-free metrics/audits.

## 2. What Does Revocation Actually Mean?

An HMAC system may issue multiple credentials to the same client:

```text
clientId = partner-a, tenantId = tenant-42
audience = orders-api-prod

Key ID                  Secret            State
partner-a-202611        Secret A          ACTIVE
partner-a-202702        Secret B          ACTIVE (rotation overlap)
partner-a-202608        Secret Z          REVOKED
```

Suppose the verifier receives:

```http
POST /v1/orders?channel=partner HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-202608
X-Timestamp: 2026-11-28T02:00:00Z
X-Nonce: Zq8DxKtUokcwPGNj3d_yvQ
X-Signature: v1=<BASE64_FULL_HMAC_SHA256>

{"sku":"BK-42","quantity":2}
```

`<...>` is a placeholder. Even though the requester knows **Secret Z** and signs the exact canonical bytes, the verifier must **reject at credential eligibility** because `partner-a-202608` is `REVOKED`.

| Property | Does a valid MAC prove it? | What does revocation add? |
| --- | --- | --- |
| Caller knows the secret for the Key ID | Can prove possession of the secret via MAC. | Whether that secret **is still permitted for use** is a separate policy decision. |
| Signed method/URI/body fields are intact | Yes, if the canonical contract covers enough fields. | Does not grant authentication when the credential is revoked. |
| Timestamp is fresh | No; requires freshness check. | A credential can be revoked **while timestamps remain fresh**. |
| Nonce is unused | No; requires atomic nonce claim. | A fresh nonce does not legitimize a revoked key. |
| Client is allowed to create orders | No; requires authorization. | Revocation blocks credential authentication altogether, while resource permissions are checked separately. |

**Revocation is a server-side trusted decision**, not a bit the client can send. Never accept headers like `X-Credential-State: active`, `X-Revoke: false`, or `X-Client-Role: admin` as truth.

### Revoking a Credential vs. Disabling a Client

- **Revoke one credential:** only that key ID/secret version is revoked. Another **separately issued and `ACTIVE`** key for the same client may continue authenticating.
- **Disable/suspend the entire client:** all credentials mapping to that client must be blocked per policy, including new keys while the client-level ban remains active.
- **Revoke scope/permissions:** the client may still authenticate, yet authorization denies disallowed methods/resources/tenants. If scopes live alongside credential data, entitlement changes also require cache invalidation.
- **Expire key:** policy rejects based on `validUntil` without a manual administrative revocation event; typically uses an **exclusive** upper bound.
- **Rotation:** scheduled secret replacement via a new key ID; overlap is a window where **both credentials are allowed**, not equivalent to keeping a revoked key alive.

## 3. Credential Lifecycle: States and Invariants

An illustrative state machine:

```mermaid
stateDiagram-v2
    [*] --> PROVISIONED
    PROVISIONED --> ACTIVE: activate
    PROVISIONED --> REVOKED: cancel
    ACTIVE --> REVOKED: revoke / compromise
    ACTIVE --> EXPIRED: validity ends
    PROVISIONED --> EXPIRED: validity ends
    EXPIRED --> REVOKED: administratively revoke
    REVOKED --> [*]: retire after audit/retention

    note right of REVOKED
        Terminal for this key ID.
        To continue: issue a new key ID and new secret.
    end note
```

There is no single universal state machine enum across all HMAC APIs. Systems may compute `EXPIRED` from time rather than storing an enum value, or include a `SUSPENDED` state recoverable through a dedicated workflow. **Revocation of a compromised secret should be treated as irreversible for that key ID and secret.**

| Invariant | Meaning |
| --- | --- |
| `ACTIVE` is necessary, **not sufficient**, for authentication to succeed. | Must still verify full HMAC, freshness, and nonce. |
| `REVOKED` must never transition back to `ACTIVE` with the same key ID. | Prevents reusing leaked secrets and corrupting audit/nonce namespaces. |
| Never **recycle a Key ID** for a different secret. | Preserves history, cache consistency, and replay key semantics. |
| Registry must maintain **monotonic revisions/event sequences** for state changes. | Detects stale snapshots and reconciles rollouts/failovers. |
| Credentials bind **audience, scheme, `clientId`/`tenantId`, and validity**. | Prevents cross-service/cross-tenant misuse and downgrades. |
| Revocation events must be issued by an **authorized authority**. | Prevents unauthorized attackers from disabling someone else's credentials. |
| Never delete legitimately retained evidence just to "make the key disappear." | Needed for investigation, reconciliation, and retention compliance. |

### Does Revoking Require Immediately Deleting the Secret?

When a credential is revoked, ideally the key stops verifying requests and **key material is retired/deleted per policy**, yet deleting the secret from a vault **does not guarantee** copies in caches/JVMs/HSMs vanished. Conversely, flipping `state=REVOKED` in the DB while verifier caches keep serving `ACTIVE` still fails to block requests.

You must coordinate **state enforcement, cache invalidation, propagation, memory lifetimes, and secret destruction**. Audits typically retain **metadata** about the key ID/revocation, never the raw secret.

## 4. Reasons a Credential Must Be Revoked

| Situation | Risk | Recommended Action by Severity |
| --- | --- | --- |
| Shared secret appears in unauthorized logs/APM/tickets. | Attacker can sign **new requests**. | Contain logs, **revoke/rotate**, audit access and business impact. |
| Client host or CI runner is compromised. | Secret and signing capability may be abused. | Revoke affected credentials, investigate signed requests. |
| Credential issued to wrong client/tenant/audience. | Cross-tenant leakage or privilege confusion. | Immediately revoke wrong ID and fix registry/ACL. |
| Contract ends / partner offboarding. | Client should no longer authenticate. | Revoke all associated credentials; consider client disable. |
| Key rotation complete. | Old secret no longer needed; widens blast radius if left `ACTIVE`. | Revoke old key at agreed cutover milestone. |
| Key expired. | Validity policy ended. | Reject per `validUntil`; clean up/archive metadata appropriately. |
| Anomalous credential signing behavior detected. | Possible misuse or stolen secret. | Verify evidence, contain/revoke per incident runbook. |
| A scope is no longer appropriate. | Caller holds overly broad privileges. | Revoke/adjust authorization per model; not always necessary to delete all credentials. |

**You do not need to prove who stole the secret before revoking.** During incident response, urgent decisions may rely on credible risk signals, while logging the decision-maker, reason, impact, and effective time in the audit trail.

### An Attacker Holding the Secret Still Generates Fresh Nonces

```text
Secret leaked = knows K

Attacker picks:
  method = POST
  target = /v1/orders?channel=partner
  timestamp = current time
  nonce = 16 fresh random bytes
  body = payload of their choice

signature = HMAC-SHA256(K, canonicalRequest)
```

Timestamp windows and atomic nonce stores only stop **nonce-based request replays**, not crafting brand-new requests once the sender knows the secret. Credential revocation is evaluated **before accepting a valid MAC as authentication**. Once revoked, **every attempt** under that key ID is rejected, even requests never seen before.

## 5. Credential Registry Contract Needed for Accurate Revocation

Define an illustrative schema:

| Field | Example | Role |
| --- | --- | --- |
| `keyId` | `partner-a-202611` | Unique ID of **one credential version**. |
| `audience` | `orders-api-prod` | Valid only for a specific service/environment. |
| `clientId` | `partner-a` | Identity mapped after successful verification. |
| `tenantId` | `tenant-42` | Input to tenant/resource policy. |
| `scheme` | `HMAC-SHA256-V1` | Permitted protocol/canonicalization. |
| `state` | `ACTIVE / REVOKED` | Determines eligibility. |
| `validFrom` | `2026-11-01T00:00:00Z` | Disallowed prior to this instant. |
| `validUntil` | `2027-03-01T00:00:00Z` | Expires at **exclusive boundary**. |
| `revokedAt` | `2026-11-28T02:01:00Z` | Effective time of revocation decision per policy. |
| `revision` | `1459` | Monotonically incremented on record for cache comparison. |
| `secretRef` | `vault://opaque-id` | **Internal** reference, never emitted to HTTP/logs. |
| `revocationReason` | `EXPOSURE_CONFIRMED` | **Filtered** reason code, without raw incident evidence. |

This is a teaching model, not a mandatory HTTP or vault vendor schema. Some systems keep `clientState` in a separate store or layer additional allowlists/denylists. The critical requirement is that **the verifier reads not just the secret**, but **the current eligibility decision** from a trusted source with appropriate consistency.

### Eligibility Condition

For a request received at server time `now`, illustrative credential `c` can authenticate only when:

\[
\begin{aligned}
\mathrm{eligible}(c, now) ={}&
(c.state = \mathrm{ACTIVE})\\
&\land (c.audience=\mathrm{trustedAudience})\\
&\land (c.scheme=\mathrm{allowedScheme})\\
&\land (c.validFrom \le now < c.validUntil)\\
&\land \mathrm{clientAccountEnabled}(c.clientId).
\end{aligned}
\]

**Key ID is an unverified input.** The verifier uses it strictly as a lookup hint within `(trustedAudience,keyId)`; never infer client/tenant from ID naming, and never trust client-asserted `X-Audience` or `X-Role`.

### Revoke One Key or One Client?

If you revoke only `partner-a-202611` while `partner-a-202702` stays `ACTIVE`, key B can still authenticate and produce principal `partner-a`. When **suspending the partner completely**, enforce a **client-level deny/suspend** or revoke all associated credentials, guarding against races where a new key is provisioned mid-operation. Tests must explicitly cover the decision scope.

## 6. Revocation in the HMAC Request Verification Pipeline

An illustrative sequence:

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant G as Gateway / Ingress
    participant R as Credential Registry
    participant V as HMAC Verifier
    participant N as Shared Nonce Store
    participant B as Backend / Authorization

    C->>G: Method + raw URI + signed headers/body + keyId
    G->>G: Check framing/duplicate headers; trusted route
    G->>V: Parsed request view (raw bytes)
    V->>R: Exact lookup(trustedAudience, keyId)
    R-->>V: Credential snapshot + state/revision
    V->>V: Reject REVOKED / EXPIRED / wrong audience/version
    V->>V: Verify full HMAC over canonical bytes
    V->>V: Check signed timestamp freshness
    V->>N: Atomic nonce claim (audience,keyId,nonce)
    N-->>V: Claimed / exists / unavailable
    V->>R: Optional final policy/revision check
    R-->>V: Current state or unavailable
    alt Eligible + MAC + freshness + nonce + policy pass
        V->>B: Trusted principal / credential context
        B->>B: Authorization method/resource/tenant/scope
    else Rejected / Unavailable
        V-->>G: No authenticated principal
    end
```

**Points to lock down:**

1. **Ingress:** block duplicate `X-Key-Id`, `X-Timestamp`, `X-Nonce`, `X-Signature`, request smuggling, and raw target ambiguity before building a trusted request view.
2. **Trusted audience:** determined by trusted route/authority, **never** injected from Internet `X-Audience`.
3. **Exact key lookup:** select **one secret/version** by key ID; never try an old secret if HMAC with the selected key fails.
4. **Eligibility before acceptance:** `REVOKED`/`EXPIRED`/disabled client is rejected **even if the MAC computes cleanly**.
5. **HMAC:** server builds canonical bytes itself, compares **raw full tag** via `MessageDigest.isEqual`, and never logs secrets or expected MACs.
6. **Freshness:** signed timestamp must fall in window; nonce is a signed value claimed atomically **after valid MAC**.
7. **Final policy check** reduces the risk of revocation occurring mid-HMAC computation; **it does not guarantee zero race** if revocation commits right after the check.
8. **Principal** is instantiated only once all checks pass. **Authorization** still evaluates resource/tenant/scope and account state.

### Why Never Retry an Old Secret After Revocation?

Wrong:

```java
// WRONG: revoked key A fails or is marked unusable;
// verifier tries another key B to "keep the client working."
for (Credential credential : registry.allKeysForClient(clientId)) {
    if (verifyHmac(credential.secret(), canonicalRequest)) {
        return authenticatedAs(clientId);
    }
}
```

Doing so means **Key ID no longer binds credential version** and risks accidentally accepting a revoked secret. During rotation, the client must **switch to Key ID B and secret B** and re-sign the request. Never let the verifier "resurrect" secret A to work around SDK bugs.

### Revocation Must Beat Both Timestamp and Nonce

A request is signed by A at `02:00:00Z` with a ±300-second server freshness policy. Credential A is revoked at `02:01:00Z`. The request arrives at `02:01:05Z` with a valid MAC, fresh timestamp, and unused nonce. Under a policy of **immediate verifier enforcement**, the request must still **be rejected**. Never exempt "requests signed before revocation" unless a highly specific, explicitly designed and approved contract demands it.

## 7. Distributed Challenge: Revocation Committed to DB While Gateways Cache `ACTIVE`

In a multi-node system:

```text
                    Registry primary (REVOKED, revision 1460)
                             |
            +----------------+----------------+
            |                                 |
        Gateway A                         Gateway B
    cache revision 1459               cache revision 1460
        state ACTIVE                       state REVOKED
            |                                 |
       May accept MAC                    Reject request
```

**This is the revocation propagation risk.** A successful registry update **does not itself prove** all verifiers have stopped accepting the key.

### Strategies and Trade-Offs

| Strategy | Benefit | Limit That Must Be Policy-Documented |
| --- | --- | --- |
| **Live lookup to strongly consistent source** on every request | Minimizes stale state. | Latency, availability, cost; post-check race still exists. |
| **Bounded positive cache TTL** | Reduces registry load. | Revocation may lag up to TTL (plus invalidation failures). |
| **Versioned push invalidation** | Cuts post-revoke delay. | Dropped events, offline subscribers, out-of-order delivery; needs reconciliation. |
| **Version watermark / epoch** | Nodes detect snapshots older than minimum revision. | Requires trusted watermark source and handling when unreadable. |
| **Central revocation denylist** checked with explicit consistency | Blocks old key even if credential metadata stays cached. | Denylist also needs availability, replication, and retention. |
| **Short-lived credentials** | Limits key lifetime when instant revocation is infeasible. | Does not replace emergency revocation for still-valid keys. |
| **Single gateway verification point** | Simplifies state consistency and provenance. | Must prevent backend bypass and protect trusted identity assertions. |
| **Pause/quarantine credential** on suspected compromise | Reduces risk during investigation. | Impacts legitimate client availability; requires notification runbook. |

You cannot call a system "immediate revoke" if gateways hold a 15-minute `ACTIVE` cache without invalidation. Publish and measure a **revocation enforcement SLA**, defining the maximum interval post-commit before all verifiers stop accepting the key (driven by risk requirements, **never** picked arbitrarily).

### Defining Timestamps for Testing

```text
T0  Incident/operator decides to revoke key A
T1  Registry commits REVOKED(revision=1460)
T2  Invalidation event emitted
T3  Gateway A receives event and purges cache
T4  Gateway B receives event and purges cache
T5  Last verification point stops accepting key A
```

Revocation propagation is measured from **the contract-defined milestone** (e.g., registry commit `T1`) to the last verification check `T5`, not from when a staff member opened a ticket. If policy demands **zero acceptance after `T1`**, asynchronous push invalidation alone **is insufficient**; you need a provably consistent synchronous design or accepted availability trade-offs.

## 8. Race with In-Flight Requests: How Far Does "Revoke Now" Reach?

Suppose:

```text
02:00:00.100Z  Gateway A lookup -> credential ACTIVE
02:00:00.110Z  Gateway A HMAC valid + timestamp fresh
02:00:00.115Z  Operator commits REVOKED at registry
02:00:00.120Z  Gateway A claims nonce
02:00:00.121Z  Gateway A publishes authenticated principal
02:00:00.130Z  Backend creates order
```

If the verifier only checked `ACTIVE` at `02:00:00.100Z`, it **may admit the request** after revocation committed. Two contracts must be distinguished:

| Revocation Scope | Description | Implementation Implication |
| --- | --- | --- |
| **Revoke for authentication attempts starting post-commit** | Requests already past the checkpoint prior to commit may continue. | Requires auditing exact checkpoint timing and cache SLAs; still check business authorization. |
| **Revoke blocks even uncommitted in-flight operations** | No side effect after commit may rely on the old credential. | Must coordinate with authorization/business point-of-use, cancellation/transaction barriers, or strong consistency; a single recheck **is insufficient**. |
| **Bounded propagation** | Accepts an SLA-bounded delay, measured across gateways/regions. | Must not be advertised as zero-delay; pair with emergency compromise mitigations. |

**`Clock.now()` alone cannot adjudicate a distributed race.** Server clocks across regions have skew; log registry revisions, request IDs, policy decisions at checkpoints, deployment versions, and trusted time sources. For highly sensitive operations, consider **point-of-use authorization checks** and transactional/central gates on principal state rather than checking once at the edge.

### Final Rechecks Help, Yet Are Not Magic

Re-reading state after HMAC/nonce and before emitting a principal catches many interleaved revocations. Yet a revocation can commit **immediately after the recheck**. Stronger guarantees require defining a **linearization point** and coordinating state/side effects under the same consistency mechanism.

Discovering revocation at the final recheck after already claiming the nonce **is no reason to delete the nonce**: doing so opens race/replay windows. Retries switching to key B must use a **fresh nonce/timestamp/signature**; business idempotency keys (if used) stay constant per contract for the same business intent.

## 9. Canonical HMAC Contract with Signed Key ID, Timestamp, and Nonce

This lesson uses an **illustrative contract `HMAC-SHA256-V1`**, not a default standard for every API:

| Component | Rule |
| --- | --- |
| Algorithm | `HmacSHA256`; full 32-byte tag. |
| Signature wire format | `X-Signature: v1=` + standard 44-char padded Base64. |
| Audience | `orders-api-prod`, derived from trusted route and included in canonical string. |
| Method | Exact `POST`. |
| Request target | Exact `/v1/orders?channel=partner`. |
| Signed headers | `Content-Type`, `X-Key-Id`, `X-Timestamp`, `X-Nonce`. |
| Content-Type | Exactly one `application/json`. |
| Content-Encoding | Must not be present in V1. |
| Body | SHA-256 of **raw HTTP content bytes**, never re-serialized JSON. |
| Timestamp | UTC `YYYY-MM-DDTHH:mm:ssZ`; `±300s` window. |
| Nonce | 16 CSPRNG bytes, 22-char unpadded Base64URL. |
| Canonical bytes | UTF-8, LF between lines, no trailing LF. |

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

`<LOWERCASE_HEX_SHA256_RAW_BODY>` is a placeholder; the client must substitute the **64 lowercase hex characters** of SHA-256 over the actual sent raw body.

\[
\begin{aligned}
D &= \operatorname{SHA256}(\mathrm{rawBodyBytes}),\\
C &= \operatorname{UTF8}(\mathrm{canonicalStringWithHex}(D)),\\
T &= \operatorname{HMAC}_{\mathrm{SHA256}}(K_{\mathrm{keyId}}, C),\\
S &= \texttt{v1=} \Vert \operatorname{Base64}_{\mathrm{padded}}(T).
\end{aligned}
\]

**Key ID and audience must be bound inside the signed data.** If an attacker swaps Key ID A → B while keeping MAC A, the verifier looks up B and builds canonical bytes containing Key ID B, rejecting it. The verifier **never tries A** if the HMAC under B fails.

### Nonces and Revocation Operate Independently

V1 replay key can be:

```text
replay:v1:<trustedAudience>:<keyId>:<nonce>
```

This is a **per-credential** namespace without timestamp embedded. Nonce claiming must be atomic in a **shared store**. With window `now - 300s ≤ signedTimestamp ≤ now + 300s`, entries must be retained until at least:

```text
nonceExpiresAt = signedTimestamp + allowedPast + safetyMargin
```

Because a future-dated signed timestamp can be accepted **300 seconds early**, a 300-second TTL counted from first receipt would allow the nonce to vanish **before the request expires**.

**Revocation never means wiping the entire nonce store.** Clearing replay state could allow old requests for **other still-`ACTIVE`** credentials to replay. A `REVOKED` key is already blocked by eligibility; anti-replay for active keys must remain intact.


## 10. Java 17: Revocation-Supporting Registry and Fail-Closed Verifier

The following is a **self-contained Java 17 program** (no external libraries). It opens no HTTP sockets and connects to no real Redis/KMS. Instead, `RequestView` represents a request emerging from a trusted ingress, and an in-memory `CredentialRegistry` simulates **committing revocation states and revisions**.

Test goals:

- Registry indexes credentials by **`(trustedAudience, keyId)`** and forbids **ID recycling**.
- `Credential.state=REVOKED` is terminal; revoked records **provide no secret** from the registry.
- HMAC uses **one** secret from the selected key ID; canonical bytes bind signed Key ID/audience/method/target/body digest.
- Never create a principal when credential is revoked, expired, wrong audience, bad MAC, expired timestamp, reused nonce, or dependency fails.
- Revoking key A **does not auto-revoke** `ACTIVE` key B of the same client; separate client disabling blocks the whole client.
- `verifyWithProbe` is test-only: simulates **revocation right after nonce claim yet before final policy check**; verifier must reject.
- Uses `SecureRandom` for 16-byte nonces and `MessageDigest.isEqual` for full HMAC tag comparison.
- Tests two threads racing the same signed nonce; `LocalNonceStore` is atomic **only within one JVM**.
- Never logs raw secrets, full signatures, canonical bytes, or bodies.

### Source Code

Save as `CredentialRevocationHmacDemo.java` and run with JDK 17:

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
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class CredentialRevocationHmacDemo {
    private static final String SCHEME = "HMAC-SHA256-V1";
    private static final String PROD = "orders-api-prod";
    private static final String SANDBOX = "orders-api-sandbox";
    private static final String TARGET = "/v1/orders?channel=partner";
    private static final String TYPE = "application/json";
    private static final String SIGNATURE_PREFIX = "v1=";
    private static final long PAST_SECONDS = 300L;
    private static final long FUTURE_SECONDS = 300L;
    private static final long NONCE_MARGIN_SECONDS = 30L;

    private CredentialRevocationHmacDemo() {}

    enum KeyState { ACTIVE, REVOKED }
    enum RejectCode {
        BAD_REQUEST, INVALID_CREDENTIAL, INVALID_SIGNATURE,
        NOT_FRESH, NONCE_REPLAY, POLICY_CHANGED
    }
    enum FailureCode {
        REGISTRY_UNAVAILABLE, CRYPTO_UNAVAILABLE,
        NONCE_STORE_UNAVAILABLE
    }

    sealed interface Verdict permits Allowed, Denied, Unavailable {}

    record Principal(
            String clientId, String tenantId, Set<String> scopes) {
        Principal {
            scopes = Set.copyOf(scopes);
        }
    }

    record Allowed(
            Principal principal, String credentialId,
            long credentialRevision) implements Verdict {}

    record Denied(RejectCode reason) implements Verdict {}
    record Unavailable(FailureCode reason) implements Verdict {}

    /**
     * The registry representation is immutable. For revoked credentials,
     * secret is null: no verification key material is returned.
     */
    record Credential(
            String keyId, String clientId, String tenantId,
            String audience, String scheme, KeyState state,
            Instant validFrom, Instant validUntil, Instant revokedAt,
            long revision, byte[] secret, Set<String> scopes) {
        Credential {
            if (state == KeyState.ACTIVE
                    && (secret == null || secret.length < 32)) {
                throw new IllegalArgumentException(
                        "ACTIVE credential must have 32+ test key bytes");
            }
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
    }

    record RegistryKey(String audience, String keyId) {}

    record RequestView(
            String method, String rawTarget, String contentType,
            boolean contentEncodingPresent, String keyId,
            String timestamp, String nonce, byte[] body,
            String signature) {
        RequestView {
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
            return "RequestView[REDACTED]";
        }
    }

    static final class RegistryUnavailable extends Exception {}
    static final class NonceUnavailable extends Exception {}

    interface CredentialRegistry {
        Credential lookup(String trustedAudience, String keyId)
                throws RegistryUnavailable;
        boolean clientEnabled(String clientId)
                throws RegistryUnavailable;
    }

    static final class InMemoryRegistry implements CredentialRegistry {
        private final Map<RegistryKey, Credential> credentials =
                new HashMap<>();
        private final Set<String> disabledClients = new HashSet<>();
        private boolean online = true;

        public synchronized void register(Credential candidate) {
            RegistryKey key = new RegistryKey(
                    candidate.audience(), candidate.keyId());
            if (credentials.containsKey(key)) {
                throw new IllegalStateException(
                        "Never recycle an existing credential ID");
            }
            credentials.put(key, candidate);
        }

        @Override
        public synchronized Credential lookup(
                String trustedAudience, String keyId)
                throws RegistryUnavailable {
            if (!online) {
                throw new RegistryUnavailable();
            }
            return credentials.get(
                    new RegistryKey(trustedAudience, keyId));
        }

        @Override
        public synchronized boolean clientEnabled(String clientId)
                throws RegistryUnavailable {
            if (!online) {
                throw new RegistryUnavailable();
            }
            return !disabledClients.contains(clientId);
        }

        public synchronized void revoke(
                String audience, String keyId, Instant at) {
            RegistryKey key = new RegistryKey(audience, keyId);
            Credential old = credentials.get(key);
            if (old == null) {
                throw new IllegalArgumentException(
                        "Unknown credential in trusted registry");
            }
            if (old.state() == KeyState.REVOKED) {
                return; // Idempotent revoke; never reactivate this ID.
            }
            // Terminal tombstone: no secret returned for this key.
            Credential revoked = new Credential(
                    old.keyId(), old.clientId(), old.tenantId(),
                    old.audience(), old.scheme(), KeyState.REVOKED,
                    old.validFrom(), old.validUntil(), at,
                    old.revision() + 1, null, old.scopes());
            credentials.put(key, revoked);
        }

        public synchronized void disableClient(String clientId) {
            disabledClients.add(clientId);
        }

        public synchronized void setOnline(boolean value) {
            online = value;
        }
    }

    interface NonceStore {
        boolean claim(
                String replayKey, Instant expiresAt, Instant now)
                throws NonceUnavailable;
    }

    /**
     * Demo only: synchronized makes claim atomic inside this JVM.
     * Production needs a shared store with durable uniqueness and TTL.
     */
    static final class LocalNonceStore implements NonceStore {
        private final Map<String, Instant> used = new HashMap<>();

        @Override
        public synchronized boolean claim(
                String key, Instant expiresAt, Instant now) {
            used.entrySet().removeIf(
                    e -> !e.getValue().isAfter(now));
            if (!expiresAt.isAfter(now) || used.containsKey(key)) {
                return false;
            }
            used.put(key, expiresAt);
            return true;
        }
    }

    private static boolean validKeyId(String keyId) {
        return keyId != null
                && keyId.matches("[a-z0-9][a-z0-9._-]{0,63}");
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
        } catch (IllegalArgumentException malformed) {
            return false;
        }
    }

    private static Instant parseTimestamp(String value) {
        if (value == null || !value.matches(
                "[0-9]{4}-[0-9]{2}-[0-9]{2}T"
                + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z")) {
            throw new IllegalArgumentException("Bad timestamp format");
        }
        try {
            Instant parsed = Instant.parse(value);
            if (!parsed.toString().equals(value)) {
                throw new IllegalArgumentException(
                        "Noncanonical UTC timestamp");
            }
            return parsed;
        } catch (DateTimeParseException malformed) {
            throw new IllegalArgumentException(
                    "Bad timestamp value", malformed);
        }
    }

    private static boolean validShape(RequestView r) {
        if (r == null || !"POST".equals(r.method())
                || !TARGET.equals(r.rawTarget())
                || !TYPE.equals(r.contentType())
                || r.contentEncodingPresent()
                || !validKeyId(r.keyId())
                || !validNonce(r.nonce())
                || r.body() == null || r.body().length > 8192) {
            return false;
        }
        try {
            parseTimestamp(r.timestamp());
            return true;
        } catch (IllegalArgumentException malformed) {
            return false;
        }
    }

    private static byte[] canonicalBytes(
            String audience, RequestView r)
            throws GeneralSecurityException {
        String bodyDigest = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(r.body()));
        String canonical = String.join("\n",
                SCHEME, audience, r.method(), r.rawTarget(),
                "content-type:" + r.contentType(),
                "x-key-id:" + r.keyId(),
                "x-timestamp:" + r.timestamp(),
                "x-nonce:" + r.nonce(),
                "sha256:" + bodyDigest);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] calculateMac(
            byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        if (secret == null || secret.length < 32) {
            throw new GeneralSecurityException(
                    "Invalid test HMAC key policy");
        }
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonical);
    }

    private static byte[] decodeMac(String wire) {
        if (wire == null || wire.length() != 47
                || !wire.startsWith(SIGNATURE_PREFIX)) {
            return null;
        }
        String base64 = wire.substring(SIGNATURE_PREFIX.length());
        if (!base64.matches("[A-Za-z0-9+/]{43}=")) {
            return null;
        }
        try {
            byte[] decoded = Base64.getDecoder().decode(base64);
            return decoded.length == 32
                    && Base64.getEncoder().encodeToString(decoded)
                            .equals(base64) ? decoded : null;
        } catch (IllegalArgumentException malformed) {
            return null;
        }
    }

    private static boolean eligible(
            Credential c, String audience, Instant now) {
        return c != null && c.state() == KeyState.ACTIVE
                && audience.equals(c.audience())
                && SCHEME.equals(c.scheme())
                && !now.isBefore(c.validFrom())
                && now.isBefore(c.validUntil());
    }

    static final class Verifier {
        private final String trustedAudience;
        private final CredentialRegistry registry;
        private final NonceStore nonces;
        private final Clock clock;

        Verifier(String trustedAudience, CredentialRegistry registry,
                NonceStore nonces, Clock clock) {
            this.trustedAudience = trustedAudience;
            this.registry = registry;
            this.nonces = nonces;
            this.clock = clock;
        }

        Verdict verify(RequestView request) {
            return verifyWithProbe(request, () -> {});
        }

        /**
         * TEST ONLY: probe runs after nonce claim and before final policy
         * check, making the revoke-in-flight race deterministic.
         * The probe is trusted test code, never controlled by HTTP input.
         */
        Verdict verifyWithProbe(
                RequestView request, Runnable beforeFinalCheck) {
            if (!validShape(request)) {
                return new Denied(RejectCode.BAD_REQUEST);
            }
            Instant now = clock.instant();
            Credential snapshot;
            try {
                snapshot = registry.lookup(
                        trustedAudience, request.keyId());
                if (!eligible(snapshot, trustedAudience, now)
                        || !request.keyId().equals(snapshot.keyId())
                        || !registry.clientEnabled(snapshot.clientId())) {
                    return new Denied(RejectCode.INVALID_CREDENTIAL);
                }
            } catch (RegistryUnavailable unavailable) {
                return new Unavailable(FailureCode.REGISTRY_UNAVAILABLE);
            }

            byte[] supplied = decodeMac(request.signature());
            if (supplied == null) {
                return new Denied(RejectCode.INVALID_SIGNATURE);
            }
            byte[] secretCopy = snapshot.secret();
            try {
                byte[] expected = calculateMac(secretCopy,
                        canonicalBytes(trustedAudience, request));
                if (!MessageDigest.isEqual(expected, supplied)) {
                    return new Denied(RejectCode.INVALID_SIGNATURE);
                }
            } catch (GeneralSecurityException cryptoUnavailable) {
                return new Unavailable(FailureCode.CRYPTO_UNAVAILABLE);
            } finally {
                // Best effort only: JCA and JVM may hold other copies.
                if (secretCopy != null) {
                    Arrays.fill(secretCopy, (byte) 0);
                }
            }

            Instant signedTime = parseTimestamp(request.timestamp());
            if (signedTime.isBefore(now.minusSeconds(PAST_SECONDS))
                    || signedTime.isAfter(now.plusSeconds(FUTURE_SECONDS))) {
                return new Denied(RejectCode.NOT_FRESH);
            }

            String replayKey = "replay:v1:" + trustedAudience + ":"
                    + snapshot.keyId() + ":" + request.nonce();
            Instant expiresAt = signedTime.plusSeconds(
                    PAST_SECONDS + NONCE_MARGIN_SECONDS);
            try {
                if (!nonces.claim(replayKey, expiresAt, now)) {
                    return new Denied(RejectCode.NONCE_REPLAY);
                }
            } catch (NonceUnavailable unavailable) {
                return new Unavailable(FailureCode.NONCE_STORE_UNAVAILABLE);
            }

            // Exercise the revocation race in a deterministic test.
            beforeFinalCheck.run();

            // Second lookup catches revocation between the two checkpoints.
            // This reduces but does NOT eliminate an after-check race.
            try {
                Credential current = registry.lookup(
                        trustedAudience, request.keyId());
                if (!eligible(current, trustedAudience, now)
                        || current.revision() != snapshot.revision()
                        || !registry.clientEnabled(snapshot.clientId())) {
                    return new Denied(RejectCode.POLICY_CHANGED);
                }
            } catch (RegistryUnavailable unavailable) {
                return new Unavailable(FailureCode.REGISTRY_UNAVAILABLE);
            }

            Principal trusted = new Principal(
                    snapshot.clientId(), snapshot.tenantId(),
                    snapshot.scopes());
            return new Allowed(
                    trusted, snapshot.keyId(), snapshot.revision());
        }
    }

    private static String newNonce(SecureRandom random) {
        byte[] bytes = new byte[16];
        random.nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(bytes);
    }

    /** Fixture signer: uses only fake keys and produces no debug dump. */
    private static RequestView signForTest(
            Credential credential, String timestamp,
            String nonce, byte[] rawBody)
            throws GeneralSecurityException {
        RequestView unsigned = new RequestView(
                "POST", TARGET, TYPE, false, credential.keyId(),
                timestamp, nonce, rawBody, null);
        if (!validShape(unsigned)) {
            throw new IllegalArgumentException("Invalid test request");
        }
        byte[] secretCopy = credential.secret();
        try {
            String signature = SIGNATURE_PREFIX
                    + Base64.getEncoder().encodeToString(
                            calculateMac(secretCopy,
                                    canonicalBytes(
                                            credential.audience(), unsigned)));
            return new RequestView(
                    unsigned.method(), unsigned.rawTarget(),
                    unsigned.contentType(), false, unsigned.keyId(),
                    unsigned.timestamp(), unsigned.nonce(),
                    unsigned.body(), signature);
        } finally {
            if (secretCopy != null) {
                Arrays.fill(secretCopy, (byte) 0);
            }
        }
    }

    private static Allowed mustAllow(Verdict outcome) {
        if (!(outcome instanceof Allowed allowed)) {
            throw new AssertionError("Expected allowed outcome");
        }
        return allowed;
    }

    private static void mustDeny(RejectCode expected, Verdict outcome) {
        if (!(outcome instanceof Denied denied)
                || denied.reason() != expected) {
            throw new AssertionError(
                    "Expected rejection: " + expected);
        }
    }

    private static void mustUnavailable(
            FailureCode expected, Verdict outcome) {
        if (!(outcome instanceof Unavailable unavailable)
                || unavailable.reason() != expected) {
            throw new AssertionError(
                    "Expected fail-closed: " + expected);
        }
    }

    public static void main(String[] args) throws Exception {
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-28T02:00:30Z"), ZoneOffset.UTC);
        SecureRandom random = new SecureRandom();
        byte[] keyA = new byte[32];
        byte[] keyB = new byte[32];
        byte[] keyC = new byte[32];
        Arrays.fill(keyA, (byte) 0x31); // Fake test secrets only.
        Arrays.fill(keyB, (byte) 0x32);
        Arrays.fill(keyC, (byte) 0x33);

        Instant from = Instant.parse("2026-01-01T00:00:00Z");
        Instant until = Instant.parse("2028-01-01T00:00:00Z");
        Credential a = new Credential(
                "partner-a-202611", "partner-a", "tenant-42",
                PROD, SCHEME, KeyState.ACTIVE, from, until, null,
                1L, keyA, Set.of("orders:read"));
        Credential b = new Credential(
                "partner-a-202702", "partner-a", "tenant-42",
                PROD, SCHEME, KeyState.ACTIVE, from, until, null,
                1L, keyB, Set.of("orders:read"));
        Credential other = new Credential(
                "partner-c-202611", "partner-c", "tenant-99",
                PROD, SCHEME, KeyState.ACTIVE, from, until, null,
                1L, keyC, Set.of("orders:create"));
        Credential expired = new Credential(
                "partner-a-expired", "partner-a", "tenant-42",
                PROD, SCHEME, KeyState.ACTIVE, from,
                clock.instant(), null, 1L, keyA,
                Set.of("orders:read"));
        Credential sandbox = new Credential(
                a.keyId(), "sandbox-partner", "tenant-test",
                SANDBOX, SCHEME, KeyState.ACTIVE, from, until, null,
                1L, keyC, Set.of("orders:read"));

        InMemoryRegistry registry = new InMemoryRegistry();
        registry.register(a);
        registry.register(b);
        registry.register(other);
        registry.register(expired);
        registry.register(sandbox);
        LocalNonceStore nonces = new LocalNonceStore();
        Verifier prod = new Verifier(PROD, registry, nonces, clock);
        Verifier sandboxVerifier = new Verifier(
                SANDBOX, registry, new LocalNonceStore(), clock);

        byte[] body = "{\"sku\":\"BK-42\",\"quantity\":2}"
                .getBytes(StandardCharsets.UTF_8);
        String timestamp = "2026-11-28T02:00:00Z";

        RequestView requestA = signForTest(
                a, timestamp, newNonce(random), body);
        Allowed acceptedA = mustAllow(prod.verify(requestA));
        if (!"partner-a".equals(acceptedA.principal().clientId())
                || !a.keyId().equals(acceptedA.credentialId())) {
            throw new AssertionError("Incorrect authenticated principal");
        }
        mustDeny(RejectCode.NONCE_REPLAY, prod.verify(requestA));

        // Swapping key ID does not make the old signature valid.
        RequestView swapped = new RequestView(
                requestA.method(), requestA.rawTarget(),
                requestA.contentType(), false, b.keyId(),
                requestA.timestamp(), requestA.nonce(),
                requestA.body(), requestA.signature());
        mustDeny(RejectCode.INVALID_SIGNATURE, prod.verify(swapped));

        // Same key ID is allowed in an isolated sandbox registry
        // only if audience and credential policy are correctly scoped.
        mustDeny(RejectCode.INVALID_SIGNATURE,
                sandboxVerifier.verify(requestA));

        RequestView expiredRequest = signForTest(
                expired, timestamp, newNonce(random), body);
        mustDeny(RejectCode.INVALID_CREDENTIAL,
                prod.verify(expiredRequest));

        RequestView tooOld = signForTest(
                a, "2026-11-28T01:55:29Z",
                newNonce(random), body);
        mustDeny(RejectCode.NOT_FRESH, prod.verify(tooOld));

        RequestView requestB = signForTest(
                b, timestamp, newNonce(random), body);
        Allowed acceptedB = mustAllow(prod.verify(requestB));
        if (!acceptedA.principal().clientId()
                .equals(acceptedB.principal().clientId())) {
            throw new AssertionError("Rotation principal mismatch");
        }

        // Two threads replay same B request: exactly one is accepted.
        RequestView raced = signForTest(
                b, timestamp, newNonce(random), body);
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch gate = new CountDownLatch(1);
        Callable<Verdict> task = () -> {
            gate.await();
            return prod.verify(raced);
        };
        try {
            Future<Verdict> f1 = pool.submit(task);
            Future<Verdict> f2 = pool.submit(task);
            gate.countDown();
            Verdict x = f1.get();
            Verdict y = f2.get();
            int ok = (x instanceof Allowed ? 1 : 0)
                    + (y instanceof Allowed ? 1 : 0);
            int replay = (x instanceof Denied dx
                    && dx.reason() == RejectCode.NONCE_REPLAY ? 1 : 0)
                    + (y instanceof Denied dy
                    && dy.reason() == RejectCode.NONCE_REPLAY ? 1 : 0);
            if (ok != 1 || replay != 1) {
                throw new AssertionError("Nonce claim was not atomic");
            }
        } finally {
            pool.shutdownNow();
        }

        // Simulate revoke AFTER MAC and nonce claim, BEFORE
        // the final registry/policy checkpoint in this request.
        RequestView inFlightA = signForTest(
                a, timestamp, newNonce(random), body);
        mustDeny(RejectCode.POLICY_CHANGED,
                prod.verifyWithProbe(inFlightA,
                        () -> registry.revoke(
                                PROD, a.keyId(), clock.instant())));

        // A is revoked. Even a freshly signed request made using
        // the old, copied secret must not authenticate.
        RequestView signedAfterRevoke = signForTest(
                a, timestamp, newNonce(random), body);
        mustDeny(RejectCode.INVALID_CREDENTIAL,
                prod.verify(signedAfterRevoke));

        // Revocation is terminal: cannot register A again.
        try {
            registry.register(a);
            throw new AssertionError("Recycled credential ID");
        } catch (IllegalStateException expected) {
            // Correct: duplicate ID is blocked, even if REVOKED.
        }

        // B remains ACTIVE after only A has been revoked.
        RequestView freshB = signForTest(
                b, timestamp, newNonce(random), body);
        mustAllow(prod.verify(freshB));

        // Registry outage is not the same as unknown credential.
        registry.setOnline(false);
        RequestView duringOutage = signForTest(
                b, timestamp, newNonce(random), body);
        mustUnavailable(FailureCode.REGISTRY_UNAVAILABLE,
                prod.verify(duringOutage));
        registry.setOnline(true);

        // Nonce-store failure also fails closed.
        NonceStore offlineNonce = (key, untilAt, now) -> {
            throw new NonceUnavailable();
        };
        Verifier withOfflineNonce = new Verifier(
                PROD, registry, offlineNonce, clock);
        mustUnavailable(FailureCode.NONCE_STORE_UNAVAILABLE,
                withOfflineNonce.verify(duringOutage));

        // Disable the entire client: B must also be refused.
        registry.disableClient("partner-a");
        RequestView disabledB = signForTest(
                b, timestamp, newNonce(random), body);
        mustDeny(RejectCode.INVALID_CREDENTIAL,
                prod.verify(disabledB));

        // A different client is unaffected.
        RequestView requestC = signForTest(
                other, timestamp, newNonce(random), body);
        Allowed acceptedC = mustAllow(prod.verify(requestC));
        if (!"partner-c".equals(acceptedC.principal().clientId())) {
            throw new AssertionError("Client-level disable leaked scope");
        }

        // HMAC-authenticated A had only orders:read; it was
        // never authorized to create orders by this result alone.
        if (acceptedA.principal().scopes().contains("orders:create")) {
            throw new AssertionError("Authorization policy bypass");
        }

        System.out.println(
                "Credential revoke, rotation, in-flight policy, "
                + "fail-closed and replay checks passed.");
    }
}
```

### Results and Significance

```text
javac CredentialRevocationHmacDemo.java
java CredentialRevocationHmacDemo

Credential revoke, rotation, in-flight policy, fail-closed and replay checks passed.
```

The final line is **expected output** if all assertions pass; in STEP 4, the code was authored and reviewed **without compiling/running**, and still requires downstream integration testing/QA.

Pay close attention to:

- `InMemoryRegistry.revoke` writes a **`REVOKED` tombstone** with incremented revision and `secret=null`; the old Key ID cannot be re-registered. This is a simplified registry model; **old snapshots in clients or heap memory may still retain the secret**, so you cannot assert all secret bytes were erased.
- `verifyWithProbe` is a **test-only hook** simulating revocation right between checkpoints. Never expose such hooks on an HTTP API.
- The final recheck uses `revision` to catch mid-verification policy changes; it **does not guarantee** revocation won't happen after the check and before backend commit.
- `clientEnabled` is a separate check illustrating **revoking one key** vs. **disabling an entire client**.
- Each request selects one credential via `(trustedAudience,keyId)`. `sandboxVerifier` shares an audience-scoped registry, so requests signed for `PROD` cannot be replayed verbatim against `SANDBOX`.
- `LocalNonceStore` is `synchronized`, making concurrency tests accurate inside one JVM. Stopping replay across multiple gateways requires a shared atomic store with evaluated durability.
- `secret`, body, and full signature **never appear in logs**. Production must also protect vault/HSM, caches, log exporters, and incident artifacts.
- `requestA` authenticated prior to revocation; revoking afterward **cannot automatically undo** an already-committed business action. Sensitive operations need point-of-use policies and reconciliation.


## 11. Key Rotation, Overlap, and Revocation Under Suspected Secret Leakage

**Rotation** and **revocation** often go hand in hand, yet address two different scenarios:

| Aspect | Scheduled Rotation | Emergency Revocation |
| --- | --- | --- |
| Driver | Shorten key age, complete lifecycle. | Secret may be compromised, mis-issued, or disallowed. |
| Preparation | Provision secret B + key ID B, test SDK/gateway. | May have to block A immediately even before client has B. |
| Overlap | May keep A/B both `ACTIVE` for a controlled window. | Never keep A `ACTIVE` if compromise confirmed merely to avoid downtime. |
| End milestone | Client migrates fully to B. | A is `REVOKED` and enforcement meets SLA; incident response continues. |
| Audit | Key creation, activation, migration, deprecation. | Actor, incident ID, reason, revision, commit, propagation. |
| Rollback | May revert to A **if A is uncompromised and still `ACTIVE`** per policy. | **Never re-enable** a key ID/secret revoked due to compromise. |

### Transition Sequence from A to B

```mermaid
sequenceDiagram
    participant O as Credential owner
    participant R as Registry / secret manager
    participant C as Client SDK
    participant G as Gateway

    O->>R: Create key B + independent secret B
    R-->>O: B PROVISIONED
    O->>C: Securely deliver credential pair B
    O->>R: Activate B
    C->>G: HTTP request signed by B
    G->>R: Lookup B => ACTIVE and correct audience/version
    G-->>C: Authenticated request
    Note over O,G: Overlap only when policy permits
    O->>R: Revoke A; revision n+1
    R-->>G: Invalidate A / propagate revocation
    C->>G: Old signed request under A
    G-->>C: Authentication rejected
```

**Client SDKs must load the `(keyId, secret)` pair from one consistent snapshot.** If hot reload reads key ID B with secret A, the verifier looks up B, computes MAC with B, and rejects. Never turn an SDK bug into an excuse to enable "try-all-keys" on the server.

### `POST` Retries After Revocation

A `POST` request signed by A committed an order, yet its response was lost. The client can switch to B and retry using a **fresh timestamp/nonce/signature**. If the endpoint supports **`Idempotency-Key`**, the client keeps the same key for the same business intent, and the store should be scoped by **authenticated principal/tenant**, not just key ID, so rotation does not create duplicate orders.

Never let a `REVOKED` key A read cached results merely because A originally created the order. Every attempt, including retries, must authenticate an `ACTIVE` credential and pass authorization before accessing idempotency results.

## 12. Revocation Governance: API, RBAC, and Auditing

Revocation is a separately protected **control-plane operation**, never a client-asserted HMAC header.

An **illustrative-only** contract:

```http
POST /internal/credentials/partner-a-202611/revoke HTTP/1.1
Content-Type: application/json
Authorization: <ADMIN_CREDENTIAL_PLACEHOLDER>
If-Match: "<EXPECTED_RECORD_VERSION>"

{"reasonCode":"SECRET_EXPOSURE","incidentRef":"INC-2026-142"}
```

Internal endpoints must enforce authenticated administrators, RBAC/ABAC, tiered approvals, and auditing. Never allow a revoked secret to grant authority to revoke other credentials.

### Invariants of Control-Plane Revocation

1. **Authorized actor:** only authorized operators/services within the right audience and organization may revoke a credential.
2. **Exact ID targeting:** operates strictly on the specified ID; no ambiguous prefix matching or leaking across tenants.
3. **Idempotency:** revoking an ID twice must never reactivate the key or generate new secrets.
4. **Monotonic revision:** commit state transitions with concurrency control/compare-and-set; stale events must never undo `REVOKED`.
5. **State + event:** if invalidating caches via queue, use transactional outbox/retry/reconciliation to avoid committing DB state without emitting the notice.
6. **No secrets in events:** audits never contain raw shared secrets, full signatures, canonical requests, or secret manager tokens.
7. **Explicit control-plane outcomes:** distinguish committed, already revoked, not found, and unavailable **internally**.
8. **Enforcement evidence:** registry commit **does not equal** every gateway enforcing revocation; report actual propagation status accurately.

If a control-plane request times out after the registry committed, the caller must not assume "revocation failed." Query by operation ID/revision and retry **idempotently**.

### Revoking One Key and Disabling the Client Concurrently

An operator disables client A while another workflow provisions key B. Revoking only the already-known key A could leave newly activated B open. You need a **client-level disable gate** covering both existing and new credentials, integrated with control-plane provisioning/activation authorization.

## 13. Error Responses and Observability: Never Conflate Policy with Outages

| Scenario | Internal Result | Illustrative HTTP Behavior |
| --- | --- | --- |
| Unknown key ID / wrong audience | `INVALID_CREDENTIAL` | Authentication failed, typically `401`. |
| Key ID `REVOKED` | `CREDENTIAL_REVOKED` or generic internal credential error | Authentication failed, avoid disclosing state to attackers. |
| Key ID `EXPIRED` / before validity | `INVALID_CREDENTIAL` | Reject, never try another secret. |
| Header ID B signed with secret A | `INVALID_SIGNATURE` | Reject MAC, no fallback. |
| Valid MAC, stale timestamp | `NOT_FRESH` | Reject freshness. |
| Valid MAC, already-claimed nonce | `NONCE_REPLAY` | Reject replay. |
| Registry revision changed mid-verify | `POLICY_CHANGED` | Reject, emit no principal. |
| Registry/secret manager/nonce store timeout | `UNAVAILABLE` | **Fail closed**, typically `503` and alert. |
| Authenticated principal lacks tenant/resource grant | `AUTHORIZATION_DENIED` | Typically `403`; not a revocation error. |
| Admin re-revokes already-revoked ID | `ALREADY_REVOKED` | Idempotent control-plane result per policy. |

HTTP statuses are examples, not universal rules across all HMAC schemes. When returning `401 Unauthorized`, the contract must follow appropriate `WWW-Authenticate`/challenge semantics. Internet responses must never say `"key partner-a-202611 was revoked at..."`: such detail aids key enumeration.

### Safe Audit Event

```json
{
  "eventType": "CREDENTIAL_REVOKED",
  "operationId": "op-71c2",
  "credentialRef": "audit-fp-v1:9b4d...masked",
  "audience": "orders-api-prod",
  "policyRevision": 1460,
  "committedAtUtc": "2026-11-28T02:01:00Z",
  "reasonCode": "SECRET_EXPOSURE",
  "actorRef": "operator-pseudonym",
  "enforcementStatus": "PROPAGATING"
}
```

Logs should contain only filtered identifiers/metadata. To correlate events by credential, use pseudonyms or HMAC fingerprints keyed with a **separate audit key** under ACL/retention policies; never log shared secrets, full MACs, raw bodies/PII, or canonical requests.

### Metrics to Measure Real-World Effectiveness

| Metric | Meaning |
| --- | --- |
| `credential_revoke_commits_total` | Committed transitions by audience and allowed reason buckets. |
| `credential_revocation_enforcement_lag_ms` | Elapsed time from registry commit until the last verifier confirms rejection. |
| `credential_cache_invalidation_failures_total` | Failures emitting events, queues, subscribers, or caches. |
| `credential_stale_revision_rejections_total` | Requests blocked due to outdated policy snapshots. |
| `authentication_rejected_total{reason}` | Internal reason enum; never put raw key IDs in labels. |
| `registry_unavailable_total` | Infrastructure outages distinct from unknown credentials. |
| `auth_attempts_after_revoke_total` | Needs investigation; do not auto-assume attacker. |
| `inflight_policy_rechecks_total` | Coverage of final policy checks on sensitive endpoints. |

## 14. Proxies/Gateways and Trust Boundaries After Revocation

A request may traverse:

```text
Client → TLS terminator/CDN → API Gateway → Service Mesh → Backend
```

If the gateway blocks a revoked key yet the backend allows direct access or trusts Internet-sent `X-Authenticated-Client`, an attacker can bypass authentication entirely.

| Scenario | Risk | Mitigation |
| --- | --- | --- |
| Gateway A receives revoke, B keeps `ACTIVE` cache. | Requests with old key still authenticate at B. | Enforcement SLA, invalidation/watermark/strong checks, multi-node tests. |
| Backend has network route bypassing gateway. | Credential and nonce checks skipped. | Block ingress bypass, mTLS, trusted identity assertions. |
| Client sends `X-Authenticated-Client: partner-a`. | Spoofed principal header. | Strip untrusted headers and protect internal metadata channels. |
| Gateway verifies `POST /v1/orders` yet rewrites to another route. | Business action no longer matches signed target. | Bind effective route and trusted context. |
| Two `X-Key-Id` headers with different casing in one request. | Different layers select different IDs. | Reject duplicates before merging. |
| HTTP/1.1 → HTTP/2 lowercases `X-Key-Id` to `x-key-id`. | Header name casing change is valid. | Canonicalize lowercase **names**, never alter **values**. |
| Proxy retries old queued request post-revocation. | Valid-MAC request replayed after revoke order. | Evaluate policy at processing time; never grandfather requests. |
| Key A revoked while backend processes admitted job. | Side effect may finish post-revocation. | In-flight contract, point-of-use authorization/cancel if required. |
| Proxy/backend uses different audience than gateway. | Wrong key selection/principal confusion. | Trusted audience, versioned routing/config, and integration tests. |

**Verify once at the edge or recheck at the backend?** Either can be valid depending on architecture, provided it is clear **who owns nonce claiming** and whether the backend can bypass the gateway. Defense-in-depth policy rechecks at point-of-use must not blindly claim the same nonce a second time.

## 15. Credential Revocation Runbook When a Secret Leaks

### Phase A — Verify Incident and Preserve Evidence

1. Distinguish a **real shared secret** from a Key ID, signature, or mock/test canary; never paste secrets into tickets.
2. Identify audience, credential ID, client/tenant, scope of permissions, and potential window of abuse.
3. Restrict access to logs/CI/APM where exposure occurred, preserving minimal evidence under ACLs per procedure.
4. Check whether the secret entered loggers, tracing, backups, crash dumps, caches, SDKs, tickets, or support exports.
5. Identify incident authority, revocation SLA, decision point, and downtime trade-offs.

### Phase B — Contain and Revoke

1. Apply scoped temporary controls (credential block, traffic shedding, or feature restriction) via authorized personnel.
2. Provision **independent key ID B + secret B** if keeping legitimate clients running is required; never default to long overlap when A is compromised.
3. Commit revocation of A with **operation ID, registry revision, and commit timestamp**.
4. Propagate invalidation/denylist to all gateways/regions and measure enforcement against SLA.
5. Confirm key A **cannot authenticate** even with valid MAC, fresh timestamp, and unused nonce; use sandbox/test credentials or approved safe validation steps.
6. Never wipe the production nonce store: doing so can reopen replays for keys still `ACTIVE`.

### Phase C — Assess Impact

1. Correlate requests authenticated by the affected key during the exposure window and **after revocation commit**.
2. Gather evidence from verifier decisions, revisions, nonce stores, client SDKs, routes, mTLS/network logs, and business traces.
3. Check actual business effects in order/payment ledgers, DBs, and outboxes rather than relying solely on gateway `201`s.
4. Confirm key B still maps to the right principal/tenant and authorization; key A has no fallback.
5. Investigate stale node caches, failovers, registry outages, and post-revocation attempts.
6. Draft RCA: timeline, trigger, root cause, confidence level, side effects, remediation, and test evidence.

### Phase D — Hardening

- Fix log leak paths, add canary scanning, and tighten least-privilege vault access.
- Test out-of-order invalidations, stale caches, and node restarts across multiple regions.
- Alert if any verifier accepts a revision below the required watermark.
- Drill emergency revocations using **fake credentials** and measure real SLA.
- Tune offboarding, expiry/retention, and secret destruction policies.

An accurate report distinguishes **registry committed**, **cache informed**, **request enforcement**, and **business effects stopped**: these can be **four separate timestamps**.

## 16. Credential Revocation Test Matrix

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| `REV-01` | Key `ACTIVE`, valid audience/validity, full MAC and fresh nonce. | Authenticates with registry principal. |
| `REV-02` | Key `REVOKED`, caller still holds secret. | Reject even with valid MAC. |
| `REV-03` | Request signed prior to revocation, arrives afterward. | Reject per enforcement contract. |
| `REV-04` | Revoked right after nonce claim before final check. | `POLICY_CHANGED`, no principal issued. |
| `REV-05` | Revoked right **after** final check. | Tests in-flight contract; never claim zero-race. |
| `REV-06` | Revoke key A while key B stays `ACTIVE` for same client. | A rejected; B can still be accepted. |
| `REV-07` | Client-level disable with B `ACTIVE`. | B blocked per client policy. |
| `REV-08` | Independent client C. | Unaffected when disabling A. |
| `REV-09` | Key expired at exact exclusive `validUntil`. | Reject. |
| `REV-10` | Key before `validFrom`. | Reject. |
| `REV-11` | Swap Key ID A→B keeping signature A. | HMAC mismatch, no fallback. |
| `REV-12` | Client claims B yet signs with secret A. | Reject, fix SDK snapshot. |
| `REV-13` | Send repeated control-plane revoke calls. | Idempotent no-op, never reactivate. |
| `REV-14` | Attempt registering a new secret under a `REVOKED` ID. | Registry blocks ID recycling. |
| `REV-15` | Registry timeout on initial lookup. | `UNAVAILABLE`, fail closed. |
| `REV-16` | Registry timeout after nonce claim on final recheck. | Fail closed, do not refund nonce. |
| `REV-17` | Nonce store unavailable. | Fail closed, no business handler. |
| `REV-18` | Two concurrent requests with same nonce. | At most one claim succeeds in shared atomic store. |
| `REV-19` | Gateways A/B receive invalidation at different delays. | Measure enforcement lag and check SLA. |
| `REV-20` | Gateway restarts with stale cache. | Reconcile/watermark before admitting. |
| `REV-21` | Invalidation events arrive duplicate/out-of-order. | Monotonic revision; never resurrect key. |
| `REV-22` | Redis failover / cache eviction. | Never fail open; evaluate replay TTL gap separately. |
| `REV-23` | Request signed for `PROD` sent to `SANDBOX`. | Audience/MAC/credential policy rejects. |
| `REV-24` | Proxy rewrites signed URI/header value. | MAC mismatch or policy rejection. |
| `REV-25` | Duplicate `X-Key-Id`/`X-Signature` differing in case. | Reject prior to merging. |
| `REV-26` | Key ID value uppercased. | Reject per grammar/lookup/MAC contract. |
| `REV-27` | Exposed secret used to sign **fresh** timestamp/nonce. | `REVOKED` key still rejected. |
| `REV-28` | Request authenticated then revoked before backend commit. | Follows **in-flight business policy**. |
| `REV-29` | Retry intent with B after A revoked. | Auth B + authorization + idempotency succeed. |
| `REV-30` | Valid HMAC yet lacks tenant/scope permission. | Authorization rejects, typically `403`. |
| `REV-31` | Unauthorized caller issues revoke command. | Control-plane authorization rejects/audits. |
| `REV-32` | Revoke commits yet admin response drops. | Idempotent retry never restores `ACTIVE`. |
| `REV-33` | Revoke audit log contains secret or full signature. | Data-leak test fails, fix allowlist. |
| `REV-34` | `ACTIVE` cache persists past revocation SLA. | Test fails, alert and fix invalidation/reconciliation. |
| `REV-35` | Registry primary/replica show different revisions. | Matches consistency policy; never silently accept stale state. |

### Multi-Instance Testing

1. Deploy **two gateways**, a revisioned registry, a shared nonce store, and a harmless test backend.
2. Provision fixture credentials, sign fresh requests with fresh nonces; verify baseline `ACTIVE` across all paths.
3. Commit revocation, record `T1` and revision, while continuously sending test requests across every gateway/region.
4. Record **last observed acceptance** and **first verified denial** per gateway; compare against policy SLA.
5. Inject lost/out-of-order invalidations, stale caches, node restarts, registry outages, failovers, and clock skew.
6. Assert both authentication and **business effect counts** per the in-flight contract; inspect DB/outbox rather than HTTP status alone.
7. Repeat for A/B rotation and client-level disable to confirm scoped enforcement.

Never fire side-effecting `POST` bursts into production just to test revocation. Use sandboxes/fixtures and authorized operational procedures.

## 17. Practical Exercises

### Exercise 1 — Valid MAC After Revocation

Key A is `REVOKED` at `02:01:00Z`. A request signed at `02:00:00Z` arrives at `02:01:10Z` with a valid MAC, unused nonce, and fresh timestamp. Should it be accepted?

**Hint:** No, under a contract where revocation takes effect at the verifier. Requests signed pre-revocation are not auto-exempted; if a gateway with an `ACTIVE` cache still accepts it, that is a propagation issue.

### Exercise 2 — Two Keys for the Same Client

Client A holds old key `a-202611` and new key `a-202702` under the same principal; an operator revokes the old key, and the new key keeps working. Is this a bug?

**Hint:** No, if targeting **a single credential** for revocation. Blocking the entire client requires client-level disable or revoking all credentials.

### Exercise 3 — 10-Minute Stale Cache

The registry commits revocation at `12:00Z`, while a gateway caches `ACTIVE` until `12:10Z` without invalidation. The system markets "instant revocation." What claim is false?

**Hint:** The instant claim is unsubstantiated; it needs a defined consistency/propagation SLA and matching invalidation/strong checks.

### Exercise 4 — Mid-Verification Race

The gateway looked up `ACTIVE`, then an operator revokes, yet the gateway still forwards the principal to the backend. Does adding one final read guarantee no race?

**Hint:** No. Revocation can commit immediately after the final read. In-flight contracts and point-of-use/transactional coordination are required to stop all effects.

### Exercise 5 — Leaked Secret vs. Longer Nonces

Secret A appears in a log. The team proposes raising the nonce TTL to 24 hours instead of revoking. Does that solve the problem?

**Hint:** No. Anyone holding the secret can sign fresh nonces and timestamps. You must revoke/rotate and investigate unauthorized usage.

### Exercise 6 — Falling Back to A When B Breaks

A was `REVOKED` due to suspected compromise, and B fails with `INVALID_SIGNATURE` because the SDK paired ID B with secret A. Should you re-activate A?

**Hint:** No. Fix the SDK snapshot/provisioning for B or issue a brand-new key; never resurrect a compromised credential.

### Exercise 7 — Idempotent Retry After Revocation

A `POST` under A committed yet its response dropped; the client uses B and a fresh nonce while keeping the business `Idempotency-Key`. Should the backend create a second order?

**Hint:** No, if it represents the same intent and the idempotency contract guarantees deduplication. B's authn/authz must pass, and idempotency must be scoped by authenticated client/tenant/intent.

### Exercise 8 — Registry Timeout

The gateway returns `401 unknown_key` for every request during a registry timeout. Is this fail-open? What is wrong with it?

**Hint:** If requests are blocked, it isn't fail-open on access, yet it misclassifies the error and hides a dependency outage. Return internal `UNAVAILABLE`, an appropriate HTTP 5xx, alert, and never fall back.

### Exercise 9 — Duplicate Headers

A proxy receives `X-Key-Id: A` and `x-key-id: B` in the same request; the gateway picks A while the backend picks B. How do you fix it?

**Hint:** Reject duplicate security headers at ingress before merging, because HTTP field names are case-insensitive.

### Exercise 10 — Out-of-Order Events

A gateway receives revision `101=REVOKED` before revision `100=ACTIVE`. If it always applies last-arrived, what is the risk?

**Hint:** The revoked key gets resurrected by the stale event. Only apply strictly higher monotonic revisions and reconcile against the source of truth.

## 18. Testing and Investigation Report Template

```text
Scenario: Emergency revoke for synthetic credential A
Audience: orders-api-prod
Credential: <AUDIT_FINGERPRINT> (never log raw secret)
Registry commit: 2026-11-28T02:01:00Z, revision 1460
Propagation contract: <POLICY_SLA>
Gateway instances: gw-a, gw-b
Last observed acceptance after commit: <VALUE_OR_NONE>
First verified denial per gateway: <TIMESTAMPS>
Nonce store availability: <STATE>
In-flight business effect check: <COUNT_AND_TXN_REFS>
Key B still active after A revoked: PASS / FAIL
Client-level disable: PASS / FAIL / NOT_COVERED
Fail-closed on registry outage: PASS / FAIL
Overall: PASS / FAIL / NOT_COVERED
```

`<...>` are placeholders. Never report `PASS` for untested environments. Separate **revocation committed** from **revocation enforced**. For multi-region deployments, capture policy versions, dependency health, and actual propagation times.

### Verifying Business Impact

Requests authenticated prior to revocation can still produce side effects afterward. Correlate **registry commit, verifier policy checkpoints, request IDs, and transaction commit times** to evaluate against the in-flight contract. Whenever ongoing business effects must also be halted, tests must cover **authorization/transactions**, not just HMAC middleware.

## 19. Implementation Checklist and Conclusion

- [ ] Distinguish single-key revocation, client disablement, scope revocation, expiry, rotation, and audit retention.
- [ ] Registry identifies a credential version with a unique Key ID, independent secret, audience, scheme, principal/tenant, status, validity, and revision.
- [ ] `REVOKED` is terminal; never re-enable or recycle compromised IDs.
- [ ] Control-plane revocation enforces admin authentication/authorization, exact targeting, idempotent operations, revisions, and auditing.
- [ ] Verifier rejects `REVOKED` credentials **even with valid MAC, fresh timestamp, and unused nonce**.
- [ ] Signed canonical requests bind Key ID, audience, method/raw URI, headers, body digest, timestamp, and nonce.
- [ ] Verifier picks **exactly one secret** via `(trustedAudience,keyId)`, never trying other secrets or downgrading schemes.
- [ ] Registry/secret manager/nonce store unavailable → **fail closed**, never creating principals or executing business logic.
- [ ] Positive caches enforce TTLs/invalidations/versions/watermarks, reconcile after restarts, and measure **revocation enforcement SLA**.
- [ ] Out-of-order events, duplicates, or stale replicas can never flip a `REVOKED` credential back to `ACTIVE`.
- [ ] When strong in-flight guarantees are required, enforce point-of-use/transactional checks; a single final recheck does not eliminate all races.
- [ ] Nonce claim occurs only after MAC; shared atomic store with TTL spans the signed timestamp freshness window.
- [ ] Never wipe the entire nonce store upon revocation, as doing so can reopen replays for other keys.
- [ ] Rotation issues **new ID + new secret**; clients load atomic pair snapshots, and overlap applies only when policy allows.
- [ ] When a secret leaks, never use timestamps/nonces as excuses to delay revocation; execute containment, rotation, and impact assessment.
- [ ] Revoking A does not automatically disable B; client-level disable applies cleanly to all client credentials.
- [ ] Gateways/backends cannot be bypassed, trusted principal context is protected, and signed resource routes cannot be swapped.
- [ ] Method/resource/tenant/scope authorization always runs independently after authentication.
- [ ] `POST` retries under B after revoking A use fresh nonce/signature and stable `Idempotency-Key` per business intent.
- [ ] Logs/audits/metrics omit secrets/full signatures/canonical requests and unnecessary PII.
- [ ] Tests cover revoked/expired/unknown keys, mid-flight revocation, stale caches, wrong audiences, duplicate headers, outages, rotation, concurrent replays, and business effects.
- [ ] Reports separate commit, propagation, observed enforcement, and side effects; mark untested areas `NOT_COVERED`.

**Conclusion:** **Credential revocation is a policy decision that must be consistently enforced, not merely a database flag.** Requests using a revoked key must be rejected **even when the full HMAC is valid, the timestamp is fresh, and the nonce is unused**. Achieving that in distributed systems requires a **registry with trusted status/revisions, no Key ID recycling, cache invalidation with measurable SLAs, fail-closed handling, explicit in-flight policies, auditing, and multi-instance testing**. Key rotation swaps credentials, nonces stop replays, idempotency stops duplicate business intent, and **authorization** constrains resources/tenants/scopes. No substitute replaces revoking a compromised secret.
