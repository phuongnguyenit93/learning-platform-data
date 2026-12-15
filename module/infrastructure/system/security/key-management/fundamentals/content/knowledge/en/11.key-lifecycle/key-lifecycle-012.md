# Revoke key

> **Chapter:** Key lifecycle  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — Cryptographic Key Management Fundamentals

## 1. What is Revoke key?

**Revoke key** is the action of **terminating or withdrawing usage rights or trust in a cryptographic key**, within the scope and effective time defined by security policy. A key may be revoked because the **private/secret key was compromised**, the principal is no longer authorized, a certificate is no longer trusted, an algorithm is deprecated, or the system must stop accepting the key ahead of its planned lifetime.

In key management, **revocation is not merely deleting a database row or flipping a `status` label**. You must answer clearly:

1. **What target is being revoked?** An entire logical key, **a specific key version**, a certificate bound to a public key, a device PSK, or one principal's permissions?
2. **Which operations are disallowed?** `Encrypt`, `Decrypt`, `Wrap`, `Unwrap`, `Sign`, verifying new signatures, or everything?
3. **Effective from when, and across which systems?** KMS/HSM, applications, key registries, caching clients, gateways, backups, offline nodes?
4. **What must happen to prior data and sessions?** Ciphertexts, wrapped DEKs, historical signatures, TLS session/resumption secrets, or unexpired tokens?
5. **How is revocation enforcement verified?** Audits, negative tests, cache invalidation, monitoring legacy key usage?

**Core warning:** revocation **changes future permissions and trust**; it **cannot make someone who already copied a secret key forget its bytes**. If an attacker already holds the private key/DEK, changing metadata or disabling an API does not erase copies they possess. Hence, handling a compromised key may require **replacing keys, rewrapping or re-encrypting data, invalidating related sessions/credentials, and investigating impact**.

### Opening example

An invoice-issuing service signs with RSA-PSS via an HSM. Upon detecting potential exposure of the signing private key, security revokes `Sign` rights in the HSM, marks version `signing-v5` untrusted for new signatures, issues a new key/certificate, and notifies verifiers. **An old signature may still remain valid under historical verification policy if backed by trusted timestamp evidence**; conversely, a signature with `Signature.verify() == true` created after the incident is not automatically accepted.

## 2. Placing revocation in the key lifecycle

A lifecycle model normally spans: generate → provision → activate → use → retire/revoke → controlled retention or destroy. State names and APIs **differ across standards, KMS/HSMs, PKI, and applications**.

~~~mermaid
flowchart TD
    NEW[Generated / Created] --> PRE[Pre-active]
    PRE --> ACTIVE[Active]
    ACTIVE --> RETIRED[Retired / Deactivated]
    ACTIVE --> SUSP[Suspended: temporary pause]
    SUSP -->|Approved post-investigation| ACTIVE
    ACTIVE --> REVOKED[Revoked: withdraw rights / trust]
    SUSP --> REVOKED
    RETIRED --> REVOKED
    RETIRED --> DESTROY[Destroyed]
    REVOKED --> MIGRATE[Assess dependent data, evidence, sessions]
    MIGRATE --> DESTROY
~~~

The diagram is a **conceptual model**, not a mandatory state machine for every product. Once a secret is confirmed exposed, many policies treat revocation as **irreversible for that specific key material**, even if a provider exposes an `Enable` button to turn a KMS object back on.

### Distinguishing closely related actions

| Concept | Primary meaning | Key point to remember |
| --- | --- | --- |
| **Deactivate / retire** | Ends creating new protections with a key, usually planned | May still permit decrypting/unwrapping old data or verifying historical signatures |
| **Suspend** | Temporarily pauses due to risk/pending investigation | Can be restored after verification and approval |
| **Revoke** | Withdraws usage rights or trust in a key/certificate within policy scope | Requires coordinating consumers and verifying real enforcement |
| **Disable** | Turns off key usage per provider API | Does not automatically update client trust or revoke certificates |
| **Rotate** | Transitions from old key/version to new key | Does not necessarily invalidate old key immediately; must handle dependencies |
| **Delete / destroy** | Deletes/destroys key material per procedure | May permanently lose decrypt/restore capability if data is unmigrated |
| **Revoke principal access** | Withdraws one workload/user's permissions on a key | The key may stay Active for other legitimate principals |

**Rotation and revocation are not equivalent.** During routine rotation, the old key is not presumed compromised and can remain usable for decrypting old data; when a secret is compromised, you must assume adversaries may hold **copies of the key and collected ciphertexts**.

## 3. What is revoked: material, usage rights, or trust?

A mature design separates **three control layers**:

| Layer | Question | Examples |
| --- | --- | --- |
| **Key material** | Where do raw secrets/private keys still exist and remain accessible? | Keys in HSM, copies in RAM, backup files, offline devices |
| **Execution capability (use authorization)** | Who can still invoke `Sign`, `Decrypt`, `Unwrap`? | IAM policies, key policies, HSM partitions, secret stores, applications |
| **Trust / acceptance** | Do verifiers still accept the key/certificate/token? | CA revocation, trust stores, JWKS, registries, verifier caches |

For example, **KMS `DisableKey`** (if supported by the provider) can halt KMS operations yet **does not automatically remove a public key from another service's JWKS**. Conversely, removing a public key from JWKS makes verifiers reject newly signed JWTs yet **does not directly destroy the private key** inside the HSM.

### Key ID, version, and tenant scope

A logical key can contain multiple versions. If **only `key-v4` is exposed**, verify whether the provider/policy supports revoking that version independently or requires handling **the entire logical key**. Never rely on alias `current` as proof that all old records use the same version.

When deciding, specify:

- `keyId`, **version/fingerprint**, and algorithm.
- Owner, tenant, environment (production/staging), purpose.
- **Effective time** and trusted time basis.
- Disallowed operations and any approved exceptions.
- List of dependent systems, copies, data, and partners.

**Do not revoke an entire tenant or system merely because one service account lost authorization**, when isolating that exact principal suffices; conversely, do not narrowly revoke one key alias if the leaked secret is shared across multiple other systems.

## 4. When is key revocation required?

### 4.1. Private/secret key exposed or suspected exposed

This is an emergency: e.g., private key committed to Git, memory dump leaked, HSM token abused, a KMS principal hijacked, or a device holding a PSK lost. Classify **certainty levels**, yet do not wait for absolute proof when potential impact is severe.

Revoking future execution rights **does not fix data that already lost confidentiality**. If an adversary holds the secret key and ciphertexts, they can decrypt offline even after the app stops permitting decrypt API calls.

### 4.2. Principal no longer authorized

Employee departure, service decommission, IoT device retirement, or partner contract termination. You may need to **revoke the principal's access**, revoke device-specific certificates or PSKs, and invalidate sessions and tokens. **A valid shared KEK does not automatically need destruction** when only one principal loses access.

### 4.3. Key/certificate bound to wrong identity or scope

For example, a CA issues a certificate for the wrong hostname, a registry binds a public key to the wrong issuer, or a staging key is used accidentally in production. This is a **trust binding** failure requiring revoking recognition of the key and fixing provisioning, even if the private key itself was not confirmed leaked.

### 4.4. Algorithm, parameters, or device no longer meets policy

A new policy deprecates weak RSA sizes, legacy modes, or non-compliant HSMs. You can **deactivate/retire on schedule** and replace with a new key; only treat it as revocation if **withdrawing trust/usage urgently per policy** is genuinely needed. Do not equate normal cryptoperiod expiration with compromise.

### Quick decision matrix

| Scenario | Priority action | Additional considerations |
| --- | --- | --- |
| Routine rotation, no signs of exposure | Activate new key, retire old key from creating new data | Rewrap, retention, and old-data decryption |
| Suspected signing private key leak | Block `Sign`, check compromise, handle certificate/trust | Forged signatures, signing timestamps, verifier caches |
| DEK compromised | Stop using DEK, create new DEK | **Re-encrypt** data, already-exfiltrated ciphertexts |
| KEK compromised | Isolate `Wrap/Unwrap`, replace KEK | Wrapped DEKs may be decrypted; evaluate DEKs and ciphertexts |
| Service account hijacked | Revoke credentials/IAM, terminate sessions | Was key material or data exposed? |
| Device holding unique PSK lost | Revoke device PSK/certificate, block connections | Active sessions, tickets/resumption |
| Key past policy expiration | Stop new usage, plan retirement | Verification and recovery capability for old documents |

## 5. Step-by-step safe key revocation workflow

### Step 1 — Detect, classify, and scope

Gather required evidence: key ID/version, tenant, owner, key type, storage location, suspected exposure time, principals that used it, ciphertext/signature traces, and dependent services. **Never copy secrets into tickets, chats, or logs to illustrate an incident**.

Distinguish **suspected key material exposure** from **one user holding overly broad permissions**. The two cases require different responses. While full scope remains unclear, prioritize blocking **direct harm paths** at an appropriate breadth.

### Step 2 — Containment: block unauthorized use

- Disable unauthorized operations in KMS/HSM/secret manager, or revoke IAM/credentials of hijacked principals.
- Halt creating new ciphertexts/signatures with the risky key version.
- Revoke certificates, registry bindings, or trusted public key sets **if required by scope**.
- Invalidate related tokens/PSKs/sessions per protocol model, including resumption paths where needed.
- Preserve sufficient audit evidence without storing plaintext keys outside approved boundaries.

**Do not rush to permanently delete key material** while still needed for forensics or dependent data/backups, unless threat model and recovery plans dictate otherwise. **Immediate isolation** and **irreversible destruction** are two separate decisions.

### Step 3 — Revoke trust and propagate effective state

Send status updates to **verifiers, key registries, CA/PKI, gateways, CDNs, partners, and nodes** using the key. Distributed systems require explicit TTLs and invalidation paths. **Never claim system-wide revocation merely because one node's metadata table changed.**

When certificates are revoked, follow CA procedures and remember **not every client checks revocation status identically**. Under high risk, add blocking/rotation or application-layer mitigations.

### Step 4 — Generate replacement key and shift traffic

Generate a new key via appropriate entropy/KMS/HSM; assign least-privilege IAM, explicit key usage, and cryptoperiod. Publish new public keys/certificates via trusted channels when needed. Move the new key to Active only after verifying identity, scope, and compatibility.

**Never reuse the same suspected-compromised secret material under a new alias.** Rotation only changes secrets if compromised material is truly replaced.

### Step 5 — Assess old data: rewrap or re-encrypt?

Inventory encrypted records, wrapped DEKs, backups, snapshots, and copies that may have been collected. Choose actions based on **which key actually leaked**. Sometimes rewrapping DEKs suffices; other times you **must replace DEKs and re-encrypt data**. See Section 8 for details.

### Step 6 — Verify, monitor, and close incident

Run **negative tests**: `Sign/Encrypt/Unwrap` calls using the revoked key must be blocked per policy; verifiers must reject new signatures/tokens under untrusted keys. Check nodes across regions, caches, retry queues, offline clients, and batch schedules.

Audit **who decided, rationale, effective time, actions, test results, and unresolved exceptions**. Have triage and service rollback plans that **never reactivate a key confirmed compromised**.

~~~mermaid
flowchart TD
    A[Detect issue or revocation need] --> B[Identify key/version + scope]
    B --> C{Compromise risk?}
    C -->|Yes or cannot rule out| D[Containment / block dangerous ops]
    C -->|No, policy retirement| E[Stop new usage on schedule]
    D --> F[Revoke use + trust where required]
    E --> G[Prepare replacement key]
    F --> G
    G --> H[Switch key version / distribute new trust]
    H --> I{Old data and sessions depend on it?}
    I -->|Yes| J[Rewrap / re-encrypt / revoke tokens / preserve evidence]
    I -->|No| K[Verify enforcement]
    J --> K
    K --> L[Audit, monitor, and destroy per retention]
~~~

## 6. Revoking different key types: impacts vary sharply

| Key type | Revocation impact | What must be addressed |
| --- | --- | --- |
| **Symmetric DEK** | No longer used to encrypt/decrypt data per policy | If exposed, consider replacing DEK and **re-encrypting** ciphertexts |
| **KEK / wrapping key** | Blocks wrapping/unwrapping new or old DEKs per mode | Old wrapped DEKs, backups, rewrap capability; risk if KEK leaked |
| **RSA decryption private key** | Blocks new key transport/unwrap | Ciphertexts/wrapped DEKs sent to matching public key may be decrypted if attacker holds private key |
| **Digital signing private key** | Must not create newly trusted signatures or call `Sign` | Revocation distribution; old documents and timestamp evidence |
| **Public key/certificate** | Verifiers withdraw trust in identity–key binding | PKI/CRL/OCSP, caches, trust stores, certificate chains |
| **PSK/HMAC key** | Blocks authentication or creating new MACs with secret | Offline devices, shared holders of secret, messages/replay |
| **TLS session/resumption secret** | Connections or resumed sessions may no longer be accepted | Close sessions, ticket keys, resumption policy, validity bounds |
| **JWT signing key** | Verifiers must stop trusting new signatures under revoked key | JWKS caches, token lifetimes, `kid` claims, historical verification rules |

**There is no universal `revokeKey()` call guaranteed to resolve every row in this table.** For instance, revoking KMS permissions does not automatically make an IoT device stop trusting a locally stored PSK; replacing a TLS certificate does not invalidate JWTs signed with another key.

### 6.1. Compromised private signing key

A leaked RSA-PSS, ECDSA, or Ed25519 private key lets adversaries **create mathematically valid signatures** with that key. Revocation must address both **new-signing capability** and **verifier trust**, not merely placing the private key in a "revoked" folder.

What you cannot do is "revoke" stored signature bytes so `Verify` automatically returns false; verification math will still return true under the corresponding public key. **Trust decisions** must weigh key/certificate state, context, policy, and timestamp evidence.

### 6.2. Protocol secrets

An exposed PSK can impact multiple sessions, especially when shared across devices. With key-agreement protocols providing forward secrecy via (EC)DHE, **subsequent** leakage of a long-term authentication key does not necessarily expose recorded past traffic; however, **PSK-only**, session tickets/resumption, and compromised endpoints carry different risk models.

Revoking a PSK may require **re-provisioning secret material to every participating party**, not just changing an environment variable on a gateway.

## 7. X.509 certificate revocation: CRL, OCSP, and historical verification

In PKI, an **X.509 certificate** binds a public key to an identity/attributes and is signed by a CA. **Certificate revocation** is the CA or relevant trust mechanism announcing that a certificate is no longer recognized **prior to its planned expiration**, within policy scope.

### 7.1. CRL and OCSP

| Mechanism | Meaning | Practical limitations |
| --- | --- | --- |
| **CRL (Certificate Revocation List)** | List of revoked certificates signed and published by the CA | Freshness depends on issuance cycle and caching; clients must fetch/check properly |
| **OCSP (Online Certificate Status Protocol)** | Querying certificate status from an authorized responder | Subject to network errors, latency, caching; policies vary on unknown status |
| **OCSP stapling** | Server attaches valid OCSP response during handshake when supported | Does not replace client checking trust chain, identity, and policy |
| **Short-lived certificate** | Shrinks exposure window via short validity lifetimes | Requires automated issuance/deployment; does not replace full incident management |
| **Trust-store / registry update** | Removing a trust anchor/binding or approved key | Requires updating clients and caches; can impact multiple systems |

Verification reliability depends on **recipient policy**: chaining to an approved trust anchor, hostname/identity, validity, key usage/EKU, algorithm, and required revocation checks. **Never assume every Java app enables revocation checks automatically across all `X509Certificate` paths**; PKIX/OCSP/CRL policies must be configured and tested in real environments.

### 7.2. Revoking a certificate does not delete the private key

A certificate can be revoked while the private key still sits in an HSM, file, backup, or device. You must revoke **key-material usage permissions** and update related trust channels depending on the threat model. Conversely, deleting the private key **does not notify verifiers** that the certificate is untrusted.

### 7.3. Historical signatures and signing time

A digital signature on an invoice created before certificate revocation **may** remain acceptable under historical verification policy, yet cannot be proven solely from a signer-written `signedAt` field. The system may require:

- A **trusted timestamp** or equivalent time evidence.
- Certificate chain, CRL/OCSP status at the relevant milestone, and long-term verification policy.
- Actual compromise timestamp or incident awareness/recording time, if different.
- Rules for evaluating signatures once certificates expire, are revoked, or algorithms weaken.

**Cryptographic `Verify = true` is not a legal or business conclusion.** Mathematical validity, identity binding, certificate status, and signing authorization must be separated.

## 8. DEKs, KEKs, and envelope encryption during revocation

In **envelope encryption**, the application uses a **DEK** to encrypt data with AEAD such as AES-GCM or ChaCha20-Poly1305, then protects the DEK with a **KEK** in KMS/HSM or an approved wrapping mechanism.

~~~mermaid
sequenceDiagram
    participant Ops as Security team
    participant App as Application
    participant KMS as KMS/HSM
    participant DB as Data store
    Ops->>KMS: Lock usage rights of old KEK per incident
    Ops->>KMS: Create new KEK + tight policy
    Ops->>App: Stop new writes under old key version
    App->>DB: List wrapped DEKs depending on old key
    DB-->>App: Ciphertext + wrapped DEK + keyId/version
    App->>KMS: Unwrap old DEK via approved workflow
    KMS-->>App: DEK if policy/workflow allows
    App->>KMS: Rewrap DEK under new KEK or replace DEK
    App->>DB: Update metadata and ciphertext when needed
    Ops->>App: Test decrypt/restore and negative tests
    Ops->>KMS: Close/destroy old key once approved criteria met
~~~

**The diagram illustrates a controlled migration plan.** If the KEK is confirmed compromised, **unwrapping with the old KEK must be treated as a special incident-recovery operation**, never reopening broad permissions casually. KMS/HSM may not natively support direct rewrapping or decrypt-only states; actual capabilities depend on the provider.

### Rewrap vs. re-encrypt

| Action | What changes? | When might it suffice? |
| --- | --- | --- |
| **Rewrap DEK** | Keeps DEK and ciphertext unchanged; rewraps DEK under new KEK | Routine KEK rotation **with no DEK compromise**, per policy |
| **Re-encrypt with new DEK** | Decrypts old data and re-encrypts with new DEK and fresh nonce/tag | Old DEK compromised or need to eliminate dependency on it |
| **Change alias/key ID only** | Changes config pointer, **does not change key bytes** | Never resolves compromise of secret material |
| **Destroy KEK** | Eliminates ability to use KEK material (per platform guarantees) | Only after handling dependent data/backups or intentional approved crypto-erasure |

**Critical example:** if an attacker already obtained **the old KEK and a copy of old wrapped DEKs**, rewrapping live records under a new KEK **does not erase** the wrapped DEKs held by the attacker. They can still recover the **old DEK** and decrypt **collected old ciphertexts**. Therefore, if the attacker may have captured both KEK and wrapped DEKs, inspect scope across DEKs, ciphertexts, and backups and consider **new DEKs + re-encrypt**, recognizing that already-read data cannot regain confidentiality.

### Do not overlook AEAD metadata

During migration, preserve or accurately update **algorithm/version, key ID/version, nonce/IV, authentication tag, AAD, and tenant–record bindings**. Never re-encrypt using the **same `(key, nonce)` pair** for AES-GCM/ChaCha20-Poly1305. Never allow attacker-controlled metadata to pick an arbitrary KEK or tenant before checking permissions.

## 9. KMS/HSM: revocation must be enforced at the right layer

Every KMS/HSM has its own API and state machine. Some provide `Enabled/Disabled`, pending deletion, key versions, aliases, and separate IAM. **Never assert that `Disable` always blocks only encrypt while allowing decrypt**: many platforms reject **all cryptographic operations** on a disabled key.

To design safe revocation:

1. **Identify real provider key states** and how they differ from application lifecycle states.
2. **Revoke specific IAM/principal permissions** if the incident only involves usage authorization; do not recklessly destroy a shared KEK serving legitimate principals.
3. When **key material is exposed**, assess external copies, data/backups, and alternative usage paths.
4. Implement **operation-level policy** if `DECRYPT_OLD` is needed during migration, without assuming every product supports that mode natively.
5. Apply **least privilege and separation of duties**: authority to decide revocation, edit policies, sign/decrypt, and delete keys must not sit unchecked in one role.
6. Track **actual key ID/version**, not just logical aliases or key names.

### Is crypto-erasure the same as revoke?

**Cryptographic erasure** eliminates the ability to recover the key needed to decrypt data, assuming no uncontrolled key copies remain and data is readable only via that key. It **is not synonymous** with `Revoke` or `Disable`: revocation withdraws rights/trust, whereas crypto-erasure aims at **making decryption impossible**.

If DEKs/KEKs survive in backups, snapshots, exports, or copied RAM, do not claim crypto-erasure completed merely because one KMS object was deleted. Conversely, destroying a key before checking retention can cause **irreversible loss of valid data**.

## 10. Caches, TOCTOU, and distributed systems

Revoking validity on one node before propagating to others creates an **unauthorized acceptance window**. That is why revocation requires both **control plane** and **data plane**.

### Failure example

~~~text
10:00:00  Security writes key-v3 = REVOKED in registry.
10:00:01  Gateway A receives the event and denies usage.
10:00:02  Gateway B still caches ACTIVE state for 10 minutes.
10:00:03  Gateway B keeps accepting JWT/PSK/key-v3.
10:10:02  Gateway B's cache expires; revocation finally takes effect at B.
~~~

Security depends not just on **when the DB records `REVOKED`**, but on **when every security decision point actually stops accepting it**. For high-risk permissions, consider:

- **Versioned revocation events** and active cache invalidation with replay/acknowledgement.
- **Short TTLs**, refresh mechanisms, or consulting the authoritative policy source for sensitive actions.
- **Deny on stale policy** when risk is high and fail-closed is required; plan availability accordingly.
- **Enforce at execution points** (KMS/HSM, signing APIs, validators) rather than only in the UI.
- **Check multiple regions**, offline nodes, batch workers, retry queues, and session/ticket caches.
- **Measure revocation propagation latency**: from decision until all controlled consumers confirm.

### TOCTOU: checking rightly at the wrong time

**TOCTOU (time-of-check to time-of-use)** happens when an app checks that a key is Active at time A, yet before `Sign` or `Decrypt` runs, the key is revoked at time B. If the app trusts a cached decision, the command bypasses policy.

The preferred fix is **enforcing policy directly at the cryptographic operation boundary** or via a trusted service verifying state/permissions right at execution time. Java-side checks help UX, yet **never replace KMS/HSM authorization or verifier trust policies**.

### Fallback paths must never downgrade security

When the registry/KMS is unavailable, avoid silently falling back to an **old revoked key** or **accepting signatures without revocation checks** to keep the service up. Fail-open/fail-closed rules must be decided upfront per transaction type and risk. For high-impact actions, **fail closed** is normally the prudent choice.

## 11. Java 17 example: policy gate for revoked keys

The example below models an **operation authorization decision before calling KMS**, using `KeyState`, `Operation`, validity timestamps, and `policyRevision`. The program intentionally **rejects all live operations when `REVOKED` or `SUSPENDED`**, while a `RETIRED` key may perform **legacy unwrapping** during its recipient-usage period if policy permits.

**This is a policy-layer demo, not a cryptographic library, performs no real `Encrypt/Decrypt`, and has no identity authorization system.** Production KMS/apps must still enforce state at execution time, validate owner/tenant, principal permissions, and authoritative policy revision. Verifying historical signatures is a **separate trust problem** and is not automatically authorized merely via the `UNWRAP_OLD` example.

~~~java
import java.time.Instant;
import java.util.EnumSet;
import java.util.Set;

public final class RevokeKeyPolicyDemo {
    enum State {
        PRE_ACTIVE, ACTIVE, SUSPENDED, RETIRED, REVOKED, DESTROYED
    }

    enum Operation {
        ENCRYPT_NEW, WRAP_NEW, SIGN_NEW, UNWRAP_OLD
    }

    record KeyPolicy(
            String keyId,
            String version,
            State state,
            Instant activatedAt,
            Instant newUseUntil,
            Instant oldUseUntil,
            Instant revokedAt,
            long policyRevision,
            Set<Operation> allowedOps) {
        KeyPolicy {
            if (keyId == null || keyId.isBlank()
                    || version == null || version.isBlank()
                    || state == null || activatedAt == null
                    || newUseUntil == null || oldUseUntil == null
                    || !activatedAt.isBefore(newUseUntil)
                    || newUseUntil.isAfter(oldUseUntil)
                    || policyRevision < 1 || allowedOps == null) {
                throw new IllegalArgumentException("Invalid key policy");
            }
            allowedOps = Set.copyOf(allowedOps);
        }
    }

    static boolean mayUse(KeyPolicy key, Operation op, Instant now) {
        if (key == null || op == null || now == null
                || !key.allowedOps().contains(op)
                || now.isBefore(key.activatedAt())) {
            return false;
        }
        // Revocation takes precedence over permissions and cryptoperiod.
        if (key.state() == State.REVOKED
                || key.state() == State.SUSPENDED
                || key.state() == State.DESTROYED
                || key.state() == State.PRE_ACTIVE
                || (key.revokedAt() != null
                    && !now.isBefore(key.revokedAt()))) {
            return false;
        }

        return switch (op) {
            case ENCRYPT_NEW, WRAP_NEW, SIGN_NEW ->
                    key.state() == State.ACTIVE
                    && now.isBefore(key.newUseUntil());
            case UNWRAP_OLD ->
                    (key.state() == State.ACTIVE
                        || key.state() == State.RETIRED)
                    && now.isBefore(key.oldUseUntil());
        };
    }

    public static void main(String[] args) {
        Instant start = Instant.parse("2026-12-01T00:00:00Z");
        Instant endNew = Instant.parse("2027-03-01T00:00:00Z");
        Instant endOld = Instant.parse("2027-09-01T00:00:00Z");
        Instant incident = Instant.parse("2027-01-20T12:00:00Z");
        Set<Operation> ops = EnumSet.allOf(Operation.class);

        KeyPolicy active = new KeyPolicy(
                "customer-kek", "v7", State.ACTIVE,
                start, endNew, endOld, null, 21, ops);
        KeyPolicy retired = new KeyPolicy(
                "customer-kek", "v7", State.RETIRED,
                start, endNew, endOld, null, 22, ops);
        KeyPolicy revoked = new KeyPolicy(
                "customer-kek", "v7", State.REVOKED,
                start, endNew, endOld, incident, 23, ops);

        Instant duringActive = Instant.parse("2027-01-15T00:00:00Z");
        Instant afterRotation = Instant.parse("2027-04-01T00:00:00Z");
        Instant afterIncident = Instant.parse("2027-01-21T00:00:00Z");

        if (!mayUse(active, Operation.WRAP_NEW, duringActive)) {
            throw new AssertionError("Valid active key rejected");
        }
        if (mayUse(retired, Operation.WRAP_NEW, afterRotation)) {
            throw new AssertionError("Retired key created new protection");
        }
        if (!mayUse(retired, Operation.UNWRAP_OLD, afterRotation)) {
            throw new AssertionError("Expected controlled old-data access");
        }
        if (mayUse(revoked, Operation.UNWRAP_OLD, afterIncident)
                || mayUse(revoked, Operation.SIGN_NEW, afterIncident)) {
            throw new AssertionError("Revoked key was accepted");
        }
        if (mayUse(active, Operation.WRAP_NEW, endNew)) {
            throw new AssertionError("Cryptoperiod boundary failed");
        }
        System.out.println("Revoke key policy checks passed");
    }
}
~~~

### Explaining limitations of the code

1. **Deny by default:** `REVOKED`, `SUSPENDED`, `DESTROYED`, or `PRE_ACTIVE` are blocked; only permitted states reach operation branches.
2. **`revokedAt`** models effective time, yet the demo treats `State.REVOKED` as a **current blocking directive**, even when simulating past timestamps. Checking historical signatures requires **time-indexed state records and trust evidence**, not this function.
3. **`policyRevision`** represents policy version, yet the demo **does not verify latest revision against a registry**. Production must prevent stale caches and revision rollbacks.
4. **`UNWRAP_OLD` when `RETIRED`** is only valid if **actual provider and policy allow it**; using a confirmed compromised key needs a separate incident response workflow.
5. **Never use client-supplied clocks** for security decisions. Trusted time sources and timezone/clock-skew rules are required.
6. **Do not create bypass paths:** local check code does not replace KMS/IAM permissions, key usage, or tenant data ownership checks.

## 12. Revocation events and auditing

A revoke command needs enough info to reconcile the entire system. The sample metadata below **contains no key material** and is illustrative only:

~~~json
{
  "eventType": "KEY_REVOKED",
  "keyId": "customer-kek",
  "keyVersion": "v7",
  "reason": "SUSPECTED_COMPROMISE",
  "effectiveAt": "2027-01-20T12:00:00Z",
  "policyRevision": 23,
  "scope": "production/customer-data",
  "blockedOperations": ["ENCRYPT", "WRAP", "UNWRAP"],
  "changeTicket": "SEC-1234"
}
~~~

In production, events require **identity of the deciding human/automation, approvals, trusted timestamps, source of truth, event integrity/authentication**, and controlled replay mechanisms. Never trust an unauthenticated event that could be forged to disable keys system-wide.

### What should audits answer?

| Question | Minimum data to include |
| --- | --- |
| Who revoked? | Principal, role/approvals, change/incident ID |
| Which key was revoked? | Key ID, version, algorithm, owner, environment |
| When? | Decision time, effective time, when each consumer received it |
| Why? | Reason code, evidence/assessment without leaking secrets |
| What was blocked? | Operations, principals, trust bindings, KMS/HSM actions |
| What is the blast radius? | Tenants, services, backups, wrapped DEKs, sessions, verifiers |
| Was it verified? | Negative-test outcomes, propagation lag, cache versions |
| What remains unresolved? | Offline clients, data needing re-encrypt, time-bounded exceptions |

Audits must restrict access; **never log raw DEKs, private keys, PSKs, access tokens, passwords, or plaintext**. Appropriate key IDs/versions/fingerprints can correlate events without disclosing secrets.

### Useful monitoring metrics

- Requests for `Sign/Encrypt/Unwrap` still targeting a **revoked key**.
- Latency from revoke event until **all consumers acknowledge**.
- JWT/certificate verification failure rates after rotating keys/trust.
- Count of records/backups still depending on the revoked KEK/DEK.
- Sessions/tokens/tickets still usable post-incident.
- Open exceptions or emergency actions not yet closed.

## 13. Real-world scenario: revoking keys after losing HSM access control

A payment platform uses a **private key signing payment orders** in an HSM and a **KEK** protecting DEKs for customer data. A service account holding signing and unwrapping rights shows signs of compromise.

**Phase 1 — Containment:**

1. Disable credentials and sessions of the compromised service account; revoke related IAM/KMS permissions.
2. Determine **potential private key/KEK exposure vs. API abuse only**. Even if key material is non-exportable—which alters the risk model—it **does not rule out forged signatures or unauthorized decryption via API while the attacker held access**.
3. Temporarily block harmful operations; preserve HSM/KMS and application evidence safely.

**Phase 2 — Signing key:**

1. Create a new signing key pair inside an approved protection boundary; update public key/certificate via trusted source.
2. Reject **new payment orders** signed with the old key per policy; inspect verifier caches and transaction queues.
3. Reconcile signatures from the affected window against approval logs, business data, and time evidence. Never assume `verify=true` means the transaction was authorized.

**Phase 3 — Encrypted data:**

1. List affected wrapped DEKs; determine whether the KEK truly leaked or the attacker only invoked the `Unwrap` API.
2. If KEK/DEKs leaked or ciphertexts risk decryption, evaluate replacing DEKs and **re-encrypting** appropriate data instead of merely swapping aliases.
3. Verify readability of data/backups under the new key version; never delete old keys without verification while valid data still depends on them.

**Phase 4 — Verification and recurrence prevention:**

1. Run negative tests on old sign/unwrap rights; confirm application regions and clients updated.
2. Enforce **separation of duties**: signing services do not simultaneously hold broad data decryption rights; restrict tenant scopes.
3. Alert on anomalous `Sign` or `Unwrap` spikes; audit by key ID/version and principal without logging sensitive payloads.

**Scenario conclusion:** revoking an account's permissions, revoking trust in a signing key, and replacing a KEK/DEK are **three distinct groups of actions**. Choosing the exact scope governs both security and service recoverability.

## 14. Common mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Setting `status=REVOKED` in DB and calling it done | KMS/clients still accept the old key | Check enforcement, propagate state, run negative tests |
| Deleting key immediately on suspected leak | May permanently lose ciphertexts and backups | Contain first, assess dependencies, approve destruction |
| Rotating alias while keeping leaked key bytes | Attacker still holds the secret | Generate fresh material, handle copies and affected ciphertexts |
| Revoking certificate without blocking `Sign` | Private key can keep signing | Address both trust and execution capability at the signer |
| Disabling key in KMS while JWKS cache still trusts public key | Verifiers keep accepting tokens/signatures | Update registry/caches and verify issuer/policy |
| Only rewrapping DEKs after old KEK was stolen | Collected old wrapped DEKs remain decryptable | Evaluate replacing DEK/re-encrypting and exposed data |
| Treating compromised DEK as safe after IAM revoke | Adversary holding raw DEK decrypts offline | Replace DEK, re-encrypt, and run incident response |
| Conflating expiration, retirement, and compromise | Premature deletion or trusting dangerous keys | Decision matrix by reason, time, and key type |
| Ignoring recipient period / backups | Cannot restore data | Inventory dependencies, rewrap/restore before destruction |
| Accepting `Verify=true` for post-compromise signatures | Trusts attacker-forged signatures | Check key trust, timing, permissions, and evidence |
| Thinking CRL/OCSP syncs instantaneously to all verifiers | Clients may cache or skip checks | Revocation policy, propagation, and supplemental controls |
| Using stale cached ACTIVE decisions | TOCTOU and revocation bypass | Revalidate near execution, revisions, and cache invalidation |
| Falling back to old key on KMS errors | Bypasses revocation | Fail-closed matching risk level |
| Logging private keys/DEKs as evidence | Widens secret leakage incident | Log only safe metadata, restrict audit access |
| Deleting historical public keys/certs without preserving evidence | Cannot check old signatures per policy | Retain key bindings, certificate chains, timestamps/OCSP-CRL as needed |

## 15. Revoke key implementation checklist

- [ ] Identified **key ID/version**, algorithm, owner, tenant, environment, and purpose?
- [ ] Separated **revoking principal permissions**, **key usage**, and **trust in public keys/certificates**?
- [ ] Reason is retirement, suspected compromise, confirmed compromise, or wrong trust binding?
- [ ] Blocked harmful usage paths at KMS/HSM/signer/app **before** waiting for all caches to expire?
- [ ] Have a plan for distributing authenticated revoke events, version/TTL, and handling offline nodes?
- [ ] For digital signatures/PKI, have CA revocation, CRL/OCSP, key usage, and historical verification policies?
- [ ] For JWT/JWKS, have refresh mechanisms, `kid` scoped to right issuer, and handling of unexpired tokens?
- [ ] Assessed PSKs, session resumption, TLS tickets, and live sessions if incident involves protocols?
- [ ] Evaluated ciphertexts, wrapped DEKs, backups, snapshots, and potentially collected copies?
- [ ] Distinguished **rewrap** on KEK-only rotation from **re-encrypt** when DEK risks exposure?
- [ ] Replacement key generated in trusted entropy/KMS/HSM with exact purpose and IAM?
- [ ] Never reactivating raw keys confirmed compromised simply for rollback?
- [ ] Executed **negative tests**: revoked operations must deny at all required enforcement points?
- [ ] Verified valid data readability and backup restores per retention policy?
- [ ] Audits include decision-maker, timestamp, revision, scope, outcomes, and exceptions; **contain no secrets**?
- [ ] Have incident closure workflow, post-revoke monitoring, and appropriate key-material destruction schedule?

## 16. Self-check questions

**1. Is Revoke key the same as deleting key bytes from everywhere?**  
No. Revoke withdraws usage rights or trust per policy. Key bytes may remain in HSM, RAM, backups, or attacker copies; deletion/destruction is a separate action.

**2. How do rotation and revocation differ?**  
Rotation swaps keys/versions on schedule or for risk mitigation; revocation withdraws rights or trust in a key. Routine rotation may retain decrypt-old, whereas compromise requires stricter handling.

**3. If a signing private key leaks, is turning off the `Sign` API enough?**  
No. You must handle verifier trust, certificates/key registries, potentially forged signatures, and related sessions and caches.

**4. Why might rewrapping DEKs not fix a KEK compromise?**  
Because the attacker may already hold the old KEK and old wrapped DEKs. They can still recover DEKs to decrypt collected ciphertexts. Consider replacing DEKs and re-encrypting.

**5. Can an old signature be verified after a certificate is revoked?**  
Possibly under historical policy if backed by trusted evidence on signing time, certificate status, and other conditions. `Verify=true` alone is insufficient for acceptance.

**6. Why can deleting a key cause data loss?**  
Because old ciphertexts/backups may only be decryptable or unwrappable with that exact key version. Dependencies must be inventoried and handled before destruction unless intentional crypto-erasure is approved.

**7. Does successful revocation in KMS guarantee JWT verifiers reject old signatures?**  
No. JWKS caches and verification logic have independent lifecycles; trust/claims must be updated and tested across all verifiers.

**8. With an exposed PSK, can you simply rotate the PSK on the server?**  
Not necessarily. Devices/clients holding the PSK must rotate via a secure procedure; sessions/tickets may need invalidation and offline clients handled.

**9. Why might a `REVOKED` decision from cache be insufficient?**  
Because caches can be stale or rolled back, creating a TOCTOU window. Enforcement at key usage points, policy revisions, and invalidation mechanisms are needed.

## Key takeaway

**Revoke key means withdrawing usage permissions or trust for a cryptographic key within a defined scope.** It differs from **rotation, suspension, deactivation, and destruction**, and **does not erase key copies already captured by adversaries**. A sound workflow must **identify key/version and scope, block execution, revoke trust, provision replacement keys, handle dependent ciphertexts/signatures/PSKs, verify propagation, and audit**. For **DEKs/KEKs**, distinguish **rewrap** from **re-encrypt**; for digital signatures, separate **cryptographic verification** from **trust policy, revocation, and time evidence**. Coordinating **symmetric/asymmetric cryptography, KMS/HSM, envelope encryption, IAM, cryptoperiods, key lifecycle, and auditing** ensures key revocation truly protects data instead of merely flipping a status label.
