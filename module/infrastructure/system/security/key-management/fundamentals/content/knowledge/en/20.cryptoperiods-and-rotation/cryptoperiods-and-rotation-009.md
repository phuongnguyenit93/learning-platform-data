# Gradual Rotation: Rotating Cryptographic Keys in Phases Without Service Disruption or Data Loss

> **Chapter:** Cryptoperiods and rotation  
> **Lesson:** Gradual rotation  
> **Module:** `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` — exploring the cryptographic key lifecycle from generation, distribution, storage, usage, and rotation to revocation and destruction; connecting symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, IAM, and auditing to design secure key-protection systems.

## 1. Scenario: A Midnight Key Change Breaks Millions of Tokens and Objects

Suppose a payment system uses:

- Private key `sign-v3` inside an HSM to sign access tokens and events.
- Public key `sign-v3` fetched by verifiers via JWKS with caching.
- KEK `kek-v5` in KMS wrapping millions of DEKs for object storage.
- Service replicas across multiple availability zones and geographic regions.
- Object versions, backups, slow background jobs, and tokens with varying lifetimes.

At 00:00, an operator switches the `sign-current` alias to `sign-v4` and immediately disables `sign-v3`. Consequences:

1. Some verifiers have not yet refreshed public key `sign-v4`, so new tokens are rejected.
2. Existing tokens signed with `sign-v3` are still unexpired, but get rejected if verifiers stop trusting the old key.
3. Workers in another region still hold a stale alias cache and produce signatures with version v3.
4. Object data encrypted under DEKs wrapped by `kek-v5` can become undecryptable if the old KEK is improperly disabled or deleted.
5. The system lacks telemetry proving how many consumers have transitioned to the new version.

The fault here does not lie in RSA, Ed25519, or AES, but in **the absence of a state-transition and compatibility plan**.

**Gradual rotation** is a strategy that rotates cryptographic keys in controlled phases: preparing the new key, distributing required trust information, permitting *reads/verification* with both old and new keys during a transition window, switching *new cryptographic protection* to the new key, migrating legacy data/dependencies as needed, and finally retiring and revoking/destroying the old key once all gates pass.

> **Principle:** *New writes/signatures use the new key; old ciphertext/signatures may require the old key for a bounded, explicitly governed period.* This is a common transition pattern, not a blanket rule applied identically to every key type or when the old key has already been compromised.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **cryptoperiod**, rotation, rekey, rewrap, re-encrypt, certificate renewal, alias cutover, revocation, and destruction.
2. Design gradual rotation following **prepare → publish trust → new-use cutover → overlap → migrate → retire**.
3. Understand **originator-usage period** and **recipient-usage period** along with constraints by key purpose.
4. Rotate signing keys, HMAC secrets, KEKs/DEKs, TLS/mTLS keys, API credentials, and KMS/HSM key versions.
5. Design **dual-verify/dual-decrypt** without introducing downgrade paths, key confusion, or indiscriminate key brute-forcing.
6. Manage caches, retries, multi-service/multi-region rollouts, asynchronous events, and rollbacks.
7. Recognize when **emergency rotation** is required instead of extending overlap for a leaked key.
8. Read a Java 17 example modeling principled **Ed25519 gradual rotation**.
9. Design audits, metrics, key inventories, negative tests, and deletion gates.
10. Author rollout/rollback runbooks for cryptographic systems without losing historical decryption/verification capability.

---

## 2. What Problem Does Gradual Rotation Actually Solve?

### 2.1. Instant Switch vs. Phased Rotation

**Hard cutover:**

```text
T0: all producers use K_old
T1: all producers and consumers must use K_new
T1: K_old is immediately removed
```

This may work in small scopes with tight synchronization and zero old data dependencies. However, it routinely causes failures in multi-version environments with caches, long-lived stored data, or replication lag.

**Gradual rotation:**

```text
T0: Producer=K_old      Consumer trust/read={K_old}
T1: Prepare K_new       Consumer trust/read={K_old,K_new} where appropriate
T2: Producer=K_new      Consumer trust/read={K_old,K_new}
T3: Migrate old dependencies, wait out TTL/cryptoperiod
T4: Producer=K_new      Consumer trust/read={K_new}
T5: K_old is retired/revoked/destroyed per policy and dependencies
```

**Two independent actions:** switching where **new data/signatures are produced** and stopping **processing of old data/signatures**. Gradual rotation deliberately decouples them.

### 2.2. Why Is an Overlap Window Needed?

- Verifiers cache JWKS/certificates/public keys.
- Unexpired tokens, cookies, and messages signed with the old key are still in flight.
- Jobs or message queues experience delayed delivery.
- Object versions and backups contain ciphertexts under the old key.
- Rolling/canary deployments mean multiple application versions run simultaneously.
- KMS/HSM key states and grants experience provider propagation delays.
- Clients are offline or mobile apps have not yet upgraded.

**Overlap is a compatibility mechanism**, not a justification for retaining old keys indefinitely.

### 2.3. Benefits and Costs

| Benefits | Costs/Risks |
|---|---|
| Reduces downtime and verification/decryption errors. | Multiple key versions temporarily remain usable. |
| Enables canarying and measurement before full cutover. | Increases complexity of key metadata, cache, and metrics management. |
| Supports batch migration of millions of objects. | Requires protecting old KEK/decrypt paths safely over a longer span. |
| Provides a rollback option for configuration mistakes. | Rollback may be unsafe if the old key was leaked/revoked. |
| Keeps historical signatures/data valid. | Must restrict old-key usage to exact purpose, blocking arbitrary new creation. |

### 2.4. "Gradual" Is Not Always the Best Choice

When a signing key or KEK **has already been compromised**, insisting on dual-signing or continuing to accept new tokens under the old key for too long prolongs the attack.

In such cases, **emergency containment** is needed: stop creating new data under the old key, revoke compromised grants/credentials, revoke trust proportional to impact, rotate rapidly, invalidate sessions, and re-encrypt as necessary. Support for historical data must be strictly scoped and explicitly approved.

---

## 3. Cryptoperiod and Key Lifecycle: Two Distinct Usage Intervals

### 3.1. What Is a Cryptoperiod?

A **cryptoperiod** is the time span during which a key is permitted for specific cryptographic purposes under policy. It depends on key type, algorithm, data value, usage volume, storage mechanism, compromise likelihood, regulations, and threat model.

**There is no universal "every key must rotate every 90 days" mandate.** Concrete durations must be derived from cryptographic policy, risk, provider constraints, and industry requirements.

### 3.2. Originator-Usage and Recipient-Usage Periods

Distinguish between:

- **Originator-usage period:** time during which a key may **create new protection**, e.g., Encrypt, Sign, MAC generate.
- **Recipient-usage period:** time during which a key may **process already protected data**, e.g., Decrypt or Verify historical signatures.

Example:

```text
K_old:
  Sign new message:          allowed until 2026-12-01
  Verify historical message: allowed until 2026-12-03 (tokens expire)
```

For stored ciphertexts:

```text
KEK_old:
  Wrap new DEKs:        stops at cutover
  Unwrap historic DEKs: continues until safe migration/deletion gate
```

**Never equate** the recipient-usage period with "the key is permanently safe." If compromise occurs, incident policy may narrow or terminate historical usage as well.

### 3.3. Conceptual State Machine

```mermaid
flowchart TD
    A["GENERATED"] --> B["PREPARED"]
    B --> C["PUBLISHED_FOR_VERIFY / STAGED"]
    C --> D["ACTIVE_FOR_NEW_USE"]
    D --> E["OLD_KEY_VERIFY_OR_DECRYPT_ONLY"]
    E --> F["RETIRED / ARCHIVED"]
    F --> G["DESTROY_ELIGIBLE"]
    G --> H["DESTROYED"]
    B --> R["CANCELLED / CLEANUP"]
    C --> R
    D --> S["SUSPENDED / COMPROMISED"]
    E --> S
```

These states represent a **management-plane model** and do not necessarily match exact KMS/HSM status names.

### 3.4. Three "Old" Concepts to Separate

| Concept | Example | What must NOT be inferred |
|---|---|---|
| **Key past originator period** | Stops creating new signatures. | Does not mean all old ciphertexts are migrated. |
| **Key retired from active alias** | Alias points to v4. | Does not mean old KMS grants were revoked. |
| **Key destroyed** | Key material is unusable. | Does not mean dependent data was deleted/migrated; may cause data loss. |

### 3.5. Choosing the Overlap Duration

Base the window on:

```text
max relevant token lifetime
+ clock skew allowance
+ verifier/public-key cache freshness
+ deployment propagation allowance
+ queue/retry/backlog window
+ offline consumer requirements
+ incident/data retention constraints
```

These are **factors to evaluate**, not a naive additive formula valid for every system. For long-term encrypted data, recipient usage may span years, or require rewrapping/re-encryption before retirement.

---

## 4. Rotation Matrix by Key Type

| Key/material | Create new under new key | What is old key still used for? | When can it retire? |
|---|---|---|---|
| **Private signing key** | Sign/issue JWS using new key. | Old public key verifies historical tokens/signatures. | When trust obligations end or per retention/compromise policy. |
| **JWT HMAC secret** | Issue new tokens using new secret. | Verify old tokens until expiry if safe. | Once old tokens expire/revoked; HMAC secret must stay confidential. |
| **HSM signing handle** | Update key ID for new Sign calls. | Old HSM key needs no Sign; public verify key retained. | Per audit/signature retention, grants, and key state. |
| **Envelope KEK** | Wrap new DEKs with new KEK. | Unwrap old wrapped DEKs or rewrap. | Once all version/backup dependencies are resolved. |
| **Object-encrypting DEK** | Encrypt new payloads under new DEK. | Decrypt old ciphertexts. | After re-encryption/retention or controlled cryptographic erasure. |
| **TLS server private key/cert** | New handshakes use new certificate/key. | Some clients trust old chain; existing sessions per protocol. | After rollout, trust/cert overlap, and incident policy. |
| **Root/intermediate CA key** | Sign new certificates with new key. | Verify old chains per PKI policy. | Heavily dependent on certificate hierarchy and validity lifetimes. |
| **SSH host key** | Server advertises new key. | Clients still trust old host key during migration if designed. | After `known_hosts`/trust updates, or emergency revocation. |
| **API secret / service token** | Senders use new credential. | Receivers temporarily accept old credential for in-flight requests. | Once consumers switch and old credential is revoked. |
| **KDF master/input key** | Derive new outputs from new master. | Re-derive/decrypt historical data per scheme. | Once all dependencies and recovery paths are handled. |

### 4.1. Consumer Perspective: Producer and Consumer

An application can be both a producer and a consumer:

- JWT producer signs tokens.
- JWT verifier validates tokens.
- Object writer encrypts/commits.
- Object reader decrypts.
- TLS server selects certificate.
- TLS client checks trust anchor.

Therefore cutover must consider **both sides**, not merely swapping configuration on the signing service.

### 4.2. Signing and Encryption Are Not Symmetrical

For digital signatures, the old **public key** usually suffices for historical verification; the old **private key** need not stay active. For symmetric encryption, old DEKs/KEKs or corresponding decrypt capability may still be required to read old data.

That is why **rotation policies must be per key purpose**, rather than having one scheduler rotate every key identically.

---

## 5. Standard Gradual Rotation Architecture: Prepare, Trust, Cutover, Drain, Retire

```mermaid
sequenceDiagram
    participant Owner as Key custodian
    participant KMS as KMS/HSM
    participant Registry as Key inventory/registry
    participant Consumer as Verifier/reader fleet
    participant Producer as Signer/writer fleet
    participant Audit as Audit/SIEM
    Owner->>KMS: Create K_new with approved policy
    KMS-->>Registry: Immutable key ID/version
    Owner->>Registry: Publish trust/metadata for K_new
    Registry-->>Consumer: New verify/decrypt configuration
    Consumer-->>Audit: Readiness/version telemetry
    Owner->>Producer: Cutover new Sign/Encrypt to K_new
    Producer-->>Audit: Active key version and success rates
    Note over Producer,Consumer: K_new for new writes; K_old allowed only for legacy reads/verify
    Owner->>Registry: Rewrap/migrate/drain dependencies
    Registry-->>Audit: Residual old-key dependencies
    Owner->>KMS: Restrict/revoke/retire old use after gates
    KMS-->>Audit: Lifecycle state verified
```

### 5.1. Phase A — Inventory and Design

Before creating a new key:

- Identify the old **immutable key ID/material version** and scope.
- Enumerate producers, consumers, verifiers, regions, and KMS grants.
- Determine cryptoperiods, token TTLs, cached-key TTLs, and backlogs.
- Enumerate wrapped DEKs, object versions, backups, and archive dependencies.
- Define rollback criteria and emergency thresholds.
- Record owner, approver, audit correlation IDs, and change window.

If you do not know where the old key is used, you cannot prove safe retirement.

### 5.2. Phase B — Generate/Prepare the New Key

- Generate the key inside an approved KMS/HSM or CSPRNG per design.
- Select the proper algorithm, key size, export policy, and purpose.
- Establish an immutable key reference; never rely solely on an alias.
- Verify IAM/grants scoped by tenant/environment/operation.
- Attach key owner, creation time, policy version, and rotation reason.
- Test Sign/Verify or Encrypt/Decrypt using **test fixtures**, never arbitrary sensitive production data.
- Ensure KMS/HSM audit logs and approvals carry evidence.

In this phase, **do not cut over producers yet**.

### 5.3. Phase C — Publish Acceptance Before Switching Producers

- For JWT/signatures: publish the **new trusted public key** into JWKS or the trust registry.
- For HMAC: distribute the new verifier secret via secret manager and audit logs—never publish the secret publicly.
- For encrypted objects: ensure readers can select the proper KEK/DEK version from authenticated metadata.
- For TLS: prepare certificate/trust bundle/server configuration and client compatibility.
- Wait for actual readiness and required cache TTLs; never equate a green CI deploy with consumer readiness.

The objective is preventing **new producers from emitting data that consumers cannot yet process**.

### 5.4. Phase D — Cut Over Originator Use

- New Sign/Encrypt/Wrap operations use the new key.
- Restrict the old key to **no new creation** per provider capabilities.
- Maintain the old Verify/Decrypt path for the approved transition window.
- Monitor error rates by key version, client version, and region.
- Audit changes to aliases/grants, active key IDs, and policy versions.

### 5.5. Phase E — Drain and Migrate

- Wait out old token expirations/queue draining within bounded time limits.
- Or rewrap/re-encrypt old data per the dependency inventory.
- Migrate replicas/backups if required by policy.
- Address offline consumers, long-lived sessions, and historical signatures.
- Verify residual old-key usage approaches 0 across **observable scope**.

Do not treat "no Decrypt logs for 24 hours" as proof that no records remain dependent on the old key.

### 5.6. Phase F — Restrict, Retire, and Conditionally Destroy

- Verify migration completion and coverage.
- Revoke **originator operation** rights on the old key.
- Constrain historical Verify/Decrypt per policy.
- Schedule deletion only once dependency gates, retention, legal holds, and DR approvals are met.
- Verify actual provider state and record post-change evidence.

**Retire does not mean Destroy**; an old key may stop creating new data while remaining safely stored to read old records.

---

## 6. Invariants to Maintain Throughout the Rollout

A sound gradual rotation defines testable invariants.

### 6.1. Producer Invariant

```text
At most one approved originator key version
for the same purpose + tenant + environment + logical generation,
except an explicitly designed multi-signing protocol.
```

This prevents instances from arbitrarily creating new artifacts under two keys during the same cutover. For canaries, two versions may intentionally coexist briefly, provided **scope and duration are governed**.

### 6.2. Consumer Invariant

```text
Accept only a trusted, explicit key set.
Never fetch arbitrary key URL or import a new key from untrusted token metadata.
```

In JWTs, `kid` is purely a selector into a **trusted keyset**. Headers like `jku`, `x5u`, or other URLs must never grant trust in place of a trust registry.

### 6.3. Historical Data Invariant

```text
Every retained ciphertext/signature must have
an approved and verifiable recovery/verification path,
unless an explicit erasure/revocation decision says otherwise.
```

Never destroy a KEK just because the current active object migrated if archived/noncurrent object versions still depend on it.

### 6.4. Authorization Invariant

```text
Permitted operations under K_old shrink at cutover.
K_new grants are restricted to intended principals.
```

A system must not broaden wildcard grants like `kms:Decrypt *` just to "make migration easier to run."

### 6.5. Observability Invariant

```text
Every cutover stage has readiness metrics,
audit evidence, abort criteria and rollback/forward-fix plan.
```

Never substitute "green deployment" for evidence that real verifiers actually received the new key.

---

## 7. Planned Rotation vs. Compromised-Key Rotation Are Two Different Problems

### 7.1. Planned Rotation

For example, reaching the end of an originator cryptoperiod:

- No evidence that the old key was compromised.
- Trust/reader support can be published beforehand.
- Overlap and batch migration are feasible.
- Conditional rollback is possible if the new version has bugs.
- Time exists for DR rehearsals, canaries, and acceptance tests.

### 7.2. Emergency Compromise

For example, a private JWT signing key leaks via a CI artifact:

- Attackers can forge valid-looking tokens using the old key.
- Retaining dual-verify on the old key too long keeps accepting forged tokens.
- You must not "roll back to the old compromised key."
- Immediately revoke old grants, rotate to a clean key, invalidate sessions/issued tokens, and protect downstream verifiers.
- You may have to disable the old key/trust faster than normal TTLs and accept controlled disruption.
- For a leaked DEK, **rewrapping with a new KEK does not restore confidentiality**; evaluate DEK rotation and data re-encryption.

### 7.3. Decision Matrix

| Situation | Overlap allowed? | Roll back to old key? | Primary action |
|---|---|---|---|
| Scheduled cryptoperiod end, no compromise | Usually yes, time-bounded. | Possible if old key remains safe and policy allows. | Prepare/publish/cutover/migrate. |
| Algorithm deprecated from standard | Limited or none. | Only if permitted by policy. | Migrate to safe algorithm, restrict old use. |
| Private signing key leaked | Trust overlap usually sharply shortened. | **Never** reuse compromised private key. | Revoke trust, replace key, invalidate credentials. |
| Raw DEK leaked | Historical decrypt must be controlled; prioritize re-encrypt. | Do not assume old DEK remains secret. | Generate new DEK/re-encrypt per impact. |
| New key misconfigured, old key still safe | Can retain old Verify/Decrypt. | Possible via change control. | Fix/canary/roll back producer. |
| KMS region outage | Depends on DR architecture. | Never use arbitrary raw fallback keys. | Approved failover/cross-region recovery. |

### 7.4. A Common Misconception

**Gradual rotation ≠ always accepting the old key until "zero traffic remains."** If the old key is compromised, every minute it remains accepted gives attackers another minute to forge or decrypt.

The security team and application owner must jointly decide the trade-off between **availability vs. containment**.

---

## 8. Key Inventory: Start from the Dependency Graph, Not the Alias

### 8.1. Dependency Graph

```mermaid
flowchart TB
    K["KEK-v5 (KMS)"] --> A["Wrapped DEK-A"]
    K --> B["Wrapped DEK-B"]
    K --> C["Wrapped DEK-C"]
    A --> O1["Object X current version"]
    B --> O2["Object X noncurrent version"]
    C --> O3["Archive/backup version"]
    K --> G["KMS grants / consuming services"]
```

If `O3` has not migrated and lacks a recovery path, KEK-v5 is ineligible for destruction even if `O1` and `O2` were rewrapped.

### 8.2. Metadata to Store

| Field | Example | Meaning |
|---|---|---|
| `logicalKeyName` | `billing-encryption-current` | Logical name whose alias may change. |
| `immutableKeyId` | `kms-key-opaque-218` | Actual provider resource. |
| `materialVersion` | `v5` | Cryptographic material version/identifier. |
| `purpose` | `KEY_WRAP` | Prevents confusing Sign with Decrypt. |
| `tenantScope` | `tenant-42` | Tenant separation. |
| `environment` | `prod` | Prevents reusing staging keys. |
| `state` | `NEW_USE_STOPPED` | Key usage state. |
| `originatorUseUntil` | UTC time | When new creation stops. |
| `recipientUseUntil` | UTC time or retention policy | Historical read/verify window. |
| `algorithm` | AES-KW / Ed25519 | Crypto policy. |
| `keyOrigin` | HSM-generated / imported | Origin and custody. |
| `provider` | KMS/HSM reference | Technical boundary. |
| `consumerGroups` | readers, verifiers | Who depends on it. |
| `aliases` | current/legacy | Dynamic pointers. |
| `wrappedKeyRefs` | inventory links | Tracks DEKs. |
| `rollbackEligibility` | yes/no + reason | Blocks reverting to leaked keys. |
| `rotationOperationId` | opaque ID | Audit correlation. |
| `policyVersion` | crypto-rotation-v4 | Governing rules. |
| `lastVerifiedAt` | UTC time | Ensures non-stale evidence. |

### 8.3. An Alias Is a Pointer, Not an Immutable Identity

Example:

```text
alias/billing-current -> KMS-key-2026-v6
```

Updating the alias lets producers pick the new key for future operations, whereas older ciphertexts/wrapped DEKs typically carry a **historical key reference/version** and may still need the old KEK.

Never store only an alias in envelope metadata if pointing that alias elsewhere after rotation breaks decryption or traceability.

### 8.4. Treat "Unknown" Seriously

If an archive cannot be scanned to confirm key versions:

```text
migrationStatus=UNKNOWN
reason=archive-unavailable
```

Do not count it in the "migrated PASS" denominator or delete the old key. Schedule a later restore/scan plan.

---

## 9. Dual-Verify for JWT/JWS and Digital Signatures

### 9.1. Sign/Verify Flow During Overlap

```text
Phase A:
  issuer signs with signing-v3
  verifiers trust public {v3}

Phase B:
  issuer signs with signing-v3
  verifiers trust public {v3, v4}

Phase C:
  issuer signs with signing-v4
  verifiers trust public {v3, v4}

Phase D:
  issuer signs with signing-v4
  verifiers trust public {v4} for normal token processing
  historical verification policy may retain v3 separately
```

This is **dual-verify, single-current-sign**. There is no need to emit **two signatures** on every token unless a protocol explicitly requires it.

### 9.2. Why Publish JWKS Before Signing with the New Key?

Verifiers may cache JWKS for minutes or hours. If the issuer signs with `kid=v4` before verifiers fetch v4, valid new tokens can be rejected.

Account for:

```text
JWKS cache max-age/effective TTL
+ delivery/CDN propagation
+ verification service reload/readiness
+ observed consumer lag
```

Readiness can be checked with a synthetic token signed by v4 in the target environment; **never use a sample fixture carrying admin privileges**.

### 9.3. `kid` Does Not Grant Trust

A JWT with header:

```json
{
  "alg": "EdDSA",
  "kid": "sign-v4"
}
```

does not by itself prove a trusted issuer. Verifiers must check:

1. Token issuer/audience/expiry/`nbf`.
2. Allowed algorithm for that issuer.
3. `kid` exists inside that issuer's **trusted keyset**.
4. Signature verifies with the matching public key.
5. Claims/tenant/roles comply with authorization policy.
6. Key status/verification window and clock skew policy.

**Never accept** an arbitrary JWK or key URL embedded inside the token itself.

### 9.4. What Does Old-Key Verify-Only Mean for Public Keys?

Verifiers may keep an old public key to validate old tokens. For the HSM private key, policy should **stop new Sign calls** with the old private key; there is no need to destroy the old public key immediately.

If the old private key was compromised, attackers can mint new tokens outside the HSM. Relying solely on `issuedAt` claimed inside the token **cannot stop forgery**, because an attacker sets arbitrary timestamps. Compromise requires revocation/trust controls and evaluating expiration, issuer, and session claims.

### 9.5. Token TTL vs. Historical Signatures

A 15-minute access token differs from a signed contract needing verification for 10 years. Do not apply the same "delete public key after 15 minutes" policy to both.

Historical signatures may require retaining public keys/certificate chains, trust evidence, timestamps, and validation context throughout retention.

---

## 10. Gradual Rotation for HMAC and Shared Secrets

### 10.1. Why Is It Harder Than Public-Key Verification?

HMAC uses the same secret to create and verify MACs. If a verifier holds the old secret, the verifier also holds **the ability to generate MACs** under the shared-key model; there is no public/private split like digital signatures.

During overlap:

```text
producers sign/MAC with HMAC-v4
consumers verify with {HMAC-v3, HMAC-v4}
```

Consumer access to both secrets must be scoped, given finite TTLs, and isolated by environment.

### 10.2. Avoid Uncontrolled Brute-Force Secret Trials

Do not implement:

```text
for every key in KMS:
    attempt HMAC verify until one works
```

Use authenticated/trusted metadata to select the key version, or check only within a **small, fixed, permitted keyset** when the protocol lacks a selector. Pay attention to timing/response differences and key-selection oracles.

### 10.3. Shared Secret Compromise

If the old secret leaks, keeping dual-verify active leaves open a window for forged messages.

You must:

- Revoke the old secret/trust rapidly per incident policy.
- Move producers and consumers to the new key.
- Tighten replay windows, message nonces/sequences, and lifetimes.
- Audit messages accepted during the compromise window.
- Consider asymmetric signatures if separating creation/verification authority and accountability is needed.

### 10.4. Do Not Confuse HMAC Key Rotation with Password Resets

An HMAC key must be generated via an approved CSPRNG/KMS with sufficient entropy; never simply swap a predictable human-readable string by date.

---

## 11. TLS/mTLS: Private Keys, Certificates, and Trust Can Rotate at Different Cadences

### 11.1. Independent Components

```text
TLS private key
TLS certificate
certificate chain/intermediate
trust anchors / client trust store
session resumption/ticket key material
deployment/configuration
```

Replacing a certificate **does not always mean rotating the private key**. Conversely, a new private key requires an appropriate matching certificate in X.509 TLS.

### 11.2. Server Certificate Rollout

Typical steps:

1. Generate the new private key in HSM/OS keystore or per policy.
2. Issue the certificate for the new public key, checking SAN/EKU/issuer.
3. Verify clients hold the required trust chain.
4. Deploy the new cert/key to canary servers.
5. Monitor handshake errors by client version and region.
6. Perform a rolling rollout across the fleet.
7. Retire the old certificate/private key per policy.
8. Check session resumption, key pinning, caches, and legacy clients.

### 11.3. mTLS Client Certificates and Server Trust

If servers validate client certificates, ensure **server trust/allowlists are updated** before clients switch to the new certificate.

With certificate pinning, plan pin updates or backup pins; hard-pinning a single public key can cause rotation outages on mobile/offline clients.

### 11.4. TLS Session Keys Differ from Identity Keys

TLS 1.3 uses a key schedule and traffic secrets per session, rather than "sending a new TLS private key" to every client. Swapping a server certificate/key affects authentication on new handshakes; existing session behavior depends on the protocol, session resumption, ticket keys, and provider settings.

Never log traffic secrets to "verify rotation."

### 11.5. Certificate Revocation and History

CRL/OCSP and CA trust have distinct semantics. Do not assume certificate expiration automatically invalidates all historical signatures or terminates every open TLS session immediately; check the protocol and trust policy.

---

## 12. Object Encryption Rotation: DEK/KEK and Envelope Metadata

### 12.1. Envelope Structure

```text
Object plaintext
   --AES-GCM under DEK-A--> Object ciphertext
DEK-A
   --Wrap under KEK-v5--> Wrapped DEK-A
```

An object record might look like:

```json
{
  "applicationObjectId": "doc-7821-generation-3",
  "contentAlgorithm": "AES-256-GCM",
  "contentKeyId": "dek-opaque-113",
  "contentNonce": "base64url-nonce",
  "wrappedDekRef": "envelope-452",
  "wrappingKeyId": "kms-immutable-kek-v5",
  "envelopeVersion": 3
}
```

This is a client-side format example, not the return API of every object store. **Never store raw DEKs** in metadata or audit logs.

### 12.2. Writer Cutover

Once KEK-v6 is ready:

```text
new objects: new DEKs wrapped by KEK-v6
old objects: wrapped DEKs remain under KEK-v5
```

Readers must select the right KEK from authenticated envelopes/registries rather than relying solely on the `current` alias.

### 12.3. DEK Rewrap Differs from Object Re-Encryption

**Rewrap:**

```text
DEK-A (same bytes)
  wrapped under KEK-v5  ->  wrapped under KEK-v6
object ciphertext unchanged
```

**Re-encrypt:**

```text
Decrypt object with DEK-A
Generate DEK-B
Encrypt object with DEK-B
Wrap DEK-B with approved KEK
New object ciphertext + nonce + tag
```

Rewrapping is faster because it avoids reading the entire object payload, but **does not re-protect data if raw DEK-A leaked**.

### 12.4. AAD and Rewrap Compatibility

If **content AAD** includes immutable `wrappingKeyId=v5`, updating `wrappingKeyId` to v6 while keeping the old ciphertext/tag can cause AES-GCM authentication to fail.

To allow payload-independent rewrapping, design:

```text
contentAAD = canonical(
  domain="object-content-v1",
  tenant,
  immutableObjectGenerationId,
  contentAlgorithm,
  stableContentKeyId
)

wrapContext = canonical(
  domain="dek-wrap-v1",
  tenant,
  immutableObjectGenerationId,
  sourceOrTargetKekId,
  stableContentKeyId
)
```

New metadata must be authenticated and updated under control. **Never silently rewrite body AAD and claim rewrap does not affect ciphertext** if an older format bound a different key reference.

### 12.5. Metadata Migration Requires Logical Atomicity

If the ciphertext body and envelope live in separate objects:

```text
object.enc
object.envelope
```

a failure midway can leave them mismatched.

Use versioned manifests/conditional writes, commit markers, and rollback states. A provider offering atomic single-object writes does not necessarily provide atomic transactions across two objects.

---

## 13. KMS-Managed Rotation Does Not Always Change the Resource ID

### 13.1. Internal Key Material Rotation

Some KMS services support rotating key material internally under a **logical KMS key** while still decrypting old ciphertexts. The provider maintains old material versions internally for decryption.

However, do not infer that:

- All KMS providers or key types behave identically.
- Rotation automatically rewrites every object ciphertext.
- Alias cutover equals cryptographic material rotation.
- Imported/BYOK keys share the same lifecycle as generated keys.
- Key deletion still permits historical decryption.

### 13.2. Creating a New KMS Key Resource

Another migration path is:

```text
KMS key resource A -> KMS key resource B
```

This may require:

- New grants/IAM policies.
- Matching encryption context bindings.
- Rewrapping or re-encrypting old dependencies.
- Updating data/key inventories.
- Policy-based migration and restore tests.
- Auditing and Key ID/version recording.

### 13.3. Envelope Encryption Differs from Provider SSE

In object storage server-side encryption (SSE), the provider may manage DEKs and metadata internally. Changing default bucket encryption/key settings typically applies to **new writes**, rather than automatically converting all older versions; verify exact provider semantics.

In client-side encryption, the application manages its own envelopes; provider-side SSE rotation changes only the **outer encryption layer** and does not rewrap the application's wrapped DEKs.

### 13.4. KMS Caching and Log Counts

Providers or apps may cache DEKs. The number of KMS `Decrypt` events does not necessarily equal object read counts. Therefore, "zero KMS Decrypt events for the old key in 24 hours" does not prove zero old dependencies remain.

---

## 14. Batch Migration Across Object Versions and Historical Data

### 14.1. An Object Key Can Have Multiple Versions

```text
invoices/7821.pdf:
  version v1: DEK-A -> KEK-2025
  version v2: DEK-B -> KEK-2025
  version v3: DEK-C -> KEK-2026
```

Checking only current v3 means retiring KEK-2025 could render v1/v2 or backups unreadable.

### 14.2. Checkpointed Migration Flow

A migration can track states such as:

```text
DISCOVERED
MIGRATION_PLANNED
REWRAP_STARTED
REWRAP_COMPLETED
VERIFY_PASSED
COMMITTED
OLD_REFERENCE_RETIRED
```

For each object/version, track old/new key IDs, owner tenant, outcome, retry count, digest/verification reference, and last-verified timestamp; never store raw keys.

### 14.3. Do Not Ignore Retention and Object Lock

Objects under retention locks may prohibit modifying content or metadata depending on the provider. Sidecar rewrapping may need alternative handling; re-encrypting an object may create a new version instead of overwriting the locked version.

Hence "rewrap everything overnight" is unworkable without first checking storage tiers, archived objects, and compliance constraints.

### 14.4. Cost and Throughput

Large migrations impose load on:

- KMS rate limits/latency/quotas.
- Object read/write/copy charges.
- Network egress and cross-region replication.
- Database/registry transactions.
- Audit event and SIEM ingestion volume.
- CPU for AEAD cryptography.
- Provider S3-style request fees.

Set bounded concurrency/batch sizes, backpressure, exponential retries with jitter where appropriate, and progress dashboards. Never disable integrity verification for speed.

### 14.5. Read-After-Write Verification

For re-encryption:

1. Encrypt under the new key.
2. Verify tags and data mapping on the new copy.
3. Commit version/reference updates via controlled workflow.
4. Compare size/semantic checksums across a trusted channel.
5. Only afterward retire the old dependency.

Never write file plaintext into migration logs.

---

## 15. Multi-Region Rollouts, Mixed App Versions, and Offline Consumers

### 15.1. The Distributed Deployment Challenge

A fleet might look like:

```text
region-a: 80% new application version
region-b: 20% new version
mobile client: many offline
message consumer: backlog 2 days
```

Seeing producers switch to the new key does not prove all verifiers/consumers can read it.

### 15.2. "Expand and Contract"

A reliable pattern:

```text
Expand:
  deploy support for K_new alongside K_old to all readers
  distribute trust/metadata/capabilities
  verify readiness

Switch:
  new writers/signers use K_new

Contract:
  remove K_old after all eligibility gates
```

Similar to database schema expand-contract: **reader compatibility precedes writer cutover**.

### 15.3. Safe-Scoped Canaries

Producers can ramp 1%, 10%, 50%, 100% under guardrails. Yet for a global token issuer, a 1% canary may send v4 tokens to **any verifier**. Therefore ensure verifier coverage before canarying, rather than assuming "1% means tiny risk."

### 15.4. Region Failover

A KMS key resource/replica in region B may have different key references, IAM policies, and recovery mechanisms. When rotating in A, test failover to B:

- B can verify/decrypt both old and new versions per policy.
- Key material/provenance replicates appropriately without policy-violating raw exports.
- Cross-region replication delivered envelope metadata.
- Grants and aliases point to valid resources.
- Audits capture region context.
- RPO/RTO are measured by **end-to-end decrypt/verify success**.

### 15.5. Offline Recipients

If devices stay offline for months yet must verify/Decrypt old data, define an explicit policy:

- Does the device retain old trusted keys?
- Can new keysets be pushed before the old key retires?
- Should client updates be mandated to continue?
- Is there a recovery key/versioning or user migration path?

You cannot guarantee every offline client transitions safely without a reliable update protocol.

---

## 16. Caches and Key Rotation Effective Times

### 16.1. Frequently Overlooked Caches

- JWKS HTTP caches/CDNs.
- Application config/feature-flag caches.
- KMS alias/key metadata caches.
- In-process plaintext DEK caches.
- Secret manager client caches.
- TLS certificate/key manager caches.
- HSM session/grant caches.
- JVM singletons/service dependencies.
- Mobile client offline trust stores.
- Object metadata/registry caches.

### 16.2. Rules for Cached Keys

A cached keyset needs metadata:

```text
issuer / tenant / purpose
key IDs and states
policy version
fetchedAt
expiresAt/freshness policy
source integrity
```

Never fetch or trust a new key merely on a cache miss using a URL supplied by the token or caller.

### 16.3. Overlap Window and Cache TTLs

Example:

```text
JWT max lifetime             = 15 minutes
JWKS max cache freshness     = 30 minutes
Queue max expected delay     = 10 minutes
Clock skew allowance         = 2 minutes
```

Do not mechanically add them to 57 minutes and allow the old key blindly. Evaluate the timing relationship: verifiers need the new public key **before** the first new signature; the old public key must persist for the **last old signature** through actual expiry and consumer lag. Set separate **start and end milestones** for those two constraints.

### 16.4. Revocation When a Key Is Compromised

Long cache TTLs can keep old trust alive after registry revocation. For high-risk keys, architect revocation propagation, short TTLs or push invalidation, policies blocking old session tokens, or server-side session state.

You cannot immediately delete a cached public key on an offline device while it stays disconnected. Document that as a known design boundary.

---

## 17. Concurrency, Idempotency, and Cutover Races

### 17.1. Two Requests Can Pick Two Keys

During rolling deployments:

```text
service instance A -> signs with K_old
service instance B -> signs with K_new
```

This may be allowed temporarily during a canary, provided it is governed by policy, recorded via key ID in outputs, and visible in telemetry. Unintentional divergence is drift.

### 17.2. Resolving the Key for an Operation

Capture:

```text
operationId
tenant/environment/purpose
immutable key ID
key version/state snapshot
policy version
resource generation
```

Pin the key choice **once** for the operation rather than resolving an alias at authorization time and resolving it a second time during crypto after the alias moved.

### 17.3. TOCTOU Between Prepare and Sign

```text
authorize signing against K_old
alias switches to K_new
Sign uses alias/current
```

If inputs or approvals applied only to the old version or used a different algorithm, the outcome violates policy. Bind the decision to an immutable key reference, enforce state/IAM at the provider, and re-evaluate if needed.

### 17.4. Idempotency on Retries

For example, `createGrant` or `generateDEK` times out after succeeding at the provider. Blind retries can create duplicate keys, material, or grants.

Require:

- Operation-level idempotency keys.
- Provider request IDs.
- Actual-state reconciliation.
- Auditing every attempt.
- Never assuming end-to-end exactly-once semantics.

### 17.5. Config Rollback vs. Undoing Cryptography

Once new tokens are signed with v4, rolling back producers to v3 **does not turn v4 tokens into v3 tokens**. Verifiers still need to recognize v4 until issued tokens expire or are revoked.

Once objects are encrypted with a new DEK/KEK, rolling back writers **does not rewrite new objects**. Readers still need to support both key versions.

---

## 18. Rollback: When Is It Permitted and When Is It Forbidden?

### 18.1. Conditions for Safe Rollback in Planned Rotation

New usage can roll back to the old key only if:

- The old key is **uncompromised** and not banned from new usage by policy.
- Originator cryptoperiod/usage limits still permit it, or an exception is approved.
- Old key provider/IAM grants remain valid and access decisions hold.
- Readers/verifiers still support the **new key** for already-issued artifacts.
- Committed data/metadata under the new key will not be lost.
- Auditing, approval, and a forward-fix plan exist.

Often **fix-forward** is safer than flipping aliases back to an older key.

### 18.2. Cases Where Rollback Is Forbidden

Never roll back when:

- The old private key was exposed.
- The old algorithm/mode was banned due to cryptographic risk.
- The old key was destroyed.
- Old key usage limits/nonce constraints are no longer safe.
- Security policy/incident command revoked the key.
- The old key lacks a recovery path in the DR region.

### 18.3. Illustrative Rollback Runbook

```text
Trigger: new signing version v4 causes > approved failure threshold.
1. Freeze further rollout.
2. Identify failing verifiers/regions and classify reason.
3. Keep v4 trusted for already-issued artifacts.
4. Assess whether v3 is still safe and eligible for new Sign.
5. If permitted, temporarily route new Sign to v3.
6. Repair v4 trust/config and resume canary.
7. Audit decision, timing, owners and key state.
```

Never automatically "re-enable v3" simply because a dashboard shows 5xx errors if compromise remains unexcluded.

---

## 19. Per-Phase Observability and Auditing

### 19.1. Critical Events

```text
ROTATION_PLANNED
NEW_KEY_GENERATED
NEW_KEY_ATTESTED / POLICY_VERIFIED
NEW_TRUST_PUBLISHED
CONSUMER_READINESS_CONFIRMED
NEW_ORIGINATOR_KEY_ENABLED
CUTOVER_STARTED
CUTOVER_COMPLETED
OLD_KEY_NEW_USE_DISABLED
DEPENDENCY_MIGRATION_STARTED
DEPENDENCY_MIGRATION_CHECKPOINT
DEPENDENCY_MIGRATION_COMPLETED
OLD_KEY_RECIPIENT_USE_RESTRICTED
OLD_KEY_RETIRE_APPROVED
OLD_KEY_DESTROYED (if appropriate)
ROTATION_ABORTED / ROLLBACK_APPROVED
```

Events must reflect **verified evidence**; never emit `CUTOVER_COMPLETED` before telemetry confirms the active version.

### 19.2. Recommended Audit Fields

| Field | Meaning |
|---|---|
| `operationId`, `eventId`, `attemptId` | Correlates the full rotation and retries. |
| `actor/approver` | Accountability and SoD. |
| `logicalKeyName` | Key role. |
| `oldImmutableKeyId`, `newImmutableKeyId` | Actual material/resources. |
| `keyPurpose`, `algorithm`, `tenant/environment` | Scope. |
| `phase`, `outcome`, `reasonCode` | Milestone and outcome. |
| `policyVersion`, `approvalRef` | Governing rules and approvals. |
| `region`, `serviceVersion`, `producer/consumerRef` | Readiness. |
| `dependencyCount`, `migrationCheckpoint` | Evidence-backed progress. |
| `providerRequestId`, `inventorySnapshotRef` | KMS/HSM reconciliation. |
| `eventTimeUtc`, `ingestedAtUtc` | Time lineage. |

Never log raw DEKs/KEKs/private keys, passphrases, plaintext objects, full KMS responses, or token signing secrets.

### 19.3. Metrics Separating Originator and Recipient Usage

| Metric | Decision supported |
|---|---|
| `% new signatures by key version` | Whether producers have cut over. |
| `% tokens rejected unknown kid` | Verifiers lacking new public key. |
| `verification errors by issuer/region/key version` | Trust mismatch risks. |
| `% new DEKs wrapped under KEK_new` | New writer cutover. |
| `old wrapped DEK/object versions count` | Incomplete migration. |
| `old key Decrypt/Sign calls by principal` | Usage drift (may only be partial signal). |
| `reader compatibility success by app version` | Actual readiness. |
| `key-cache staleness p95/p99` | Propagation risk. |
| `KMS latency/throttle/errors` | Load introduced by rotation. |
| `envelope mismatch/AEAD tag failures` | Data integrity issues. |
| `restore success of old+new test objects` | DR proof. |
| `UNKNOWN dependency count` | Destruction gate blocker. |

### 19.4. Do Not Over-Infer from KMS Logs Alone

Apps can cache plaintext DEKs or old public keys, so an absence of KMS `Decrypt` calls does not prove zero remaining dependencies on an old key. Require **inventories + object scans + application-level evidence + restore tests**.

---

## 20. Java 17: Phased Ed25519 Gradual Rotation Demo

The example below builds an **in-memory trusted key registry** modeling:

1. Initially `sign-v1` is the signing and verifying key.
2. Generate `sign-v2`, prepare it without allowing usage yet.
3. Publish public `sign-v2` so verifiers recognize it.
4. Cutover: all new signatures use v2; v1 becomes **verify-only**.
5. During overlap, both v1 and v2 signatures verify.
6. Once v1 signatures no longer require trust, retire v1 in the registry.
7. v1 signatures are rejected by policy post-retirement, even if still mathematically valid.

**This is not JWT, does not protect production private keys, and lacks real IAM/HSM integration.** Private key pairs are generated in the JVM solely to illustrate state transitions. Never use this sample directly as a production rotation library.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public final class GradualEd25519RotationDemo {

    private static final byte[] DOMAIN =
            "PAYMENT_SETTLEMENT:v1:".getBytes(StandardCharsets.UTF_8);

    enum KeyState {
        PREPARED,
        VERIFY_ONLY,
        SIGN_AND_VERIFY,
        RETIRED
    }

    record KeyEntry(String immutableKeyId,
                    KeyPair demoKeyPair,
                    KeyState state) {
        KeyEntry withState(KeyState replacement) {
            return new KeyEntry(
                    immutableKeyId, demoKeyPair, replacement);
        }
    }

    // Demo record. A real API should enforce defensive copies
    // at serialization and object boundaries.
    record SignedMessage(
            String immutableKeyId,
            byte[] payload,
            byte[] signature) {}

    private final Map<String, KeyEntry> trustedRegistry =
            new HashMap<>();
    private String activeSignerKeyId;

    static KeyPair createDemoKeyPair()
            throws GeneralSecurityException {
        KeyPairGenerator g = KeyPairGenerator.getInstance("Ed25519");
        return g.generateKeyPair();
    }

    void prepare(String id, KeyPair pair) {
        Objects.requireNonNull(id);
        Objects.requireNonNull(pair);

        if (trustedRegistry.containsKey(id)) {
            throw new IllegalArgumentException("Duplicate key ID");
        }

        trustedRegistry.put(
                id, new KeyEntry(id, pair, KeyState.PREPARED));
    }

    void initializeFirstKey(String id) {
        if (activeSignerKeyId != null) {
            throw new IllegalStateException(
                    "Active signer already exists");
        }

        KeyEntry e = requireEntry(id);

        if (e.state() != KeyState.PREPARED) {
            throw new IllegalStateException("Wrong initial state");
        }

        trustedRegistry.put(
                id, e.withState(KeyState.SIGN_AND_VERIFY));
        activeSignerKeyId = id;
    }

    // Publish trust to verifiers BEFORE producer cutover.
    void publishForVerification(String id) {
        KeyEntry e = requireEntry(id);

        if (e.state() != KeyState.PREPARED) {
            throw new IllegalStateException(
                    "New key must start PREPARED");
        }

        trustedRegistry.put(
                id, e.withState(KeyState.VERIFY_ONLY));
    }

    // In a real distributed fleet, this requires readiness checks,
    // audit, policy, IAM and an atomic/controlled config update.
    void cutOver(String newId) {
        KeyEntry next = requireEntry(newId);

        if (next.state() != KeyState.VERIFY_ONLY) {
            throw new IllegalStateException(
                    "Publish verification trust first");
        }

        if (activeSignerKeyId == null) {
            throw new IllegalStateException("Missing current key");
        }

        KeyEntry old = requireEntry(activeSignerKeyId);
        if (old.state() != KeyState.SIGN_AND_VERIFY) {
            throw new IllegalStateException(
                    "Inconsistent active signer state");
        }

        trustedRegistry.put(
                old.immutableKeyId(),
                old.withState(KeyState.VERIFY_ONLY));
        trustedRegistry.put(
                newId, next.withState(KeyState.SIGN_AND_VERIFY));

        activeSignerKeyId = newId;
    }

    SignedMessage signBusinessRecord(String approvedRecord)
            throws GeneralSecurityException {

        // The argument is a SIMULATED approved business payload.
        // Production must perform actual authorization, canonicalization,
        // purpose checks and input binding before Sign.
        KeyEntry signer = requireEntry(activeSignerKeyId);

        if (signer.state() != KeyState.SIGN_AND_VERIFY) {
            throw new SecurityException("Signing not permitted");
        }

        byte[] body =
                approvedRecord.getBytes(StandardCharsets.UTF_8);

        byte[] message = new byte[DOMAIN.length + body.length];
        System.arraycopy(DOMAIN, 0, message, 0, DOMAIN.length);
        System.arraycopy(
                body, 0, message, DOMAIN.length, body.length);

        Signature s = Signature.getInstance("Ed25519");
        s.initSign(signer.demoKeyPair().getPrivate());
        s.update(message);
        byte[] sig = s.sign();

        return new SignedMessage(
                signer.immutableKeyId(), message, sig);
    }

    boolean verify(SignedMessage message)
            throws GeneralSecurityException {

        KeyEntry entry = trustedRegistry.get(
                message.immutableKeyId());

        if (entry == null || entry.state() == KeyState.PREPARED
                || entry.state() == KeyState.RETIRED) {
            return false;
        }

        // Bind messages to the expected protocol domain.
        byte[] payload = message.payload();
        if (payload.length < DOMAIN.length) {
            return false;
        }

        for (int i = 0; i < DOMAIN.length; i++) {
            if (payload[i] != DOMAIN[i]) {
                return false;
            }
        }

        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(entry.demoKeyPair().getPublic());
        verifier.update(payload);
        return verifier.verify(message.signature());
    }

    void retireVerification(String oldId) {
        if (oldId.equals(activeSignerKeyId)) {
            throw new IllegalStateException(
                    "Cannot retire current signer");
        }

        KeyEntry old = requireEntry(oldId);
        if (old.state() != KeyState.VERIFY_ONLY) {
            throw new IllegalStateException(
                    "Old key must be VERIFY_ONLY");
        }

        // Production: allow only AFTER retention/token expiry gates,
        // inventory verification, approvals and incident review.
        trustedRegistry.put(
                oldId, old.withState(KeyState.RETIRED));
    }

    private KeyEntry requireEntry(String keyId) {
        KeyEntry entry = trustedRegistry.get(keyId);
        if (entry == null) {
            throw new IllegalArgumentException(
                    "Unknown trusted key ID");
        }
        return entry;
    }

    public static void main(String[] args)
            throws GeneralSecurityException {

        GradualEd25519RotationDemo demo =
                new GradualEd25519RotationDemo();

        demo.prepare("sign-v1", createDemoKeyPair());
        demo.initializeFirstKey("sign-v1");

        SignedMessage legacy =
                demo.signBusinessRecord("settlement-001");

        demo.prepare("sign-v2", createDemoKeyPair());
        demo.publishForVerification("sign-v2");

        // Consumers now know both public keys in this demo.
        demo.cutOver("sign-v2");

        SignedMessage recent =
                demo.signBusinessRecord("settlement-002");

        System.out.println(
                "Old verifies during overlap: "
                + demo.verify(legacy));
        System.out.println(
                "New verifies during overlap: "
                + demo.verify(recent));

        // Tamper with the approved message after signing.
        byte[] changed = recent.payload().clone();
        changed[changed.length - 1] ^= 1;
        SignedMessage tampered = new SignedMessage(
                recent.immutableKeyId(),
                changed, recent.signature());

        System.out.println(
                "Tampering rejected: "
                + !demo.verify(tampered));

        // The production retirement gate is NOT modeled here.
        demo.retireVerification("sign-v1");

        System.out.println(
                "Old rejected after retirement: "
                + !demo.verify(legacy));
        System.out.println(
                "New still verifies: "
                + demo.verify(recent));
    }
}
~~~

### 20.1. Expected Output

~~~text
Old verifies during overlap: true
New verifies during overlap: true
Tampering rejected: true
Old rejected after retirement: true
New still verifies: true
~~~

This is **expected output from the Java 17 logic**, not a report of compilation/testing across all Java providers.

### 20.2. What the Demo Teaches Right

- Key ID acts as an **immutable selector** inside a trusted registry.
- New signatures are created by only one active signer key.
- Public verification trust for the new key can be staged **before** cutover.
- Verify-only keys cannot be used for new signing.
- After retirement, the verifier **rejects old signatures by policy** even though they remain mathematically valid.
- Payload tampering fails verification.
- Includes a domain prefix illustrating protocol separation.

### 20.3. Critical Limitations

- **The demo holds private keys for both versions in memory**, even in `VERIFY_ONLY` state. Production must separate the signer (private key in HSM) from verifiers (public keys only) and block old private-key usage at the module/IAM boundary.
- `KeyEntry` stores a `KeyPair` purely for simulation; it is not proper key custody.
- `SignedMessage` holds mutable byte arrays; production requires immutable serialization and defensive copies.
- Passing verification **does not prove** the settlement itself is authorized; authorization and canonical payload validation remain separate steps.
- Omits token TTLs, issuer/audience, replay protection, compromise revocation, trust roots, and PKI.
- Omits HSM grants, KMS IAM, audit integrity, multi-region propagation, and cache TTLs.
- `retireVerification` does not verify data history/retention; comments note external gates are needed.
- The demo `HashMap` is not thread-safe; production rollouts need atomic versioning, concurrency safety, and a consistency model.
- Omits signed JWKS/verified distribution transports and anti-rollback keysets.
- Never build a production crypto service directly from the demo; use reviewed protocols and libraries.

### 20.4. When Replaced with a Real HSM/KMS

```text
Signing service:
  authorized Sign(keyId=sign-v2, canonicalPayload)
  HSM holds non-exportable private key

Verifier service:
  trusted public key set = {sign-v1, sign-v2}
  verify by allowed algorithm + issuer + kid

Rotation control plane:
  policy, state, readiness, audit, grants and deletion gates
```

Here public keys can be widely distributed; **private keys never move to verifiers**.

---

## 21. Java/KMS: Cutover Pseudocode for KEK Rewrap

The snippet below is **pseudocode**, not a directly runnable KMS SDK call or valid Java; operation names and contexts depend on the provider.

~~~text
rotateWrappingKey(oldKekId, newKekId):

  assert approvedRotationOperation(operationId)
  assert both keys belong to correct tenant/purpose/environment
  assert newKek allowed for WRAP and oldKek allowed for legacy UNWRAP

  for each immutable envelope generation using oldKekId:
      acquire/version-check migration lease
      read trusted envelope + object identity
      validate binding and lifecycle metadata

      dekHandleOrPlaintext = authorizedUnwrap(
          oldKekId, wrappedDek, oldWrapContext)

      newWrappedDek = authorizedWrap(
          newKekId, dekHandleOrPlaintext, newWrapContext)

      verify same underlying content DEK remains usable
      commit new envelope generation via conditional update
      audit key refs, source/destination, outcome, checkpoints

      destroy/clear plaintext buffers best effort if API exposed them

  reconcile all live, archive, replica and backup dependencies
  do not delete oldKek until dependency gate passes
~~~

### 21.1. Why Are Leases and Conditional Updates Necessary?

Multiple workers may rewrap the same envelope, or a writer may produce a new object version mid-migration. Without version checks, old metadata can overwrite newer metadata and cause readers to select the wrong key.

### 21.2. Why Care About Data-Key Plaintext?

Some KMS APIs return plaintext DEKs to the application, placing key material in RAM. HSM rewrap/key-transfer APIs can keep keys inside the module boundary. Select the mechanism matching your risk profile and provider capabilities.

### 21.3. Distinguish "Rewrapped" from "Rotation Completed"

A job that rewraps 99.9% of objects may still miss one critical backup. Completion is a **policy decision grounded in inventory, verified references, and unknown coverage**, not merely job success counts.

---

## 22. Testing Strategy: Verifying Compatibility and Security Simultaneously

### 22.1. Functional Matrix for Signing

| Test | Producer | Verifier | Expectation |
|---|---|---|---|
| Prepublish | old | old | Succeeds. |
| Before cutover | old | {old,new} | Succeeds. |
| First new signature | new | {old,new} | Succeeds. |
| Delayed old token | old token | {old,new} | Succeeds within permitted overlap. |
| Old token after expiry | old token | {old,new} | **Rejected per TTL**, even if signature is valid. |
| After old trust removal | old token | {new} | Rejected. |
| Unknown `kid` | forged/untrusted | trusted set | Rejected; never fetch arbitrary key URLs. |
| Wrong issuer/audience | any | trusted set | Rejected even if signature verifies. |
| Compromised old key | attacker old signature | incident policy | Revoked per risk; never accepted solely due to overlap. |

### 22.2. Functional Matrix for Encryption

| Test | Object | KEK/DEK state | Expectation |
|---|---|---|---|
| New object | New DEK under new KEK | New key active | Decrypt/verify succeeds. |
| Legacy object | Old wrapped DEK | Old decrypt allowed | Decrypt/verify succeeds within policy. |
| Rewrapped envelope | Same DEK, new KEK | Old/new wrapping metadata coherent | Payload unchanged, decrypt succeeds. |
| Re-encrypted object | New DEK, new ciphertext/tag | New key active | New decrypt succeeds; old version follows retention. |
| Wrong AAD | Any | Valid key | AEAD tag fails. |
| Wrong tenant/resource | Any | Keys exist | Business authz denies before unwrap. |
| Missing wrapped DEK | Legacy | Key exists | Cannot decrypt; alert/restore metadata. |
| Old KEK destroyed too early | Legacy | No key | DR test fails; deletion gate must block. |
| Partial object migration | Version mismatch | Both keys | Reader fails safely, zero plaintext leak. |

### 22.3. Chaos/Resilience Tests

- KMS timeout/throttling mid-rewrap.
- Audit sink lag or outage.
- Canary signer rolled back.
- Stale JWKS CDN cache.
- Token issuer at v4 while verifier is at v3.
- Last old-signed token arriving right near expiry.
- Region failover mid-cutover.
- Consumer offline past the overlap window.
- Duplicate migration messages or lease expiry.
- App restart clearing caches/active key mappings.
- Provider key disabled mid-request.
- Legal hold prohibiting edits/deletes on old objects.
- Restoring backups taken before key rotation.
- HSM grants still allowing old Sign after cutover.

### 22.4. Negative Tests Must Prove Denial Before Execution

A policy might block old Sign while the backend still invokes the HSM and only later returns 403. Tests should assert:

```text
Decision = DENY
HSM Sign invocation count = 0
```

Provider-side denials must still hold if the application PEP is bypassed.

### 22.5. Never Test Destructively on Production Keys

Never disable or delete a production KEK "just to see if data breaks." Use test keys and test objects, simulating deletion-gate workflows and isolated DR rehearsals under approval.

---

## 23. Production Runbook: Prepare, Cutover, Migrate, Retire

### 23.1. Phase 0 — Preparation and Approvals

- Assign owner, approver, on-call, and incident bridge.
- Identify reason: scheduled, algorithm change, or incident.
- Freeze schema/algorithm policy and rollback plan.
- Inventory old key ID/versions and dependencies.
- Define timeline, budgets, canary scope, and success/error thresholds.
- Gather provider/KMS constraints and DR paths.
- Prepare dashboards and audit correlation IDs.

### 23.2. Phase 1 — Generate and Validate the New Key

- Generate within the approved boundary.
- Verify attestation/provenance where needed, export policy, and cryptographic strength.
- Bind IAM key policies, grants, tenant, and environment.
- Verify key pair/certificate pairing or KMS Wrap/Unwrap on a test fixture.
- Record inventory and KMS audits.
- Keep fleet-wide new usage disabled for now.

### 23.3. Phase 2 — Expand Reader/Verifier Trust

- Update trusted keyset/reader paths.
- Deploy readers across all planned regions.
- Check CDN/JWKS caches and secret distribution.
- Verify synthetic new-key artifacts.
- Assess long-lived/offline clients.
- Record readiness status backed by source evidence.

### 23.4. Phase 3 — Canary and Producer Cutover

- Start an approved-scope canary.
- Bind to the immutable new key ID rather than mutating aliases mid-call.
- Track success/error rates by key version and consumer.
- Ramp traffic gradually under control.
- Disable originator use of the old key via policy/IAM/HSM.
- Audit cutover, approvals, and actual provider readbacks.

### 23.5. Phase 4 — Drain, Migrate, and Verify

- Wait out token lifetimes or migrate stored data.
- Run rewrap/re-encrypt with versioned checkpoints.
- Inspect object versions, replicas, backups, and archives.
- Test restoring/decrypting sample records across all key generations.
- Classify unknown/unreachable dependencies.
- Hold off destruction if any gate fails.

### 23.6. Phase 5 — Retire, Restrict Permissions, and Destroy When Eligible

- Disable old Sign/Encrypt/Wrap.
- Restrict old Verify/Decrypt per retention.
- Revoke unneeded old grants.
- Audit post-change key usage/outcomes and incident alerts.
- Schedule deletion only after approvals, dependency graph clearance, legal hold clearance, and recovery tests.
- Preserve audits and key lineage.

### 23.7. Rollback/Forward-Fix Triggers

Runbooks need quantitative thresholds, but **do not fabricate default numbers** without knowing the SLA.

Examples:

```text
unknown-kid error rate > approved threshold
decrypt failure rate > approved threshold
KMS throttling threatens SLO
some region lacks trusted new key
```

A trigger lacking an owner and an action directive produces useless alerts.

---

## 24. Case Study A: Gradual JWT Signing Rotation in Multi-Tenant SaaS

### 24.1. Context

An Identity Service issues JWTs across tenants while API gateways and microservices verify them independently; JWKS caches last up to a policy-defined bound. Each issuer owns its own keyset.

### 24.2. Initial Mistake

```text
Deploy issuer v4 -> Immediately sign v4
Verifier v3 JWKS cache -> unknown kid -> 401
```

Increasing client retries amplified traffic while failures persisted because verifiers had not received the key.

### 24.3. Improved Design

1. Create `sign-v4` in the HSM.
2. Publish public v4 into the **right issuer's JWKS** while the issuer continues signing with v3.
3. Verify verifiers recognize v4 via synthetic tests/telemetry.
4. Cut over the issuer to v4 with `kid=v4` and a fixed algorithm.
5. Keep public v3 for valid issued tokens still unexpired.
6. Stop signing with private v3 and revoke the corresponding HSM grant.
7. Once TTL, clock skew, backlog, and compliance gates pass, remove v3 from the normal verification keyset.
8. Retain trust evidence separately if required for historical signatures.

### 24.4. Threat Model When Private v3 Leaks

If v3 is compromised, the flow cannot wait out token expiration like a planned rotation. Prioritize stopping forgery by invalidating old tokens early, revoking sessions, and pushing immediate verifier updates where possible.

### 24.5. Evidence to Retain

- Issuer ID, old/new immutable key refs.
- JWKS publish timestamp and cache readiness.
- First new issuance, last old issuance.
- Token TTL, acceptable skew, and consumer coverage.
- HSM Sign events by key version.
- Unknown-kid/invalid-signature metrics.
- Old-key retirement approval.

---

## 25. Case Study B: Migrating KEKs for a Document Object Store

### 25.1. Context

A company holds 25 million object versions across 4 regions, each document having a unique DEK wrapped by KMS KEK-v3. Retention spans multiple years.

### 25.2. Goals

- New objects use KEK-v4.
- Old objects remain decryptable.
- Old DEKs batch-rewrap to KEK-v4 where required by policy.
- Never leak raw KEK/DEK to logs or CI.
- Never delete KEK-v3 while backups/archived versions remain.
- Preserve tenant isolation and IAM.

### 25.3. Migration Flow

```mermaid
flowchart TD
    New["Create KEK-v4 + IAM"] --> Readers["Reader supports v3 and v4"]
    Readers --> Writers["New writes wrap under v4"]
    Writers --> Inventory["Inventory all old wrapped DEKs"]
    Inventory --> Batch["Rewrap in bounded batches"]
    Batch --> Verify["Verify envelope/readback per object generation"]
    Verify --> Reconcile["Reconcile versions, backup, replica, unknown"]
    Reconcile --> Gate{"All required dependencies migrated?"}
    Gate -->|"NO"| Keep["Keep v3 decrypt capability restricted"]
    Gate -->|"YES + approval"| Retire["Retire old KEK under policy"]
```

### 25.4. Four Bugs to Prevent

- **Content AAD bound to KEK ID v3:** changing wrapping ID to v4 without handling content authentication fails.
- **Noncurrent object versions:** current versions pass while older versions still require v3.
- **Retry rewraps:** concurrent workers overwrite envelope versions; require leases/conditional commits.
- **DR missing KEK:** replicas copy ciphertexts yet failover cannot unwrap them.

### 25.5. If KEK-v3 Leaks

Rewrapping may be insufficient if an attacker already obtained KEK-v3 and wrapped DEKs. Incident response must account for potentially extracted plaintext DEKs and copied ciphertexts; re-encrypting under new DEKs may be required. This marks the boundary between **scheduled rotation** and **compromise remediation**.

---

## 26. Case Study C: HSM Signing Keys for Payments and Long-Term Documents

### 26.1. Two Different Data Lifecycles

One HSM private key signs short-TTL transaction tokens. Another key signs legal documents needing verification for years. You cannot enforce the same old-public-key retirement date on both.

### 26.2. Design

- `payment-token-sign-v5`: public trust v4/v5 overlaps per token TTL; private v4 stops signing at cutover.
- `document-sign-v7`: private v6 stops signing, while public v6, certificate chain, timestamp evidence, and validation data remain preserved for historical verification per policy.
- KMS/HSM grants go solely to authorized signing services, backed by business authorization prior to signing.
- Audit key ID/version, resource ID, algorithm, and approval.
- Do not share one signing private key across JWTs, document signatures, and TLS where purpose separation applies.

### 26.3. An Important Warning

Even with a non-exportable private key, a compromised backend can request arbitrary HSM signatures if access decisions omit resource checks. Rotation **never replaces authorization**; block signing oracles.

---

## 27. Security Risks During Dual-Version Overlap

### 27.1. Temporarily Larger Attack Surface

During overlap, the system contains:

```text
old key still usable for legacy operations
new key prepared and active
multiple grants and cached trust entries
more complex key selection logic
```

If both keys carry equally broad permissions, total blast radius expands. Restrict old-key privileges strictly to **recipient operations** and audit grants/policies.

### 27.2. Key Confusion and Downgrade

A client might try:

```text
alg=legacy-weak
kid=old-key
```

to coerce verifiers into a weak legacy algorithm. Defenses:

- Pin key algorithm/purpose inside a trusted registry.
- Never allow tokens to dictate policy.
- Reject unsupported algorithms/kids.
- Reject unsigned tokens.
- Enforce issuer/audience/tenant binding.
- Never "try every key until verification passes" over an arbitrary keyset.

### 27.3. Cross-Tenant Key Substitution

If two tenants both have `kid=v4`, verifiers must resolve within the **issuer/tenant trust scope**, not via a colliding global key ID.

Key identifiers should be unambiguous and scoped to trusted namespaces.

### 27.4. Replay and Rollback

An older ciphertext with a valid AEAD tag can still be a **replayed old version**. An old signed token with a valid signature may already be revoked.

Apply monotonic resource versions, token expiry/session revocation, server-side state, or anti-rollback controls per threat model. Rotation does not solve replay by itself.

### 27.5. Old-Key Leakage in Logs/Artifacts

Switching to a new key does not erase an old private key embedded in container layers, Git history, or backups. Incident response must locate copies and tailor containment accordingly.

---

## 28. Policy-as-Code for Gradual Rotation

Below is an **illustrative pseudo-policy**, not configuration for a specific KMS or policy engine.

~~~yaml
policyId: gradual-key-rotation
version: 4
defaultEffect: DENY

keyClasses:
  - purpose: JWT_SIGNATURE
    strategy: PUBLISH_VERIFY_BEFORE_SWITCH
    oldKeyAfterCutover:
      allowNewSign: false
      allowVerify: until-validated-overlap-end
    controls:
      - immutable-key-id
      - trusted-issuer-keyset
      - token-expiry-and-revocation-check
      - consumer-readiness-evidence

  - purpose: ENVELOPE_KEK
    strategy: NEW_WRAP_OLD_UNWRAP_THEN_MIGRATE
    oldKeyAfterCutover:
      allowNewWrap: false
      allowLegacyUnwrap: dependency-and-policy-gated
    controls:
      - envelope-inventory
      - per-object-version-migration
      - restore-test
      - deletion-dependency-gate

  - purpose: HSM_BUSINESS_SIGNING
    strategy: NEW_SIGN_OLD_VERIFY_ONLY
    controls:
      - approved-signing-payload
      - restricted-sign-grant
      - historical-verification-retention
      - key-usage-audit

rotationGates:
  - id: G1
    check: new-key-security-policy-verified
  - id: G2
    check: consumer-readiness-verified
  - id: G3
    check: new-originator-operations-on-new-key
  - id: G4
    check: historical-dependencies-migrated-or-governed
  - id: G5
    check: old-key-removal-approval-and-dr-proof
~~~

### 28.1. Policy Does Not Replace Implementation

Enforcement must live across:

```text
Key control plane/PAP
PDP/PEP for key operations
KMS/HSM IAM and key attributes
Producer/consumer key selection
Object and token verification paths
Inventory/deletion gate
Audit and monitoring
```

A YAML file declaring desired state without deployment or enforcement tests is not an active control.

### 28.2. Exceptions and Break-Glass

For emergency rollbacks, require:

- Justification and scope.
- Time-bounded owner/approval.
- Confirmation the key is not compromised.
- Constrained operations and principals.
- Audit logging and post-incident review.
- Removal of the exception once recovered.

Never add `allowOldSignForever=true` as a shortcut.

---

## 29. Common Failure Modes

| Failure | Consequence | Fix |
|---|---|---|
| New issuer signs before JWKS v4 reaches verifiers | New tokens rejected. | Publish trust and check readiness before cutover. |
| Deleting public v3 right after changing signing alias | Unexpired old tokens rejected. | Maintain overlap matching TTL and purpose. |
| Continuing to sign v3 past originator period | Drift, higher compromise exposure. | Enforce provider/IAM Sign blocks and audit. |
| Storing key alias instead of immutable ID with ciphertext | After alias switches, old KEK becomes unknown. | Persist immutable key version/ref. |
| Rewrapping when content AAD binds old KEK ref | AEAD tag fails. | Stabilize content bindings; version rewrap design. |
| Rewrapping a leaked DEK and calling it safe | Confidentiality not restored. | Rotate DEK/re-encrypt per impact. |
| Deleting KEK while old object versions remain | Permanent data loss. | Dependency graph + restore gate. |
| Deleting key solely because KMS audits show no old Decrypt | Cached or archived dependencies remain. | Full inventory and end-to-end restore drills. |
| One region lacks new key/trust | Failover/requests fail. | Cross-region readiness checks. |
| Old HSM Sign grant left active | Old key still produces signatures. | IAM/grant/state readback checks. |
| Verifier accepts arbitrary JWK URLs from tokens | Key injection and signature bypass. | Trusted issuer/key registry. |
| Sharing one key arbitrarily across tenants/protocols | Cross-tenant/protocol confusion. | Purpose/tenant/domain separation. |
| Indefinite overlap | Expanded attack surface and cost. | Owner-backed deadlines and deletion gates. |
| No emergency plan when old key leaks | Attackers keep forging tokens. | Containment/revocation, bounded overlap. |
| Rolling back to an old compromised key | Prolongs incident. | Forward-fix to a clean key. |
| Updating only producer config, forgetting verifiers | Unknown-kid/decrypt errors. | Expand readers first. |
| Counting 99% migrated as 100% | Critical records missed. | Track UNKNOWN/failed lists and reconcile. |
| Omitting key ID/version from audits | Operations become untraceable. | Correlation + immutable refs. |
| Logging plaintext DEK/private key during debugging | Key leakage via SIEM/CI. | Secret-safe logging. |
| Retrying migration without idempotency | Duplicate records/races. | Operation IDs, leases, conditional updates. |
| Changing signing key between authz and Sign | TOCTOU and policy bypass. | Immutable request binding. |
| Ignoring token TTLs/caches | Old key removed prematurely. | Real-world timelines and telemetry. |
| Ignoring offline consumers | Users locked out or unable to read data. | Offline trust update/recovery plan. |
| Skipping backup/DR tests under new key | Failover cannot decrypt. | Restore drills across old and new generations. |
| Relying on hashes/ETags instead of AEAD tags | Integrity not cryptographically assured. | Cryptographic tag/manifest verification. |

---

## 30. Production Checklist: Gradual Rotation

### Before Starting

- [ ] Identify key purpose, tenant, environment, and **immutable old key ID/material version**.
- [ ] Document reason: scheduled, algorithm change, or incident/compromise.
- [ ] Define originator and recipient cryptoperiods per policy.
- [ ] Build dependency graph covering consumers, object versions, backups, regions, and grants.
- [ ] Verify approved key origin, algorithm, size, usage, and export policy.
- [ ] Assign rollout owner, approver, rollback eligibility, and incident on-call.
- [ ] Prepare dashboards and readiness metrics prior to cutover.
- [ ] Never assume identical TTLs for JWT, mTLS, KEK, and DEK.

### Preparing the New Key

- [ ] Generate new key inside approved KMS/HSM/crypto boundary.
- [ ] Record key ID/version and policy metadata in inventory.
- [ ] Restrict IAM/usage attributes strictly to permitted operations.
- [ ] Pass test-fixture Sign/Verify or Encrypt/Decrypt validation.
- [ ] Distribute public trust/wrapped-key reader support to consumers **before writer cutover**.
- [ ] Verify real cache/CDN/secret projection behavior.
- [ ] Account for cross-region and offline-client constraints.

### During Cutover/Overlap

- [ ] Bind new Sign/Encrypt/Wrap to the immutable new key ID.
- [ ] Block old Sign/Encrypt/Wrap in policy at both app and provider layers where feasible.
- [ ] Retain old Verify/Decrypt under **strict bounds** when required and safe.
- [ ] Reject arbitrary `kid`/KMS URIs supplied by callers.
- [ ] Preserve tenant/issuer/purpose/AAD/context bindings.
- [ ] Monitor canary metrics from real verifiers/readers.
- [ ] Enforce retry/idempotency and TOCTOU controls.
- [ ] Confirm audit logs exclude raw DEKs/private keys/token secrets.

### Migration and Retirement

- [ ] Distinguish KEK rewrap, DEK rotation, and data re-encryption.
- [ ] Design envelope AAD/metadata to be rewrap-compatible.
- [ ] Perform rewrap/re-encrypt with versioned commits, checkpoints, and integrity checks.
- [ ] Inventory all noncurrent versions, archives, replicas, and backups.
- [ ] Run historical decrypt/verify and DR failover tests.
- [ ] **Never** treat unknown dependencies as migrated.
- [ ] Review old grants, session caches, and IAM prior to retirement.
- [ ] Enforce deletion gates requiring approvals, retention/legal hold clearance, and recovery evidence.
- [ ] Ensure emergency compromise paths do not extend old-key acceptance against risk policy.

### Testing and Monitoring

- [ ] Old/new JWT key verification tests and unknown-kid rejection.
- [ ] Old/new SSE/client-side envelope decryption tests.
- [ ] Deny HSM Sign on old key post-cutover.
- [ ] Test KMS timeout/throttling, alias drift, and region failover.
- [ ] Verify canary rollback does not break artifacts already issued under the new key.
- [ ] Monitor by key version, region, actor, consumer, and policy version.
- [ ] Maintain incident runbooks for compromised keys, trust/cache mismatches, and metadata loss.
- [ ] Clearly report PASS/FAIL/UNKNOWN alongside test scope.
- [ ] Hold destruction until every mandatory dependency is resolved.

---

## 31. Self-Check Questions

**Question 1.** How does gradual rotation differ from a hard cutover?

**Hint:** Prepare consumer compatibility first, shift new originator usage, keep historical recipient usage for a bounded window, then migrate and retire.

**Question 2.** Why publish a new public signing key before the issuer signs new JWTs?

**Hint:** Verifiers caching JWKS might not recognize the new `kid` yet.

**Question 3.** Public key v3 still being accepted for Verify does not imply private key v3 can Sign new data. Why?

**Hint:** Originator-use and recipient-use periods are distinct.

**Question 4.** Does acceptance of a v3-signed token depend solely on the signature?

**Hint:** No. Verifiers must also verify `exp`/`nbf`, issuer/audience, trust, and revocation.

**Question 5.** Should dual-verify continue long-term if private key v3 is compromised?

**Hint:** Not by default; it keeps accepting forged tokens. Prioritize incident containment.

**Question 6.** Why avoid using alias `current` to decrypt old ciphertexts?

**Hint:** Aliases change target; each ciphertext requires an immutable key reference/version.

**Question 7.** Does rewrapping a DEK alter the object ciphertext?

**Hint:** No, provided the DEK stays identical and content AAD fits; only the wrapping layer changes.

**Question 8.** Does rewrapping restore confidentiality for an already-leaked raw DEK?

**Hint:** No. A new DEK and re-encryption are needed when risk requires.

**Question 9.** Why isn't migrating an object's current version to the new KEK enough to delete the old KEK?

**Hint:** Noncurrent versions, backups, archives, and replicas may still rely on the old KEK.

**Question 10.** Does KMS native automatic rotation always create a new KMS resource ID?

**Hint:** No. Providers may rotate key material internally beneath one logical key.

**Question 11.** Does TLS certificate renewal always require private key rotation?

**Hint:** No. Certificates and key pairs have distinct lifecycles.

**Question 12.** Can an old HMAC secret be published to verifiers like a public key?

**Hint:** No. HMAC verifiers holding the secret can also generate MACs.

**Question 13.** Why verify new-key readiness in the DR region too?

**Hint:** Replicas holding ciphertexts without matching KEKs/trust/IAM cannot decrypt/verify during failover.

**Question 14.** Does rolling back a signer to v3 erase v4-signed artifacts already issued?

**Hint:** No. Consumers must still understand v4 artifacts.

**Question 15.** Can you roll back to v3 if v3 was compromised?

**Hint:** No; move to a clean key via forward-fix and containment.

**Question 16.** If content AAD binds `kekId=v3`, what happens if the envelope changes to v4 without altering the payload?

**Hint:** AEAD tag mismatch. Separate content binding from wrap context.

**Question 17.** Does zero KMS Decrypt logs for 30 days prove an old KEK is unused?

**Hint:** No. App caching, archives, rare reads, offline backups, and provider caches exist.

**Question 18.** Why doesn't `kid` inside a JWT authenticate the issuer?

**Hint:** It is just a selector; resolve against a trusted issuer keyset and validate signatures and claims.

**Question 19.** A non-exportable HSM key can no longer Sign while its public key still Verifies. Good or bad?

**Hint:** Usually desirable in planned rotation; protects new-originator usage while supporting historical verification.

**Question 20.** If a migration scan covers 99%, can the deletion gate report PASS?

**Hint:** No, when the remaining 1% is UNKNOWN/FAILED and may hold critical dependencies.

**Question 21.** What milestones should be audited during gradual rotation?

**Hint:** Key generation, trust publication, readiness, cutover, old new-use disablement, migration, retirement/approvals, and provider state.

**Question 22.** Is a green deployment dashboard enough to prove every consumer has switched?

**Hint:** No. Check real verify/decrypt metrics, cache behavior, regional/offline consumers, and inventories.

**Question 23.** Should production writers use the new key before reader policies/IAM are provisioned?

**Hint:** No. Expand reader support first to avoid undecryptable ciphertexts.

**Question 24.** Why do long-retained data versions often need longer recipient-use periods than originator-use periods?

**Hint:** You stop encrypting new ciphertexts sooner than the end of the retention window requiring historical decryption.

---

## 32. Summary: Gradual Rotation Manages Compatibility and Usage Rights, Not Just Key Creation

**Gradual rotation** enables controlled key replacement in distributed systems where producers, verifiers, readers, object versions, backups, and KMS/HSMs cannot transition simultaneously.

Typical transition pattern:

```text
Inventory dependencies
    -> Generate/approve K_new
    -> Prepare consumers to recognize K_new
    -> Cut over Sign/Encrypt/Wrap NEW to K_new
    -> Retain old Verify/Decrypt only where authorized and safe
    -> Rewrap/re-encrypt/migrate historical dependencies
    -> Verify readiness, recovery and audit evidence
    -> Retire/destroy K_old only after dependency and risk gates
```

Core takeaways:

1. **Separate originator-use from recipient-use:** stopping new creation with an old key differs from discarding historical processing capability.
2. **Prepare readers/verifiers before producer cutover** to avoid downtime.
3. **Signing rotation and encryption rotation follow different semantics:** verification public keys can remain widely retained long-term; old DEKs/KEKs may still be needed for decryption.
4. **Aliases and internal KMS material rotation do not automatically migrate old data.**
5. **Rewrap, rekey, and re-encrypt are three distinct actions** with different cost and security impacts.
6. **Overlap must be bounded and evidence-backed**, never an excuse to retain old keys indefinitely.
7. **Compromises demand emergency response**, not mechanically extending normal dual-verify/decrypt windows.
8. **Immutable key IDs, AAD, context, tenant boundaries, IAM, and key usage attributes** must hold across every phase.
9. **Caches, concurrency, retries, multi-region setups, and offline consumers** govern transition timelines and safety.
10. **Never destroy an old key without a dependency inventory, historical verification/decrypt tests, and DR approval.**
11. **Rollback is valid only when the old key stays safe and policy permits**; artifacts issued under the new key still require handling.
12. **Auditing and negative tests** must prove new operations use the new version, old write paths are blocked, and data remains recoverable.

A solid rotation process answers not just **"did we switch to the new key?"** but **"who still uses the old key and why, which data still depends on it, when can it be retired, and what evidence proves the system remains secure?"**

### Foundational References

- **NIST SP 800-57 Part 1**, *Recommendation for Key Management* — cryptoperiods, originator-/recipient-usage periods, key lifecycle, and protection.
- **NIST SP 800-130**, *A Framework for Designing Key Management Systems* — organizing policy, key custody, rotation, and responsibilities.
- **NIST SP 800-53 Rev. 5**, *Security and Privacy Controls for Information Systems and Organizations* — access control, configuration management, auditing, and system integrity.
- **NIST SP 800-38D**, *Recommendation for Block Cipher Modes of Operation: GCM and GMAC* — AEAD, nonces, and safety limits.
- **NIST SP 800-38F**, *Recommendation for Block Cipher Modes of Operation: Methods for Key Wrapping* — key wrap/KWP and DEK protection.
- **FIPS 140-3**, *Security Requirements for Cryptographic Modules* — module security boundaries, key attributes, and usage.
- **RFC 7515**, *JSON Web Signature (JWS)* — signatures, protected headers, and `kid` selector.
- **RFC 7517**, *JSON Web Key (JWK)* — JWKS, key IDs, and trust mapping.
- **RFC 7519**, *JSON Web Token (JWT)* — token claims/`exp`/`aud`/`iss` and verifier responsibilities.
- **RFC 8446**, *The Transport Layer Security (TLS) Protocol Version 1.3* — TLS authentication and key schedules.
- **Java SE 17 JCA/JCE documentation**, `Signature`, `KeyPairGenerator`, provider APIs — Ed25519 and key handling.
- **OWASP Key Management Cheat Sheet** — lifecycle, rotations, DEK/KEK, grants, and auditing.
- **OWASP Cryptographic Storage Cheat Sheet** — envelope encryption, authenticated encryption, and key separation.
- **OWASP JSON Web Token Cheat Sheet** — token validation and common pitfalls.
- **OWASP Secrets Management Cheat Sheet** — credential rotation, secret delivery, and key material handling.
