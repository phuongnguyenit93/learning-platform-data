# Credential Rotation in HMAC HTTP Request Authentication

## Learning Objectives

In the **Credential lifecycle** chapter, **Credential rotation** is the controlled process of replacing an active credential with a new one: **generate a new key → distribute securely → enable verifiers to accept the new key → switch clients to sign with the new key → drain and revoke the old key**. For HMAC HTTP request authentication, this is not merely changing the `keyId` string; essentially, it means replacing the **raw shared secret**, managing key states, and ensuring every verifier accepts only keys **currently permitted for use**.

This lesson belongs to the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module: designing HTTP request authentication using **HMAC with a shared secret** and a **canonical request** covering method, URI, headers, or body per signing contract; learners practice signature verification, replay protection with timestamp/nonce, key rotation management, proxy/gateway testing, and distinguishing authentication from authorization.

After completing this lesson, you will be able to:

- Distinguish **credential issuance**, **activation**, **scheduled rotation**, **emergency rotation**, **retirement**, **revocation**, **expiry**, and **recovery**.
- Plan a key rollover with an overlap phase where verifiers accept **two designated keys** while clients **sign with a single current key per attempt**.
- Design `(audience, clientId, keyId)` as a composite lookup, generate `keyId` and raw HMAC secrets independently, and sign `keyId` inside the canonical request to block key substitution.
- Apply **not-before**, **not-after**, **cutover deadlines**, `ACTIVE`/`RETIRING`/`REVOKED` states, and fail-closed rules when the registry/policy is untrustworthy.
- Explain why **a revoked key must be rejected even when its HMAC is mathematically valid**, and why rolling back to a compromised key is not valid recovery.
- Coordinate **timestamp/nonce**, key rotation, and `Idempotency-Key` to handle request retries without allowing replay or duplicate side effects.
- Write Java 17 code simulating signer/verifier, a multi-key registry, signer cutover, overlap windows, revocation, and negative tests.
- Establish runbooks, telemetry, rollback criteria, canaries, and failover/multi-region testing before rollout.

## 1. What Is Credential Rotation and Why Do It?

### 1.1. What Components Make Up an HMAC Credential?

A record can be represented as:

```text
Credential {
  audience          = payments-api-prod
  clientId          = payout-worker-prod
  principalId       = service-account-payout-worker
  keyId             = kid_V7qv30DdLVKzzbE7DZ4tjA
  rawSecretRef      = secret-manager://payments/clients/worker/v7
  algorithm         = HmacSHA256
  canonicalVersion  = hmac-rotation-v1
  status            = ACTIVE
  notBefore         = 2026-11-01T00:00:00Z
  verifyUntil       = 2026-12-01T00:00:00Z
  allowedScopes     = [payouts:create]
  allowedTenants    = [merchant-42]
}
```

`keyId` is an **identifier that can be transmitted in HTTP requests**. It is **not the raw secret**, not a bearer token, and not proof of authorization. `rawSecretRef` points to a controlled secret store; the verifier must retrieve the **raw secret bytes** from the protected store (or invoke sign/verify primitives on a cryptographic service per architecture).

Signer and verifier share the same key material. Anyone obtaining the **raw secret** can generate **new HMACs**, with fresh timestamps and nonces, for any request that credential is permitted to sign. Therefore, the key lifecycle must provide regular policy-driven rotation and **immediate revocation upon compromise**.

### 1.2. Two Different Drivers for Rotation

| Type | Goal | Should overlap be long? | Handling the old key |
| --- | --- | --- | --- |
| **Planned/scheduled rotation** | Reduce key lifetime, routine hygiene, policy compliance. | **May** have a finite overlap if the old secret is not suspected of compromise. | `ACTIVE → RETIRING → REVOKED` at cutover. |
| **Emergency/compromise rotation** | Limit damage when a secret shows signs of theft/leakage. | **Do not extend overlap to preserve availability** if doing so keeps a leaked credential alive. | Revoke immediately per incident policy; reissue over a clean channel. |

If the secret manager is temporarily unreachable yet the secret shows no sign of exposure, that is primarily an **availability/recovery incident**. Do not treat it automatically as compromise, yet never fall back to any default secret to bypass HMAC checks.

### 1.3. What Rotation Does Not Automatically Solve

Changing the raw HMAC secret **does not automatically**:

- Fix inconsistent canonicalization across client/gateway/server.
- Stop replays within the timestamp window if no nonce store exists.
- Stop two `POST` requests with the same logical operation and different nonces when business idempotency is missing.
- Revoke the principal's resource permissions if authorization policies were not updated.
- Purge secrets already leaked into repositories, logs, crash dumps, support tickets, or backups.
- Guarantee every node/region has received the `REVOKED` state.

Rotation exists to **replace and govern key material**, not to substitute for other request-protection layers.

## 2. Credential State Model and Time Boundaries

### 2.1. Illustrative State Machine

```mermaid
stateDiagram-v2
    [*] --> ISSUED: Issue new keyId and new secret
    ISSUED --> ACTIVE: Activate after provisioning and testing
    ACTIVE --> RETIRING: Start planned cutover
    RETIRING --> REVOKED: Overlap / cutover deadline ends
    ACTIVE --> REVOKED: Compromise / emergency revocation
    ISSUED --> REVOKED: Cancel unused credential
    REVOKED --> [*]: Never auto-resurrect from backup
```

**This is the lesson's model**, not a mandatory status enum across all vendors. Platforms may use `PENDING`, `SECONDARY`, `DISABLED`, `EXPIRED`, `DESTROYED`, or two booleans. Regardless of naming, policy must answer two **independent** questions:

- May this credential currently be **used by the client to sign new requests**?
- May this credential currently be **used by the server to verify incoming requests**?

In planned rotation, an old key in `RETIRING` is normally **no longer chosen by signers as the default key**, while verifiers **continue verifying against it** until a finite deadline.

### 2.2. Distinguishing `notBefore`, `retireAt`, and `verifyUntil`

Consider an example UTC timeline:

```text
UTC Time -------------->

T0: K_old ACTIVE, K_new ISSUED
    |
T1: securely distribute K_new to client/verifiers
    |
T2: K_new ACTIVE for verify; K_old remains ACTIVE
    |
T3: switch signer to K_new; K_old becomes RETIRING
    |
T4: observe zero legitimate clients signing with K_old
    |
T5: K_old verifyUntil reached; REVOKED/DISABLED
    |
T6: purge old secret per retention/forensics policy
```

A design might specify:

```text
K_new.notBefore      = T2
K_old.retireAt       = T3
K_old.verifyUntil    = T5 (exclusive)
K_old.status         = RETIRING during [T3, T5)
```

**`verifyUntil` is not the client-sent timestamp.** It is the instant **the current server** stops accepting the credential. If a request was signed at `T4` yet arrives at the server after `T5`, it is **not automatically accepted** merely because `X-Timestamp` is still within the freshness window. The verifier evaluates **credential policy at verification time**.

### 2.3. Blocking Revoked Keys Even When Signatures Match

Suppose a client holds the old key's raw secret:

```text
signedTimestamp = nowEpochSeconds()
nonce = random16Bytes()
rawMac = HMAC-SHA256(oldSecret, canonical(method, uri, body, ...))
```

If the registry marks `K_old = REVOKED`, the verifier **must reject before establishing an authenticated principal**, even when `rawMac` matches mathematically using `oldSecret`. There is no "timestamp still fresh exception" for revoked keys, absent an explicitly designed and approved policy — and for suspected compromise, permissions must never be kept open merely to avoid downtime.

### 2.4. Overlap Must Not Be Infinite

Overlap enables gradual rollout across client SDKs, proxies, server nodes, and deployment regions. However, accepting both `K_old` and `K_new` simultaneously:

- Increases the amount of key material still valid during the window.
- Requires explicit **deadlines**, states, and termination criteria.
- Can cause business duplicates if the `Idempotency-Key` store is wrongly scoped by `keyId`.
- Requires monitoring how many requests still use `K_old` and from which clients/instances.

Never leave an old key in `RETIRING` for months just because "one client hasn't upgraded yet"; assign an owner/incident handler, a deadline, and an isolation/revocation plan.

## 3. Designing Safe Key IDs, Secrets, and Credential Registries

### 3.1. New Secrets Must Be Independent from Old Secrets

Correct:

```java
SecureRandom rng = new SecureRandom();

byte[] keyIdBytes = new byte[16];
rng.nextBytes(keyIdBytes);
String newKeyId = "kid_" + Base64.getUrlEncoder()
        .withoutPadding().encodeToString(keyIdBytes);

byte[] newRawSecret = new byte[32];
rng.nextBytes(newRawSecret); // New secret, never derived from old key.
```

This is an illustrative snippet; full code follows later.

**Wrong:**

```text
newKeyId = "2026-12"
newRawSecret = oldRawSecret     # Key material unchanged.

newRawSecret = Base64URL(oldSecret)
newRawSecret = SHA256(oldSecret)       # Not an independent standard
                                      # secret-issuance workflow.

newKeyId = Base64URL(newRawSecret)    # Exposes raw secret in public ID.
```

When rotating away from a compromised key, **changing only the key ID** does not strip an attacker holding the old secret of their ability to compute HMACs. Re-encoding key material or hashing the old secret does not replace **generating an independent CSPRNG secret** and revoking the leaked credential.

### 3.2. Why Is the Lookup Namespace Three-Part?

```text
registry.lookup(
  expectedAudience,    # Defined by server service/route policy
  claimedClientId,     # Untrusted when freshly parsed from header
  claimedKeyId         # Untrusted when freshly parsed from header
)
```

| Component | Example | Role |
| --- | --- | --- |
| Audience | `payments-api-prod` | Prevents reusing the same credential across wrong services/environments. |
| Client ID | `payout-worker-prod` | Identifies the credential group of one identity. |
| Key ID | `kid_abcd...` | Selects the specific key-version record. |

Two clients **may share identical key ID strings** while having distinct secrets, scopes, and rotation schedules. If a verifier looks up by `keyId` alone, it may pick another client's key by mistake.

Both `clientId` and `keyId` are **untrusted lookup hints** until the MAC is verified. Authenticated principal and scopes must come from the **verified credential record**, not from arbitrary client-sent fields.

### 3.3. Key Status and Secret References Must Be Independently Protected

Illustrative record:

```text
CredentialRecord {
  audience, clientId, keyId,
  principalId,
  secretRef,
  algorithm="HmacSHA256",
  canonicalVersion="credential-rotation-v1",
  status=ACTIVE|RETIRING|REVOKED|ISSUED,
  notBefore, verifyUntil,
  policyRevision,
  scopes, tenantBindings
}
```

- **Secret manager/KMS/HSM:** protects raw secrets, read/unwrap permissions, and access audits.
- **Credential registry:** is the authority for key ID, principal/audience, policy, and current status.
- **Verifier:** never falls back to another secret and never switches algorithms based on caller input.
- **Signer:** picks the right key ID paired with the provisioned raw secret, never sending the raw secret in HTTP headers.

Never log secrets or raw `Authorization` headers in gateway logs. Key IDs can typically appear in requests, yet still require limiting metadata disclosure, rate limiting, and anti-enumeration controls.

### 3.4. Key Issuance Policy When a Client Loses a Credential

If a client loses its secret yet the issuer retains a protected copy, a re-provisioning workflow over an independent trust channel may exist. However, whenever compromise is suspected, **rotate/revoke immediately** rather than resending a potentially leaked secret. Never hand out a raw secret to anyone merely knowing `keyId`.

If the secret was permanently destroyed with no recoverable copy, never try to reverse-engineer it from HMAC signatures or `keyId`. Replace it with a new credential bearing an independent key ID/secret, update client/verifiers, and revoke the old record per policy.

## 4. Zero-Downtime Planned Rotation: Staged Rollout

### 4.1. Dual Verification, Single Signing Model

During the overlap phase:

```mermaid
sequenceDiagram
    autonumber
    participant O as Security / Credential Issuer
    participant R as Registry + Secret Manager
    participant V as Verifier Fleet
    participant C as Client Signer
    O->>R: Issue K_new + new secret in ISSUED
    R-->>V: Distribute new record/key policy
    V->>V: Ready to verify K_new once activated
    O->>R: Activate K_new; mark K_old RETIRING
    O->>C: Switch signer config from K_old to K_new
    C->>C: Generate fresh timestamp/nonce, compute HMAC with K_new
    C->>V: Authorization keyId=K_new + MAC_new
    V->>R: Check status and record for K_new
    V->>V: Validate HMAC, timestamp, nonce claim
    V-->>C: Request authenticated if policy passes
    Note over O,V: Observe K_old traffic until deadline
    O->>R: REVOKE K_old at cutover
    R-->>V: Invalidate stale K_old record
```

**Dual verification** means the verifier **accepts requests signed with either of the two key IDs currently authorized by the registry**, **not** that it tries every available secret on a single request.

**Single signing** means the client should have **one explicitly selected credential per attempt**; a client may reload config and sign the next attempt with `K_new`, rather than sending "a request signed with all keys and letting the server pick whichever matches." Sending multiple signatures, if ever required, is **a different protocol** that must be designed separately.

### 4.2. Stage-by-Stage Checklist

| Stage | Action | Evidence Before Advancing |
| --- | --- | --- |
| **Prepare** | Inventory signer instances, gateway nodes, key consumers; lock contract, owner, deadline. | All consumers of `K_old` identified. |
| **Issue** | Generate `K_new` and independent raw secret; store in protected store, status `ISSUED`. | Registry unique, secret protected, provisioning audited. |
| **Distribute** | Provision new secret to client/secret delivery, supporting controlled rollback. | Client has exact `keyId + secret`; no secret logged. |
| **Activate verification** | Verifiers ready to verify `K_new`, registry status `ACTIVE` at target time. | Canary HMAC tests with `K_new` pass across regions. |
| **Switch signer** | Switch client to sign only with `K_new`; `K_old` `RETIRING` until deadline. | Traffic signed with `K_new` rises, no abnormal MAC error spike. |
| **Drain** | Wait for in-flight requests, retries, and lagging clients on `K_old` to move to `K_new`. | `K_old` metrics near 0; deadline confirmed. |
| **Revoke** | Stop accepting `K_old` per authoritative policy; invalidate caches. | Negative tests confirm `K_old` rejected on every node. |
| **Cleanup** | Purge old secret from clients/secret caches per retention and incident policy. | Audit/owner sign-off, no unauthorized copies remaining. |

**Never invert the order** by having clients switch to `K_new` before verifiers are ready: legitimate requests will be rejected en masse. Conversely, once all verifiers hold `K_new`, clients can migrate gradually without any service downtime.

### 4.3. Canaries, Config Revisions, and Rollback

A controlled rollout should:

- Select canary client/verifier cohorts, monitoring `keyId` (redacted/access-controlled metadata), MAC failures, and latency.
- Test at **the real trust boundary**, not just directly against the backend bypassing the gateway.
- Use **configuration revisions** to verify which version is deployed on each node, rather than letting pods guess the current key.
- Support **rolling back the signer from `K_new` to `K_old`** only while `K_old` **is unrevoked/uncompromised**, permitted by policy, and before its deadline.
- Once `K_old` is `REVOKED`, rolling the client back to `K_old` is **invalid**. If `K_new` breaks, fix forward or issue another new key rather than resurrecting `K_old`.
- Detect divergence across verifier regions: `K_new` `ACTIVE` in region A yet unprovisioned in B causes intermittent load-balanced failures.

A passing canary only proves some requests succeed; to conclude rotation succeeded, run **negative tests** proving `K_old` is rejected post-revocation across **every** ingress path.

### 4.4. How Does the Old Key's Acceptance Deadline Relate to Timestamps?

Suppose freshness policy is:

```text
now - P <= signedTimestamp <= now + F
P = 300 seconds
F = 60 seconds
```

If a client signs with `K_old` at `T_cutover - 1` yet the request arrives at `T_cutover + 1`, even though the timestamp **is still within the window**, the key may already be **disallowed for verification** because current time passed `verifyUntil`.

The two checks are **independent**:

```text
Accept request = (
    keyStatusAllowsVerificationAt(serverNow)
    AND timestampInsideWindow(serverNow, signedTimestamp)
    AND validHmacWithSelectedKey
    AND nonceClaimedAtomically
    AND authorizedForEffectiveResource
)
```

To "drain" in-flight requests, set `K_old`'s `verifyUntil` **after the signer cutover time** by a deliberate margin (network/queue/time window/client retries), and only when the old secret is not suspected of compromise. Never extend the deadline by altering `X-Timestamp` or skipping revocation checks.

## 5. Emergency Rotation When a Secret Leaks

### 5.1. When to Skip Overlap?

Indicators warranting incident response activation:

- Raw secret appears in source repositories, access logs, crash dumps, CI artifacts, tickets, or chat.
- Client signer host/workload is compromised with access to read the secret.
- An unauthorized actor demonstrates the ability to sign fresh valid requests with the credential.
- Secret was shared beyond scope or misplaced without knowing who could read it.
- Suspected placement of secret inside `keyId` or loggable URLs/headers.

Emergency workflow:

```text
Detect suspected compromise
  |
  v
Contain access / isolate workload
  |
  v
Authoritative REVOKE K_old (can be immediate)
  |
  v
Provision independent K_new + S_new over clean channel
  |
  v
Roll out verified client/server key records
  |
  v
Audit HMAC requests, scopes, data and business side effects
  |
  v
Remove exposed copies / patch source of leak
  |
  v
Document incident and prevent recurrence
```

Immediate revocation may disrupt legitimate clients, yet **that may be the necessary choice to cut off the attacker's access**. Never keep a leaked key in `RETIRING` indefinitely "waiting for all SDKs to upgrade."

### 5.2. Revoking a Key Differs from Revoking a Principal

One principal can own **multiple credentials**. Revoking `K_old` does not necessarily disable the entire principal, nor should `K_new` be assumed safe if the key-issuing system, signer host, or operator account was compromised.

Distinguish:

- **Revoke one key:** block a single `(audience, clientId, keyId)`.
- **Disable principal/client:** block all credentials under the compromised identity.
- **Revoke business permissions:** change scopes/tenants/permissions, effective even if the key stays `ACTIVE`.
- **Rotate secret:** issue new raw key material; does not automatically revoke existing access tokens, sessions, or other copied keys.

Incident policy must evaluate **the scope of compromise**: was just one secret logged, or was the whole workload/secret manager breached? Deploying `K_new` onto a host **still controlled by an attacker** can immediately compromise the new key too.

### 5.3. Never Use an Old Backup to "Rescue" a Revoked Key

If a backup contains `K_old`'s secret and restores cleanly, that does not make `K_old` eligible again. The registry must preserve **authoritative revocation status** independently of backups, with proper revision/fencing, and never be overwritten by an old snapshot marking it `ACTIVE`.

**HMAC matching** and **AES-GCM backup decryption succeeding** are cryptographic checks; they **do not override** current credential policy.

## 6. Binding Key ID into the HMAC Canonical Request

### 6.1. `credential-rotation-v1` Contract

Example API creating reports/payouts with side effects:

```http
POST /v1/payouts?tenant=merchant-42 HTTP/1.1
Host: payments.example.test
Content-Type: application/json
Authorization: HMAC-SHA256 clientId="payout-worker-prod", keyId="kid_V7qv30DdLVKzzbE7DZ4tjA", timestamp="<epoch-seconds>", nonce="<22-char-base64url>", signature="<43-char-base64url>"
Idempotency-Key: <22-char-operation-id>
X-Content-SHA256: <43-char-base64url-body-sha256>

{"amount":120000,"currency":"VND"}
```

Values inside `<...>` are placeholders. `HMAC-SHA256` is an **illustrative custom scheme**; it is not a default HMAC scheme recognized by all HTTP frameworks. Client and server must publish the exact same grammar and canonical contract.

Canonical request **12 UTF-8 lines**, LF between lines, **no trailing LF**:

```text
HMAC-SHA256
credential-rotation-v1
payments-api-prod
payout-worker-prod
kid_V7qv30DdLVKzzbE7DZ4tjA
POST
/v1/payouts?tenant=merchant-42
application/json
<sha256-of-exact-body-base64url>
<idempotency-key-base64url>
<timestamp-epoch-seconds>
<nonce-base64url>
```

| Line | Data | Constraint |
| --- | --- | --- |
| 1–2 | Algorithm and canonical version | Pin `HMAC-SHA256`/`credential-rotation-v1`, no downgrade. |
| 3 | Audience | Known by verifier from route/service policy, never trusted from client header. |
| 4 | Client ID | Parsed ID, must belong to the verified credential record. |
| **5** | **Key ID** | **Signed verbatim by MAC**; switching `K_old` to `K_new` requires a new MAC. |
| 6–7 | Method and raw request-target | Must match exact method/URI seen by both gateway and verifier. |
| 8–9 | Content-Type and body SHA-256 | Hash **exact body bytes**, never re-serialize JSON. |
| 10 | Idempotency-Key | Kept constant when retrying the same logical operation, bound into MAC. |
| 11–12 | Timestamp/nonce | Fresh per signed attempt; freshness and anti-replay. |

Computation:

```text
bodyDigest   = SHA256(exactBodyBytes)
bodyHashText = Base64URL_NoPadding(bodyDigest)
canonical    = join(LF, 12 fields)
macBytes     = HMAC-SHA256(rawSecretBytesForKeyId, UTF8(canonical))
signature    = Base64URL_NoPadding(macBytes)       # 32 B -> 43 chars
```

**Never** use `keyId.getBytes(UTF8)` as the HMAC key. The server must look up the **exact record's secret** and verify its status. Even if `K_old` and `K_new` accidentally shared the same raw secret due to a provisioning bug, **signing `keyId` inside canonical bytes** still causes swapping `keyId` while keeping the old MAC to be rejected.

### 6.2. Parser and Registry Lookup During Overlap

A request may send:

```text
Authorization:
  scheme=HMAC-SHA256
  clientId=C
  keyId=K_old or K_new
  timestamp=T
  nonce=N
  signature=S
```

The verifier must:

1. Accept **exactly one** `Authorization` header, enforce length limits, and reject duplicate auth-params.
2. Parse scheme/auth-param names per HTTP rules, yet validate the **key ID value** against exact grammar (case-sensitive), never lowercasing/URL-decoding/truncating.
3. Look up **one** record by `(expectedAudience, clientId, keyId)`.
4. Check `ISSUED`/`ACTIVE`/`RETIRING`/`REVOKED`, algorithm, `canonicalVersion`, and `notBefore`/`verifyUntil`.
5. Independently compute body hash/canonical bytes, retrieve the record's raw secret bytes, compute the expected MAC, and compare via `MessageDigest.isEqual`.
6. Only after the MAC passes, trust the authenticated principal and claim the nonce in the shared store.
7. After authentication/replay, evaluate **authorization** and business idempotency/transaction.

Never iterate through all `ACTIVE` keys until one MAC matches: that blurs `keyId`, spikes CPU usage, risks key/algorithm mix-ups, and undermines blocking revoked keys. **Each request selects one key ID**, and the server checks against that exact ID.

### 6.3. Gateways and Request Byte Mutations

Key rotation sometimes coincides with gateway upgrades. If the edge rewrites URI/query, mutates headers, or gzips/re-serializes JSON bodies before backend verification, the MAC fails even though the new secret is completely valid. Never jump from "`K_new` MAC fails" to blaming the key manager for issuing the wrong secret without comparing canonical bytes first.

Establish an explicit trust boundary:

- **Gateway verifies** requests prior to rewrites, checking key status/nonce; forwards authenticated principal and effective operation over an authenticated/integrity-protected internal channel, stripping Internet-supplied principal headers.
- **Backend verifies** using preserved, tamper-protected original signed bytes/metadata; never trust `X-Original-URI` from external clients.
- **Delegation signing**, if present, requires its own contract with separate `keyId`/principal/audience and auditing; proxies must never silently swap `keyId` and reuse an old MAC.

## 7. Synchronizing Rotation Across Clients, Servers, and Multiple Regions

### 7.1. Signer Key Selection Differs from Verifier Key Decision

In multi-pod systems, client SDKs may roll out gradually:

```text
Client signer instance A: picks K_old until receiving new config
Client signer instance B: picks K_new after switch

Verifier node 1: registry accepts K_old (RETIRING), K_new (ACTIVE)
Verifier node 2: registry accepts K_old (RETIRING), K_new (ACTIVE)
```

This is a valid overlap state **within the published deadline**. However, if verifier node 2 lacks `K_new`, requests will fail randomly depending on load balancing. Test rollouts across entire regions, not just a single canary.

### 7.2. Authoritative State, Invalidation, and Split-Brain Incidents

A worse risk than 401 errors is one region **having revoked `K_old`** while another region still accepts it. The architecture needs:

- An **authoritative credential status** source with controlled revisions/generations.
- Cache invalidation with bounded latency; a **revocation SLA** strong enough for the threat model.
- When policy cannot be verified during suspected compromise, **fail closed** for affected credentials.
- Protection against stale backup/replica state rollbacks, preventing automatic `REVOKED → ACTIVE` flips.
- Negative tests ensuring `K_old` is rejected at **every ingress endpoint/region** past deadline, including during failover.
- Avoiding independent local configs across two regions choosing "currently ACTIVE key" without guaranteed convergence.

For systems demanding near-instant revocation, a verifier cache persisting for hours after the authority updates status is inappropriate. Make deliberate trade-offs among availability, status lookup latency, and maximum acceptance window for a leaked key.

### 7.3. Coordinating Clocks and Deadlines

Clients set `X-Timestamp` using their clocks; verifiers check the server clock. Additionally, key status has `notBefore`/`verifyUntil`. When nodes experience clock skew:

- Node A may consider `K_new` `ACTIVE` while B still sees `ISSUED`.
- Node A may continue accepting `K_old` while B has passed the deadline.
- For timestamps right on the boundary, the same request can be accepted or rejected inconsistently.

Use **reliable time synchronization**, monitor skew, and define inclusive/exclusive deadlines clearly. A simple policy is `notBefore <= now < verifyUntil` with **`verifyUntil` exclusive**. Factor clock skew into rollout timing and tests rather than "solving" it by infinitely widening verification windows.

### 7.4. Secret Distribution and Operational Hygiene

New raw secrets must be provisioned to authorized clients/verifiers via a **secret manager/workload identity or approved protected channel**, keeping secrets out of:

- Source code, image build layers, CI logs, and test artifacts.
- URLs/query params, public `keyId`, error responses, and raw `Authorization` logging.
- Unprivileged chat/tickets/email used as credential delivery channels.
- Gateway metrics labels, tracing baggage, or structured logging.

Audit who created the key, who activated it, who read/distributed it, who revoked it, timestamps, and reasons. `keyId` is typically not designed as a secret, yet still leaks enumeration metadata and should be logged under minimal-disclosure policies.

## 8. Java 17: Simulating Dual-Key Verification, Cutover, and Revocation

The `CredentialRotationHmacDemo.java` example targets **JDK 17+**. It intentionally keeps the registry and nonce store in one JVM so learners can observe **how key state changes the verifier's verdict on the same request**, rather than presenting JVM memory as a distributed security store.

The program demonstrates:

1. Issuing two credentials with **independent random key IDs** and **independent 32-byte random HMAC secrets**.
2. `K_old` starting `ACTIVE`, `K_new` in `ISSUED`: requests signed with `K_new` are rejected even though the HMAC computes cleanly.
3. Transitioning `K_new` to `ACTIVE` and `K_old` to `RETIRING` with `verifyUntil = t0 + 120s`; during overlap, requests signed by **either key** succeed.
4. Swapping `keyId` on a `K_old` attempt while keeping the old MAC: rejected even though `K_new` is `ACTIVE`.
5. Intentionally reusing **the same nonce** with `K_new` after `K_old` already claimed it: the principal-scoped replay store blocks nonce reuse across key rotation.
6. When the server clock hits exact `verifyUntil` (exclusive), `K_old` is rejected even with valid MAC and fresh timestamp.
7. Once `K_old` is `REVOKED`, new attempts computed with the old secret are rejected.
8. `K_new` continues working after cutover; after emergency revocation of `K_new` itself, the verifier rejects it too.
9. All attempts preserve **the same `Idempotency-Key` for one logical operation** to show changing key ID does not imply a new operation; the demo does not execute real payouts.

### 8.1. Complete Source Code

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
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class CredentialRotationHmacDemo {
    private static final String AUDIENCE = "payments-api-prod";
    private static final String CLIENT = "payout-worker-prod";
    private static final String PRINCIPAL = "svc-payout-worker";
    private static final long PAST = 300L;
    private static final long FUTURE = 60L;

    private static final Pattern CLIENT_ID = Pattern.compile(
            "[A-Za-z0-9_-]{1,64}");
    private static final Pattern KEY_ID = Pattern.compile(
            "kid_[A-Za-z0-9_-]{22}");
    private static final Pattern TARGET = Pattern.compile(
            "/v1/payouts\\?tenant=[A-Za-z0-9_-]{1,64}");
    private static final Pattern TIMESTAMP = Pattern.compile(
            "[1-9][0-9]{0,11}");

    private static final Base64.Encoder ENC =
            Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder DEC =
            Base64.getUrlDecoder();

    private CredentialRotationHmacDemo() {}

    enum Status { ISSUED, ACTIVE, RETIRING, REVOKED }

    record KeyRef(String audience, String clientId, String keyId) {}

    record Credential(
            KeyRef ref, String principalId, byte[] secret,
            Status status, long notBefore, long verifyUntil) {
        Credential {
            secret = Objects.requireNonNull(secret).clone();
        }

        @Override public byte[] secret() {
            return secret.clone();
        }

        Credential transition(Status next, long newVerifyUntil) {
            return new Credential(
                    ref, principalId, secret, next,
                    notBefore, newVerifyUntil);
        }
    }

    record Operation(
            String method, String rawTarget, String contentType,
            byte[] body, String idempotencyKey) {
        Operation {
            body = Objects.requireNonNull(body).clone();
        }

        @Override public byte[] body() {
            return body.clone();
        }
    }

    record SignedAttempt(
            KeyRef credential, Operation operation,
            String timestamp, String nonce, String bodyHash,
            String signature) {}

    enum Verdict {
        ACCEPTED, INVALID_INPUT, INVALID_CREDENTIAL,
        OUTSIDE_WINDOW, BAD_MAC, REPLAYED, FORBIDDEN
    }

    static final class Registry {
        private final ConcurrentMap<KeyRef, Credential> records =
                new ConcurrentHashMap<>();

        Credential issue(
                SecureRandom random, String audience,
                String clientId, String principal,
                Status initialStatus, long notBefore) {
            if (!CLIENT_ID.matcher(clientId).matches()) {
                throw new IllegalArgumentException("Invalid client ID");
            }
            for (int i = 0; i < 10; i++) {
                byte[] idBytes = new byte[16];
                byte[] rawSecret = new byte[32];
                // Independent: never derive secret from ID or old key.
                random.nextBytes(idBytes);
                random.nextBytes(rawSecret);
                String id = "kid_" + ENC.encodeToString(idBytes);

                KeyRef ref = new KeyRef(audience, clientId, id);
                Credential record = new Credential(
                        ref, principal, rawSecret, initialStatus,
                        notBefore, Long.MAX_VALUE);
                Arrays.fill(idBytes, (byte) 0);
                Arrays.fill(rawSecret, (byte) 0);

                if (records.putIfAbsent(ref, record) == null) {
                    return record;
                }
            }
            throw new IllegalStateException("No unique ID allocated");
        }

        Credential lookup(KeyRef ref) {
            return records.get(ref);
        }

        void activate(KeyRef ref) {
            records.compute(ref, (ignored, old) -> {
                if (old == null || old.status() != Status.ISSUED) {
                    throw new IllegalStateException("Cannot activate");
                }
                return old.transition(Status.ACTIVE, Long.MAX_VALUE);
            });
        }

        void retire(KeyRef ref, long untilExclusive) {
            records.compute(ref, (ignored, old) -> {
                if (old == null || old.status() != Status.ACTIVE
                        || untilExclusive <= old.notBefore()) {
                    throw new IllegalStateException("Cannot retire");
                }
                return old.transition(Status.RETIRING, untilExclusive);
            });
        }

        void revoke(KeyRef ref) {
            records.compute(ref, (ignored, old) -> {
                if (old == null) {
                    throw new IllegalStateException("Unknown credential");
                }
                if (old.status() == Status.REVOKED) {
                    return old;
                }
                return old.transition(Status.REVOKED, 0L);
            });
        }
    }

    static final class DemoNonceStore {
        // RAM on a single JVM only; no TTL/failover/multi-node.
        private final Set<String> claimed =
                ConcurrentHashMap.newKeySet();

        boolean claim(
                String audience, String principal, String nonce) {
            return claimed.add(
                    audience + "|" + principal + "|" + nonce);
        }
    }

    static boolean matches(Pattern p, String text) {
        return text != null && p.matcher(text).matches();
    }

    static byte[] strictBase64Url(
            String text, int textLength, int byteLength) {
        if (text == null || text.length() != textLength
                || !text.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException("Bad Base64URL");
        }
        byte[] raw = DEC.decode(text);
        if (raw.length != byteLength
                || !ENC.encodeToString(raw).equals(text)) {
            throw new IllegalArgumentException(
                    "Noncanonical Base64URL");
        }
        return raw;
    }

    static String newToken(SecureRandom random) {
        byte[] bytes = new byte[16];
        random.nextBytes(bytes);
        String text = ENC.encodeToString(bytes);
        Arrays.fill(bytes, (byte) 0);
        return text;
    }

    static void validate(SignedAttempt attempt) {
        if (attempt == null || attempt.operation() == null
                || attempt.credential() == null) {
            throw new IllegalArgumentException("Missing request");
        }
        KeyRef id = attempt.credential();
        if (!AUDIENCE.equals(id.audience())
                || !matches(CLIENT_ID, id.clientId())
                || !matches(KEY_ID, id.keyId())) {
            throw new IllegalArgumentException("Invalid credential ID");
        }
        strictBase64Url(id.keyId().substring(4), 22, 16);
        Operation op = attempt.operation();
        if (!"POST".equals(op.method())
                || !matches(TARGET, op.rawTarget())
                || !"application/json".equals(op.contentType())
                || op.body().length == 0
                || op.body().length > 1_048_576) {
            throw new IllegalArgumentException("Bad HTTP operation");
        }
        strictBase64Url(op.idempotencyKey(), 22, 16);
        if (!matches(TIMESTAMP, attempt.timestamp())) {
            throw new IllegalArgumentException("Invalid epoch seconds");
        }
        strictBase64Url(attempt.nonce(), 22, 16);
    }

    static byte[] sha256(byte[] bytes)
            throws GeneralSecurityException {
        return MessageDigest.getInstance("SHA-256").digest(bytes);
    }

    static String canonical(SignedAttempt a, String bodyHash) {
        validate(a);
        strictBase64Url(bodyHash, 43, 32);
        KeyRef id = a.credential();
        Operation op = a.operation();
        return String.join("\n",
                "HMAC-SHA256",
                "credential-rotation-v1",
                AUDIENCE,
                id.clientId(),
                id.keyId(), // Signed: swapping ID -> must change MAC.
                op.method(),
                op.rawTarget(),
                op.contentType(),
                bodyHash,
                op.idempotencyKey(),
                a.timestamp(),
                a.nonce());
        // Exact 12 UTF-8 lines, LF, no trailing LF.
    }

    static byte[] hmac(byte[] secret, String canonicalText)
            throws GeneralSecurityException {
        Mac engine = Mac.getInstance("HmacSHA256");
        engine.init(new SecretKeySpec(secret, "HmacSHA256"));
        return engine.doFinal(
                canonicalText.getBytes(StandardCharsets.UTF_8));
    }

    static SignedAttempt sign(
            Credential signingCredential, Operation operation,
            String timestamp, String nonce)
            throws GeneralSecurityException {
        // Test crypto helper. Does NOT enforce signer status policy.
        // Works on revoked keys too, to test that the verifier MUST reject.
        KeyRef id = signingCredential.ref();
        String bodyHash = ENC.encodeToString(sha256(operation.body()));
        SignedAttempt unsigned = new SignedAttempt(
                id, operation, timestamp, nonce, bodyHash, "");
        String signature = ENC.encodeToString(hmac(
                signingCredential.secret(),
                canonical(unsigned, bodyHash)));
        return new SignedAttempt(
                id, operation, timestamp, nonce, bodyHash, signature);
    }

    static boolean keyPermitted(Credential record, long now) {
        // ACTIVE and RETIRING may verify within validity window.
        // ISSUED and REVOKED must not verify.
        return (record.status() == Status.ACTIVE
                    || record.status() == Status.RETIRING)
                && record.notBefore() <= now
                && now < record.verifyUntil();
    }

    static Verdict verify(
            SignedAttempt received, Registry registry,
            Clock serverClock, DemoNonceStore store)
            throws GeneralSecurityException {
        try {
            validate(received);
            KeyRef id = received.credential();

            // Initial IDs are untrusted lookup hints only.
            Credential record = registry.lookup(id);
            if (record == null) {
                return Verdict.INVALID_CREDENTIAL;
            }
            long now = Instant.now(serverClock).getEpochSecond();
            if (!keyPermitted(record, now)) {
                return Verdict.INVALID_CREDENTIAL;
            }

            long signedAt = Long.parseLong(received.timestamp());
            if (signedAt < Math.subtractExact(now, PAST)
                    || signedAt > Math.addExact(now, FUTURE)) {
                return Verdict.OUTSIDE_WINDOW;
            }

            byte[] bodyHashBytes = sha256(
                    received.operation().body());
            byte[] declaredBodyHash = strictBase64Url(
                    received.bodyHash(), 43, 32);
            if (!MessageDigest.isEqual(
                    bodyHashBytes, declaredBodyHash)) {
                return Verdict.BAD_MAC;
            }

            byte[] suppliedMac = strictBase64Url(
                    received.signature(), 43, 32);
            byte[] expectedMac = hmac(
                    record.secret(),
                    canonical(
                            received,
                            ENC.encodeToString(bodyHashBytes)));
            if (!MessageDigest.isEqual(expectedMac, suppliedMac)) {
                return Verdict.BAD_MAC;
            }

            // Nonce scoped by principal, stable across rotation.
            if (!store.claim(
                    AUDIENCE, record.principalId(), received.nonce())) {
                return Verdict.REPLAYED;
            }

            // Mock authorization: only permitted to payout merchant-42.
            if (!"/v1/payouts?tenant=merchant-42".equals(
                    received.operation().rawTarget())) {
                return Verdict.FORBIDDEN;
            }
            return Verdict.ACCEPTED;
        } catch (IllegalArgumentException | ArithmeticException ex) {
            return Verdict.INVALID_INPUT;
        }
    }

    static Clock fixed(long seconds) {
        return Clock.fixed(
                Instant.ofEpochSecond(seconds), ZoneOffset.UTC);
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        long t0 = 1_700_000_000L; // Fixture, NOT current time.
        SecureRandom rng = new SecureRandom();
        Registry registry = new Registry();
        DemoNonceStore nonceStore = new DemoNonceStore();

        Credential oldKey = registry.issue(
                rng, AUDIENCE, CLIENT, PRINCIPAL, Status.ACTIVE, t0);
        Credential newKey = registry.issue(
                rng, AUDIENCE, CLIENT, PRINCIPAL, Status.ISSUED, t0);

        Operation op = new Operation(
                "POST", "/v1/payouts?tenant=merchant-42",
                "application/json",
                "{\"amount\":120000,\"currency\":\"VND\"}"
                    .getBytes(StandardCharsets.UTF_8),
                newToken(rng));

        SignedAttempt beforeCutover = sign(
                oldKey, op, Long.toString(t0), newToken(rng));
        System.out.println("Old ACTIVE key: "
                + verify(beforeCutover, registry, fixed(t0), nonceStore));

        // New key is provisioned yet not ACTIVATED for verification.
        SignedAttempt notActivated = sign(
                newKey, op, Long.toString(t0), newToken(rng));
        System.out.println("New ISSUED key: "
                + verify(notActivated, registry, fixed(t0), nonceStore));

        registry.activate(newKey.ref());
        registry.retire(oldKey.ref(), t0 + 120L);

        long during = t0 + 30L;
        SignedAttempt oldDuringOverlap = sign(
                oldKey, op, Long.toString(during), newToken(rng));
        SignedAttempt newDuringOverlap = sign(
                newKey, op, Long.toString(during), newToken(rng));

        System.out.println("Old RETIRING during overlap: "
                + verify(oldDuringOverlap, registry,
                        fixed(during), nonceStore));
        System.out.println("New ACTIVE during overlap: "
                + verify(newDuringOverlap, registry,
                        fixed(during), nonceStore));

        // Swapping keyId while keeping old MAC: verifier fetches new secret,
        // canonical also changed -> BAD_MAC.
        SignedAttempt keyIdSwapped = new SignedAttempt(
                newKey.ref(), op, oldDuringOverlap.timestamp(),
                oldDuringOverlap.nonce(),
                oldDuringOverlap.bodyHash(),
                oldDuringOverlap.signature());
        System.out.println("Swapped keyId with old MAC: "
                + verify(keyIdSwapped, registry,
                        fixed(during), nonceStore));

        // Negative test: attempt reusing nonce already claimed under ANOTHER KEY
        // of the SAME principal, yet with a newly computed valid MAC.
        SignedAttempt sameNonceDifferentKey = sign(
                newKey, op, Long.toString(during),
                oldDuringOverlap.nonce());
        System.out.println("Nonce replay across key IDs: "
                + verify(sameNonceDifferentKey, registry,
                        fixed(during), nonceStore));

        long cutoff = t0 + 120L; // verifyUntil EXCLUSIVE.
        SignedAttempt oldAfterCutoff = sign(
                oldKey, op, Long.toString(cutoff), newToken(rng));
        System.out.println("Old at expiry boundary: "
                + verify(oldAfterCutoff, registry,
                        fixed(cutoff), nonceStore));

        SignedAttempt newAfterCutoff = sign(
                newKey, op, Long.toString(cutoff), newToken(rng));
        System.out.println("New after cutover: "
                + verify(newAfterCutoff, registry,
                        fixed(cutoff), nonceStore));

        registry.revoke(oldKey.ref());
        SignedAttempt oldAfterRevoke = sign(
                oldKey, op, Long.toString(cutoff + 1L), newToken(rng));
        System.out.println("Old REVOKED key: "
                + verify(oldAfterRevoke, registry,
                        fixed(cutoff + 1L), nonceStore));

        // Simulate emergency revocation of the new key too.
        registry.revoke(newKey.ref());
        SignedAttempt newAfterRevoke = sign(
                newKey, op, Long.toString(cutoff + 1L), newToken(rng));
        System.out.println("Emergency revoke new key: "
                + verify(newAfterRevoke, registry,
                        fixed(cutoff + 1L), nonceStore));

        System.out.println("Logical operation key preserved: "
                + op.idempotencyKey().equals(
                        oldDuringOverlap.operation().idempotencyKey()));
    }
}
```

Expected output (key IDs and nonces are randomly generated):

```text
Old ACTIVE key: ACCEPTED
New ISSUED key: INVALID_CREDENTIAL
Old RETIRING during overlap: ACCEPTED
New ACTIVE during overlap: ACCEPTED
Swapped keyId with old MAC: BAD_MAC
Nonce replay across key IDs: REPLAYED
Old at expiry boundary: INVALID_CREDENTIAL
New after cutover: ACCEPTED
Old REVOKED key: INVALID_CREDENTIAL
Emergency revoke new key: INVALID_CREDENTIAL
Logical operation key preserved: true
```

### 8.2. Analysis of What the Demo Accurately Illustrates

**Changing the key ID must change the MAC.** The 12-line canonical text contains `keyId` and client ID. Once the client selects `K_new`, the signature must be computed from **`K_new`'s corresponding raw secret** along with fresh timestamp, nonce, and actual request bytes. Merely changing the ID name in the header while keeping the old MAC is not rotation.

**Registry status overrides mathematical MAC validity.** When `ISSUED`, `REVOKED`, or outside `notBefore <= now < verifyUntil`, the verifier rejects even though the `sign` helper can still compute the MAC using the secret. This intentionally verifies that **credential status** is independent of MAC correctness.

**Nonce scope stays stable across key IDs.** The test intentionally signs with `K_new` while reusing the nonce claimed under `K_old`: the new signature validates, yet the nonce store recognizes `(audience, principal, nonce)` already exists. For legitimate retries, the client must generate a fresh nonce.

**`Idempotency-Key` stays constant for the logical operation**, though the demo does not process real payments. An `ACCEPTED` verdict does not mean a payout was committed exactly once; production requires a dedicated idempotency store and transaction.

### 8.3. Intentional Limitations of the Code

`Registry` and `DemoNonceStore` live within **one JVM**. `ConcurrentHashMap` provides atomicity for that map, **not** linearizability across two processes, regions, or datastore replication. The code omits:

- Persistence and secret manager/KMS, provisioning/unwrapping permissions, and key auditing.
- Registry revisions, real-time revocation propagation, cache invalidation, and failover.
- Nonce expiry, atomic claims in a shared store, or handling lost nonce state.
- A real HTTP parser handling duplicate `Authorization`/`Idempotency-Key`/`Content-Type`, `Content-Encoding`, body streaming, raw URI/query normalization, and proxies.
- Rate limiting, `Idempotency-Key` result storage, dynamic authorization scopes, or payment transactions.
- Workload-specific clock sync and dynamic signer config rollout.

**Do not use in production.** This example is strictly a baseline for deterministic unit tests using `Clock.fixed`. In real systems, the signer must select **a credential currently authorized to sign** per config and version, never calling `sign` on a `REVOKED` key as the test deliberately does; the verifier must fetch status from a trusted authority.

### 8.4. Distinguishing HMAC Verdicts from HTTP Responses

In the example, `Verdict.INVALID_CREDENTIAL` and `Verdict.BAD_MAC` are printed separately for clarity. Public endpoints may return a generic authentication message per policy to prevent key enumeration, along with a `WWW-Authenticate` challenge if an appropriate HTTP scheme applies.

A request with a valid MAC whose principal lacks permission on the target tenant must be rejected at **authorization**, typically via `403 Forbidden` per API contract. Never treat knowing a `keyId` or raw secret as sufficient permission on every resource.

## 9. Rotation, Timestamp, Nonce, and Idempotent Retries

### 9.1. Old Request Signatures Are Not Exempt from Key Status Checks

If a request was signed with `K_old`:

```text
Key ID        = K_old
Timestamp     = T1
Nonce         = N1
Signature     = HMAC(S_old, canonical(..., K_old, T1, N1))
```

a verifier seeing `K_old` as `REVOKED` must **reject** even if it could validate the MAC mathematically. If a request was signed while the key was `ACTIVE` yet arrives **after revocation**, it is normally still **rejected**: policy at verification time is authoritative.

**Never** use client-signed `X-Timestamp` to "turn back policy time" and treat `K_old` as `ACTIVE`, because anyone holding the old secret can sign any timestamp inside the acceptance window. For compromise incidents, the goal is cutting off the old secret's access **as soon as revocation takes effect**.

### 9.2. The Nonce Store Must Catch Replays Across Key Rotation

The same client principal has `K_old` and `K_new`. If the replay key is constructed as:

```text
WRONG: replayKey = (keyId, nonce)
BETTER: replayKey = (audience, authenticatedPrincipal, nonce)
```

changing the key ID puts the nonce into a fresh namespace and bypasses prior reservation. When the protocol requires uniqueness per **stable principal**, use `(audience, authenticatedPrincipal, nonce)` and enforce it **after HMAC verification**, since `clientId`/`keyId` are unauthenticated before then.

Illustrative window:

```text
now - P <= signedTimestamp <= now + F
P = 300s (past)
F = 60s  (future)
```

Rearranging:

```text
t - F <= serverNow <= t + P
```

A nonce claimed at the earliest instant `t-F` can still be replayed up until `t+P`. Thus, **TTL from claim time** must account for both sides:

```text
minimumHorizon = P + F = 360s
suggestedTTL    = P + F + safetyMargin = 370s (e.g. +10s)
```

Never set TTL to `P=300s` when `F>0`. Yet **even the right TTL fails to protect** if a Redis primary failover loses acknowledged nonces, or if each region uses an isolated store. The claim operation must be **atomic and consistent per the threat model**.

### 9.3. Client Retries During Rotation

A logical payout operation carries `Idempotency-Key` `OP`:

```text
Attempt A: K_old, OP, timestamp=T1, nonce=N1, MAC_old
Attempt B: K_new, OP, timestamp=T2, nonce=N2, MAC_new
```

If attempt A's response is lost **after the server committed**, attempt B can pass HMAC/nonce because it uses a new MAC and new nonce. To avoid creating two payouts:

- **`Idempotency-Key` stays unchanged** for the same logical operation.
- **The operation fingerprint is stable** (audience, principal, method, effective URI/tenant, body hash, semantic headers), excluding `keyId`/nonce/timestamp because those vary per signed attempt.
- The idempotency store is scoped by **(audience, authenticatedPrincipal, Idempotency-Key)** or an equivalent published namespace; never solely by key ID.
- Reservation and outcome must be **atomic/durable with the business effect**; use transactions/unique constraints, state machines/reconciliation, and downstream idempotency as needed.
- Every attempt must still pass HMAC, key status, replay, and authorization checks **before** returning sensitive stored results.

**Never** use the nonce as the `Idempotency-Key`: nonces must be fresh per signed attempt, whereas `Idempotency-Key` must remain constant across retries. **Never auto-retry `POST`** unless the API supports idempotency or outcome discovery is unambiguous.

### 9.4. Why Never Resend the Old `Authorization` Header?

When a client waits through backoff, `Retry-After`, or cutover:

```text
Attempt #1 at T1: Authorization keyId=K_old, timestamp=T1, nonce=N1, MAC1
wait(backoff)
Attempt #2 at T2: Authorization keyId=K_new, timestamp=T2, nonce=N2, MAC2
```

A valid retry must:

1. Select a credential currently authorized to **sign** from trusted config/registry.
2. Preserve the payload and operation key of the same logical operation (if retryable).
3. Read the timestamp **after waiting** through backoff, avoiding pre-signing stale timestamps.
4. Generate a **fresh 16-byte CSPRNG nonce** for this attempt.
5. Build canonical bytes from the **exact method/raw URI/headers/body bytes** actually sent.
6. Compute the MAC with the **selected key ID's secret** and emit a new `Authorization` header.
7. Respect quotas, max attempts, deadlines, and `Retry-After`; never transmit secrets to unknown audiences/hosts.

If an HTTP proxy auto-retries **the exact pre-signed request** after the nonce was already claimed, the verifier rejects it as a replay. Retries must coordinate with the signer; never disable nonce checks to accommodate retries.

### 9.5. Key Rotation Does Not Change Authorization

A client holding `S_new` could still sign requests for another tenant:

```http
POST /v1/payouts?tenant=merchant-99 HTTP/1.1
Authorization: HMAC-SHA256 clientId="payout-worker-prod", keyId="<K_new>", timestamp="<fresh>", nonce="<new>", signature="<valid-mac>"
```

For a principal scoped solely to `merchant-42`, HMAC and nonce may pass while authorization must deny. Rotation **never grants extra permissions**, and verifying a new key must never bind to a different principal merely because key ID names look similar.

## 10. Gateways, Proxies, and Multi-Node Rollout During Rotation

### 10.1. Why Can Rotating Keys Expose Pre-Existing Canonicalization Bugs?

Suppose a legacy setup accepted `K_old` at the gateway, yet after rotation `K_new` is verified at the backend. A request passes through:

```text
Client: POST /public/v1/payouts?tenant=merchant-42, body bytes B1
Gateway: rewrites to /internal/v1/payouts?tenant=merchant-42
Backend: hashes body B2 after JSON transformation
```

If the signer computes the MAC over `/public/...` and `B1` while the backend computes over `/internal/...` and `B2`, the MAC cannot match, **regardless of whether `K_new`'s raw secret is right**.

Never fix this by "dropping URI/body from canonical if `K_new` fails." Instead:

- Choose the exact **HMAC verification point** (gateway before rewrites, or backend with preserved original raw signed request via trusted metadata).
- Keep the **canonical contract version** identical across `K_old`/`K_new` during rollover unless intentionally upgrading versions.
- If a protocol upgrade is needed, run a separate migration with version pinning/test vectors rather than silently changing body/query handling.
- Strip untrusted client-supplied principal/role headers before the gateway attaches authenticated principal context.
- Test through the full production ingress path (HTTP/1.1, HTTP/2, reverse proxies, compression, header normalization), not just internal service calls.

### 10.2. `Authorization` Header and Key ID Must Be Consistent

In this lesson's custom scheme, `keyId` lives inside `Authorization`. Gateways may automatically strip or overwrite `Authorization` when another auth plugin (like Bearer) is active. The backend can verify HMACs only if scheme, key ID, timestamp, nonce, MAC, and signed request bytes are preserved intact.

Conditions that must be rejected:

- Two `Authorization` field lines or duplicate `keyId` / `KEYID` auth-params.
- Missing/empty/oversized/malformed key ID failing grammar.
- Gateway picks the first key ID while the backend picks the last.
- External `X-Original-URI` supplied to bypass raw-target binding.
- Changing `keyId=K_old` to `K_new` while retaining `signature=MAC_old`.
- A plugin ignoring `K_old`'s status because "the MAC still matches."
- Gateway accepts a revoked old key while the backend rejects due to stale cache divergence.

Specifically, **key ID values are case-sensitive** per the contract; HTTP field names and auth scheme names have their own case-insensitivity rules. Never lowercase key ID values before lookup/canonicalization.

### 10.3. Multi-Node Rotation Must Test Negative Paths Too

```mermaid
flowchart TD
    C["Client signer uses K_new"] --> LB["Load balancer"]
    LB --> A["Verifier A - registry revision 52"]
    LB --> B["Verifier B - registry revision 51 (stale)"]
    A --> OK["K_new ACTIVE: verify OK"]
    B --> FAIL["K_new UNKNOWN: authentication reject"]
    R["Credential authority"] -->|"Activate + distribute revision 52"| A
    R -. "not yet updated" .-> B
```

This is a **partial-401 traffic** failure mode. Worse, after revocation, verifier B with a stale registry **accepts compromised `K_old`**.

Before cutover, verify:

- All ingress/verifier instances run an up-to-date policy revision containing `K_new`.
- Version/canonical rules are pinned identically.
- `K_new` verifies in every region using valid test credentials/permissions.
- `K_old` is uniformly rejected after cutover/revocation.
- No emergency fallback exists to accept `K_old` when `K_new` lookup fails.

## 11. Operations, Metrics, Runbooks, and Rollback

### 11.1. Useful Metrics and Observability Limits

| Signal | Meaning |
| --- | --- |
| `hmac_verify_success_total` by key status / cohort | Tracks client migration from `K_old` to `K_new`; avoid high cardinality. |
| `hmac_verify_failure_total` by internal category | Separates `unknown-key`, `revoked`, `bad-mac`, `expired-timestamp`, and `replay`. |
| `credential_last_use_at` | Detects clients still signing with the old key near deadline. |
| `credential_policy_revision` per verifier instance | Detects drift across nodes and regions. |
| `credential_revocation_propagation_seconds` | Measures lag from authoritative revoke to verifier enforcement. |
| `secret_manager_lookup_errors_total` | Tracks failures fetching exact secret references. |
| `hmac_nonce_replay_rejected_total` | Detects SDKs retrying identical attempts or replay attacks. |
| `hmac_idempotency_conflict_total` | Distinguishes business duplicates from MAC/replay failures. |
| `clock_offset_seconds` | Detects clock skew impacting `notBefore`/`verifyUntil`. |

Never log raw shared secrets, full `Authorization` headers, HMAC key bytes, or sensitive bodies. Key ID is metadata, yet it can disclose customer/credential structure and explode label cardinality if placed verbatim in metrics. Use cohorts/hashed identifiers and access-controlled logs.

### 11.2. When MAC Failures Spike Right After Enabling `K_new`

Diagnose in order:

1. **Credential issuance:** does the client hold the exact `keyId + raw secret` pair? Did Base64 text get confused with raw bytes?
2. **Authority status:** is `K_new` `ACTIVE` with matching audience/`clientId`/algorithm and validity window?
3. **Rollout:** have all verifiers/regions loaded the new registry revision?
4. **Canonical bytes:** do method, raw path/query, `Content-Type`, body digest, timestamp, nonce, and `Idempotency-Key` match the client byte-for-byte?
5. **Encoding:** raw 32-byte HMAC-SHA256 MAC, 43-char unpadded Base64URL, strict decoding.
6. **Gateway:** did anything strip `Authorization`, rewrite URIs, duplicate headers, or transform bodies?
7. **Clock/replay:** is the timestamp within window? Was the nonce retried/reused?
8. **Authorization/business:** did MAC pass while tenant/scope is unauthorized or `Idempotency-Key` fingerprint conflicted?

**Never** try all secrets, disable HMAC, or infinitely widen timestamp windows to mask errors. If rollout fails and `K_old` **has not been revoked or suspected of compromise**, roll the signer back within the deadline per runbook; if `K_old` is already revoked, **never roll back to `K_old`**.

### 11.3. Example Planned Rotation Runbook

```text
RUNBOOK credential-rotation-v1 (planned)

PRECONDITIONS
- Owner, change ticket, UTC cutoff, targets, and rollback policy defined.
- K_old not suspected of compromise.
- All signers/verifiers and trust boundaries inventoried.
- Nonce store, time sync, and registry consistency healthy.

ISSUE
- Generate K_new and independent new secret.
- Registry ISSUED; secret manager stores encrypted/protected material.
- Verify identity, algorithm, canonical version, and permissions.

PREPARE VERIFIERS
- Deploy/verify K_new in canary and all regions.
- Activate ONLY when authority approves; verify status revisions.

CUTOVER
- Switch signers to K_new (new signed attempts).
- Set K_old RETIRING with explicit verifyUntil.
- Monitor MAC errors, retries, nonces, Idempotency-Key, authz.

DRAIN
- Track K_old last-use until deadline.
- Notify/migrate lagging clients; never open infinite overlap.

REVOKE
- Mark K_old REVOKED in authoritative registry.
- Invalidate stale caches; run negative tests at all ingresses.

CLOSE
- Revoke old secret distribution, audit, document lessons learned.
- Never print key material in tickets or logs.
```

### 11.4. Condensed Emergency Runbook

```text
SUSPECTED_SECRET_COMPROMISE
- Determine affected credential/identity scope.
- Contain and revoke old key per incident policy.
- Do NOT keep K_old RETIRING for slow SDK migrations.
- Issue K_new/S_new over a clean channel; review principal and scopes.
- Restrict business routes if replay/authz cannot yet be assured.
- Investigate forged requests, third-party activity, and side effects.
- Verify revoked key is rejected across all verifiers/regions.
- Purge exposed copies; patch leak path in provisioning/logging.
```

When signs point to compromise of **the entire client workload or secret manager** rather than a single secret, isolate and clean trust anchors before issuing new keys. Deploying `K_new` onto an actively compromised host risks immediate leakage of the new key.

## 12. Credential Rotation Test Matrix

Define explicit instants for deterministic tests:

```text
T0 = 1_700_000_000 (Unix epoch seconds, fixture)
T_activateNew = T0
T_retireOld   = T0 + 30
T_verifyUntil = T0 + 120 (exclusive)
Freshness: P=300s, F=60s, inclusive boundaries
Nonce TTL: at least 370s in example (10s margin)
```

| Test | Condition | Expected Outcome |
| --- | --- | --- |
| `K_old` `ACTIVE` before rotation | Valid MAC, fresh timestamp/nonce | `ACCEPTED` if authorized. |
| `K_new` `ISSUED`, not `ACTIVE` | MAC mathematically valid | **`INVALID_CREDENTIAL`**. |
| `K_new` `ACTIVE` | MAC with `S_new`, canonical has new `keyId` | `ACCEPTED`. |
| `K_old` `RETIRING` before `verifyUntil` | Un-migrated client signs `K_old`, valid MAC | `ACCEPTED` during overlap if policy allows. |
| `K_old` at `verifyUntil - 1` | Valid MAC/timestamp/nonce | May be `ACCEPTED`. |
| `K_old` at exact `verifyUntil` | Exclusive boundary | **`INVALID_CREDENTIAL`**. |
| `K_old` past `verifyUntil` | Valid MAC despite fresh timestamp | **`INVALID_CREDENTIAL`**. |
| `K_old` `REVOKED` before deadline | Compromise / emergency revocation | **`INVALID_CREDENTIAL`**, never wait for deadline. |
| `K_new` `REVOKED` | Valid MAC with `S_new` | Reject credential; no fallback. |
| Swap `keyId` `K_old → K_new` post-sign | Keep old MAC | **`BAD_MAC`** or invalid credential, never accept. |
| Swap `clientId` or `audience` post-sign | Keep old MAC | Reject, no cross-client/service use. |
| Two clients share same `keyId` text | Different secrets, audiences/clients | Exact composite lookup succeeds without mix-up. |
| Two IDs share same secret in buggy fixture | Swap ID while keeping MAC | MAC fails because `keyId` is signed. |
| Old secret with new `keyId` | Raw secret/key ID mismatch | `BAD_MAC`, never fall back. |
| Base64 secret used as raw bytes | Signer/verifier key bytes differ | `BAD_MAC`, never arbitrarily "normalize." |
| Both keys valid concurrently | Two requests with distinct nonces | Both may be `ACCEPTED` under same principal policy. |
| Reuse same nonce on `K_new` | `N` already claimed under `K_old` | **`REPLAYED`**, scoped by principal. |
| Exact signed attempt replay | Same `K_old`/`T`/`N`/MAC | `REPLAYED` or credential reject if revoked. |
| Stale past timestamp | `t < now-P` | `OUTSIDE_WINDOW`. |
| Future timestamp | `t > now+F` | `OUTSIDE_WINDOW`. |
| Clock drift across nodes | One node near boundary | Detect inconsistency, fix time sync, never blindly widen window. |
| Stale key status in one region | `K_old` revoked at authority | Stale region **must not accept** per security policy. |
| Registry unavailable | Cannot verify status | Fail closed for keys needing authoritative check. |
| Nonce store unavailable | Cannot claim atomically | Fail closed, never drop anti-replay. |
| Nonce store failover loses state | Same request still inside window | Detect replay gap, block/isolate per DR plan. |
| Client retry after lost response | New `K_new`/`T2`/`N2`/`MAC2`, same operation key | Authn may pass; business effect not duplicated. |
| Changed fingerprint, old `Idempotency-Key` | Different amount/tenant | Conflict, never issue new payout as retry. |
| Client targets unauthorized tenant | Valid new MAC | **403/authz reject**, never widen scope. |
| Gateway alters raw URI | Signer/verifier see different targets | `BAD_MAC` or contract reject. |
| Gateway alters body bytes | Exact SHA-256 differs | `BAD_MAC`/body mismatch. |
| Gateway strips `Authorization` | Missing `keyId`/signature | Reject or handle via trusted delegation protocol. |
| Duplicate `keyId` param | `keyId=old` and `KEYID=new` | Reject before key lookup. |
| Duplicate `Authorization` field | Two field lines | Reject, never pick first/last. |
| Primary/region split-brain | Inconsistent revocation | Fault injection exposes gap; requires authority/consistency. |
| Backup restore after revocation | Old backup claims `ACTIVE` | Never resurrect `REVOKED` `K_old`. |
| Emergency rotation | `S_old` suspected leaked | Revoke exact scope, independent `K_new`, incident review. |

### 12.1. HMAC Test Vectors for Post-Rotation Signer/Verifier Checks

Alongside integration tests, a cross-language test vector suite with **dummy secrets** should include:

- Test audience, `clientId`, principal, and `keyId`s `K_old`/`K_new` with **two independent raw secrets**.
- Method/raw request-target, `Content-Type`, and exact body bytes.
- Raw 32-byte body SHA-256 and unpadded Base64URL.
- `Idempotency-Key`, timestamp, nonce, and **12-line UTF-8** canonical request, LF with no trailing LF.
- Raw 32-byte HMAC-SHA256 MAC and 43-char Base64URL signature for each key.
- State/deadline at verification time; expected verdicts for `ACTIVE`, `ISSUED`, `RETIRING`, and `REVOKED`.
- Negative cases: post-sign `keyId` swap, wrong audience/client, truncation, padding, duplicate `Authorization`/headers, nonce replay, tenant denial.

Never publish production secrets or real monetary payloads in test vectors. Mismatched MACs signal a byte/canonical/key-selection bug to debug, **never** a reason to blindly try all key IDs.

## 13. Guided Hands-On Exercise

Design an experimental API `POST /v1/payouts?tenant={tenantId}` using HMAC-SHA256 and execute one planned rotation followed by one emergency rotation.

1. **Define the credential record:** `audience`, `clientId`, `keyId`, `principalId`, `secretRef`, `algorithm`, `canonicalVersion`, `status`, `notBefore`, `verifyUntil`, `policyRevision`, `scopes`.
2. **Generate provisioning key pair (not asymmetric keys):** generate an independent 16-byte opaque `keyId` and 32-byte raw shared secret using `SecureRandom`. Never derive raw secret from `keyId`.
3. **Initialize registry:** `K_old` `ACTIVE`, `K_new` `ISSUED`; two independent secrets, each with its own status and permissions.
4. **Write Java signer:** construct the 12-line `credential-rotation-v1` canonical request, hash exact body bytes with SHA-256, compute MAC via `Mac.getInstance("HmacSHA256")`, and encode raw MAC as unpadded Base64URL.
5. **Write verifier:** parse exactly one `Authorization` header, strict-decode signature and body hash, look up `(audience, clientId, keyId)`, enforce current status/deadlines, and compare MAC via `MessageDigest.isEqual`.
6. **Activate `K_new`:** propagate `K_new` to all verifiers before switching client signers; canary test across all regions/ingresses.
7. **Switch signer:** new signed attempts select `K_new`; `K_old` enters `RETIRING` until an explicit deadline. Every request still requires a fresh timestamp/nonce.
8. **Test ID binding:** modify `keyId` after signing while keeping the old MAC; verify rejection. Create a fixture with two IDs sharing a secret to catch missing `keyId` in canonical bytes.
9. **Test boundaries:** using `Clock.fixed`, accept `K_old` at `verifyUntil - 1` and reject exactly at `verifyUntil`.
10. **Test emergency revocation:** transition `K_old` to `REVOKED` before deadline and prove a valid HMAC computed with `S_old` is still rejected.
11. **Add shared nonce store:** atomic claim scoped by `(audience, authenticatedPrincipal, nonce)`; TTL covering `past+future+margin`, rejecting replays across `K_old`/`K_new`.
12. **Add business idempotency:** retry `POST` after a lost response preserving `Idempotency-Key` and operation fingerprint even though `keyId`/nonce/MAC changed; never create two payouts.
13. **Test proxies:** API gateway stripping/rewriting `Authorization`, raw URI, query, and body; ensure the verifier operates at the right trust boundary.
14. **Test multi-node:** inject a stale registry revision on one node, simulate primary failover, and verify revoked `K_old` cannot slip through.
15. **Draft runbook:** owner, approval, UTC cutover, rollback predicate, canary, deadline, metrics, negative tests, and secret cleanup.
16. **Compromise drill:** simulate suspected exposure of `K_new`'s raw secret in a lab environment; revoke and issue an independent key over a clean channel without reusing `S_new`.

**Self-assessment questions:**

- Why is changing `keyId` while keeping the same raw secret not a real key rotation?
- Why must verifiers know about `K_new` **before** client signers switch to `K_new`?
- How does `RETIRING` differ from `REVOKED`? When must overlap be skipped?
- If a request is signed with `K_old` right before `verifyUntil` yet arrives after it, why is a valid timestamp still insufficient?
- Why shouldn't you try every `ACTIVE` secret until a MAC matches?
- What can happen if verifier region A revoked `K_old` while region B reads a stale registry cache?
- Why must `keyId` be included in the canonical request even when key IDs normally have distinct secrets?
- Must the nonce be fresh when retrying from `K_old` to `K_new`? Should `Idempotency-Key` change?
- Why must nonce TTL account for the future side of the timestamp window too?
- If `K_old`'s secret leaks and an attacker can forge new MACs, does successfully decrypting a backup make `K_old` safe again?
- Does a valid new MAC automatically grant a client permissions on an unauthorized tenant?
- Why is rolling the signer back to a `REVOKED` key never a valid availability recovery?

## 14. References and Conclusion

### 14.1. References

- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication:** foundation for computing HMAC with a shared secret.
- **RFC 4231 — Identifiers and Test Vectors for HMAC-SHA Algorithms:** HMAC-SHA256 test vectors to verify raw MAC output.
- **RFC 4648 — The Base16, Base32, and Base64 Data Encodings:** Base64URL is an encoding, not a secret-protection mechanism.
- **RFC 9110 — HTTP Semantics:** HTTP methods, `Authorization` field, authentication/authorization, and response semantics.
- **RFC 9421 — HTTP Message Signatures:** example of a standardized protocol distinct from custom `credential-rotation-v1`; do not assume compatibility.
- **NIST SP 800-57 Part 1 — Recommendation for Key Management:** key lifecycle, usage classification, key protection, rotation, and revocation.
- **OWASP Secrets Management Cheat Sheet:** secret governance, distribution, rotation, revocation, and auditing.
- **Java SE 17 API — `java.security.SecureRandom`, `javax.crypto.Mac`, `javax.crypto.spec.SecretKeySpec`, `java.security.MessageDigest`, `java.time.Clock`, `java.util.Base64`:** secret generation, HMAC, MAC comparison, and deterministic test clocks.
- **Documentation for your secret manager/KMS, API gateway, credential registry, and idempotency store:** verify actual revocation SLAs, cache invalidation, overlap, failover, and deployment semantics.

### 14.2. Conclusion

**Credential rotation** means replacing **the raw shared secret and credential state** under controlled governance, not merely renaming `keyId`. For planned rotation, **issue and provision an independent new key**, prepare verifiers across all nodes/regions, **activate `K_new`**, migrate clients to sign with `K_new`, place `K_old` in `RETIRING` for a finite overlap, and **revoke** at the deadline. When secret exposure is suspected, **revoke and execute emergency incident response**, never keeping an old key active solely to avoid downtime.

A secure HMAC request authentication system must **sign `keyId` alongside method/URI/headers/body**, check authoritative status at verification time, prevent replay via timestamp/nonce with a sufficiently consistent store, preserve business `Idempotency-Key` across retries, and enforce authorization by principal/tenant/resource. Only with explicit rollouts, negative tests, rollback policies, and observability does rotation both lower exposure risk and safeguard the integrity of HTTP requests and business effects.
