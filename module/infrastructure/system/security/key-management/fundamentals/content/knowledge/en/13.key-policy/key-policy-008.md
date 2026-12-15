# Revocation policy — Cryptographic key revocation policies

## 1. What is a revocation policy and why is it needed?

**Revocation policy** defines **when, by whom, upon what evidence, and through which mechanisms a system must stop using or trusting a cryptographic key**. The policy also specifies **impact scope, effective timing, how relying parties are notified, key replacement workflows, verification checks, and audit evidence retention**.

For example, a Java system uses a private signing key inside an HSM to sign tokens. When a service account holding **Sign** permission is discovered compromised, the security team must block minting new tokens, audit previously signed tokens, and ensure verifiers enforce the revocation decision. **Merely flipping a key state in a database table does not automatically make APIs and caches stop trusting that key.**

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, revocation policy belongs to the **Key policy** chapter: key protection must span the full lifecycle **generation, provisioning, storage, usage, rotation, revocation, and destruction**, tying together symmetric cryptography, asymmetric cryptography, digital signatures, **KMS/HSM, envelope encryption, access control, and auditing**. Revocation is a security decision with direct consequences for **confidentiality, integrity, authenticity, and availability**.

> **Principle:** **Revoking trust or usage permissions does not mean deleting key material.** An exposed key does not become secret again when disabled; a revoked certificate does not instantly inform every verifier. Policy must specify **which actions are truly blocked and what evidence proves enforcement took effect**.

## 2. Which objects can be revoked?

The term **revocation** spans multiple system layers. Define the **target object and enforcement boundary** before designing APIs or procedures.

| Target | What is being revoked? | Common mechanisms | What must not be assumed |
| --- | --- | --- | --- |
| **Symmetric DEK** | Permission to Encrypt/Decrypt with a DEK or trust that DEK remains safe | Policy gate, permission revocation, disabling key wrapper, replacing DEK | Disabling KEK does not erase plaintext DEK copies |
| **KEK / root key** | Wrap/Unwrap permission or trust in the key hierarchy | KMS/HSM IAM, key policy, disable/retire, migration | Rewrapping does not restore secrecy of leaked DEKs |
| **Private signing key** | Sign permission and trust in new signatures | Block Sign, revoke corresponding cert/public key, switch signer | Non-exportable does not eliminate Sign API abuse |
| **X.509 certificate** | Trust in a certificate under PKI policy | CRL, OCSP, or system-enforced certificate status mechanisms | Disabling server private key does not automatically update all clients |
| **JWK/JWKS verification key** | Acceptance of token signatures by issuer, key ID, and policy | Update trusted key set, cache refresh/invalidation, token revocation policy | Removing a JWK from an endpoint does not instantly clear verifier caches |
| **MAC/HMAC key** | Permission to create/accept tags from a shared secret | Halt Generate/Verify, rotate secret and key ID, update both sides | Any party holding the old key can still compute mathematically valid tags |
| **Pepper** | Permission to use secret in password hashing | Block/migrate pepper version, require password resets as needed | Cannot recompute all verifiers under a new pepper from one-way hashes |
| **API grant/credential** | An identity's permission to call KMS/HSM | Revoke IAM grant/role/session/token | Revoking credentials does not mean key bytes were erased |
| **Trust anchor / CA key** | Trust in a certificate or signature issuer | Update truststores, PKI incident process, distribute new trust | Not every client updates trust anchors instantaneously |

### 2.1. Revoking a key vs. revoking a credential

Suppose the **DEK** remains safe, yet a workload token with KMS Decrypt access leaks. You may need to **revoke the principal/session/grant** immediately, investigate which records were accessed, and assess whether the DEK needs replacement. This is a **key usage abuse** incident, not automatic proof that DEK bytes were exfiltrated.

Conversely, if a **raw DEK** was pushed to a public repository, revoking IAM **is not enough**: anyone holding the key and ciphertext can decrypt outside KMS. In that case, evaluate **replacing the DEK and re-encrypting the data**.

### 2.2. Revoking a signing key vs. checking historical signatures

Private signing keys execute **Sign**; public verification keys execute **Verify**. Revoking new signing rights may need immediate action. For **historical signatures**, acceptance depends on **trusted signing timestamps, document type, revocation reason, and evidence policy**. Never assume all past signatures are automatically valid—or automatically forged—solely from current key state.

## 3. Distinguishing revocation from suspension, rotation, expiry, and destruction

| Concept | Objective | Reversible? | Key point |
| --- | --- | --- | --- |
| **Suspension/disable** | Temporarily block operations on suspicion or maintenance | Possibly, per policy | Typically a containment measure; does not erase material |
| **Retirement/deactivation** | Stop using for new tasks per plan | May permit historical read/verify | Does not imply the key leaked |
| **Expiry** | End validity at a scheduled time | Often requires issuing/rotating version per policy | Expiry does not prove compromise |
| **Rotation** | Move to a new key and shift dependencies | Old key may stay conditionally usable temporarily | Cannot neutralize stolen copies of the old key |
| **Revocation** | Withdraw trust/permissions on a key per policy | Depends on cause; usually non-recoverable once confirmed compromised | Must propagate to every component deciding key acceptance |
| **Destruction** | Destroy key material within managed scope | Potentially irreversible | Must inventory ciphertexts, backups, DR, and recovery needs |
| **Compromised** | Security status: key or key usage rights breached | Must never auto-revert to trusted | Can trigger revoke, disable, rotate, and destroy per playbook |

**A single key record can be both compromised and disabled simultaneously.** Having only one `status` field with no history risks losing **why** the key was disabled.

### 3.1. Policy-driven state machine

~~~mermaid
stateDiagram-v2
    [*] --> PRE_ACTIVE: Generate and approve
    PRE_ACTIVE --> ACTIVE: Activate per key policy
    ACTIVE --> SUSPENDED: Suspicion / urgent request
    SUSPENDED --> ACTIVE: False positive + approval
    ACTIVE --> RETIRED: Expiry / planned rotation
    ACTIVE --> REVOKED: Breach / loss of trust
    SUSPENDED --> REVOKED: Incident confirmed
    RETIRED --> REVOKED: Compromise discovered on old key
    RETIRED --> DESTROYED: Dependencies & retention cleared
    REVOKED --> DESTROYED: Post-containment/migration
~~~

**This is not a standard state list for any specific KMS.** A KMS may only offer Enabled/Disabled/Pending deletion; applications must map **security status**, **lifecycle state**, and **actual provider API state** explicitly.

## 4. What triggers a revocation policy?

A good policy defines **triggers**, **urgency levels**, and **interim actions when evidence is still incomplete**. Never wait for 100% forensic certainty if an ongoing incident permits forging signatures or reading sensitive data unauthorizedly.

| Trigger | Example | Initial response to consider |
| --- | --- | --- |
| **Key material exposure** | Private key committed to Git, DEK found in leaked logs | Isolate permissions, halt old key use, investigate, prepare replacement |
| **Cryptographic API abuse** | HSM logs Sign/Unwrap from compromised principal | Revoke credentials/grants, pause affected operations, audit activity logs |
| **Trust/key substitution** | Truststore or JWKS public key changed without approval | Restore trusted source, block suspicious new key, audit accepted signatures |
| **Loss of partner control** | Partner reports MAC key leak, key-holding employee departs | Revoke related secrets/permissions and provision new keys |
| **Algorithm/parameter flaw** | Weak DH group or RSA key violates policy | Plan migration, stop issuing new uses per risk severity |
| **Protocol misuse** | AES-GCM nonce reused under same DEK | Halt Encrypt under affected DEK, audit ciphertexts, replace key and handle data |
| **Expiry or end of purpose** | Certificate expired, tenant contract ended | Deactivate/retire on schedule; mark compromised only with basis |
| **Legal/governance mandate** | Organization ceases trusting a CA or signer | Issue trust policy decision, distribute, and confirm enforcement |

### 4.1. Suspicion is not final proof

For example, an anomaly alert does not yet prove a private key was exfiltrated. Yet policy may mandate **immediately suspending Sign permission** to curb damage. After investigation:

- If false positive: restore via an approved workflow preserving full audit trails.
- If compromise confirmed: **revoke** and remediate dependent material/keys.
- If evidence is inconclusive: record uncertainty and decide based on risk, rather than dismissing alerts just because logs are incomplete.

Separate **evidence status** (suspected/confirmed) from **enforcement state** (active/suspended/revoked) for accurate operations.

## 5. Minimum components of a revocation policy

A revocation policy cannot be a one-liner like "revoke keys if leaked." Include at minimum:

1. **Scope:** Key types, owners, tenants, environments, regions, algorithms, purposes, and relying parties.
2. **Triggers and severity:** Events prompting suspend/revoke and urgency classification rules.
3. **Authority:** Who may report incidents, order containment, and approve irreversible actions.
4. **Effective time:** When the decision takes effect; distinguish suspected exposure time, decision time, and actual KMS/PKI enforcement time.
5. **Usage semantics:** Which operations are blocked: Encrypt, Decrypt, Wrap, Unwrap, Sign, Verify, GenerateMac, or Export.
6. **Propagation:** Which systems must receive decisions, TTLs/caches, IAM grants, truststores, JWKS, CRL/OCSP, DR, and backups.
7. **Migration:** Replacement keys, dependent DEKs/KEKs, rewrap/re-encrypt, active tokens/signatures, and recovery paths.
8. **Failure behavior:** If key status cannot be verified, deny, pause, or permit a controlled historical path?
9. **Evidence and auditing:** Incident/change ID, rationale, evidence, requester/approver, API receipts, propagation status, and test results.
10. **Review and closure:** Exit conditions, evidence retention, residual risk, and policy improvements.

### 5.1. Configuration-style policy example

~~~yaml
# Illustrative internal policy structure, NOT KMS API syntax.
policyId: key-revocation-prod-v2
policyVersion: 2
scope:
  environment: production
  keyPurposes: [data-encryption, key-wrapping, digital-signature, mac]
  tenants: [tenant-a, tenant-b]
triggers:
  confirmedSecretExposure: immediate-containment
  confirmedUnauthorizedSigning: immediate-containment
  plannedRetirement: scheduled-review
roles:
  incidentCommander: security-response
  keyOwner: service-owner
  independentApprover: security-approver
enforcement:
  defaultOnUnknownStatus: deny
  forbidNewUseWhenSuspended: true
  forbidNewUseWhenRevoked: true
  requireKmsPolicyReconciliation: true
propagation:
  targets: [key-registry, kms-policy, iam, jwks-or-pki, workload-cache, dr]
  requirePerTargetAcknowledgement: true
verification:
  requireNegativeAccessTest: true
  requireDependentDataReview: true
audit:
  keepIncidentReference: true
  neverLogKeyMaterial: true
~~~

This is only a **mental template of required fields**, not a copy-paste infrastructure config. Values like **maximum propagation latency, legacy acceptance windows, approval roles, and failure modes** must be determined by risk level, business requirements, and technical capabilities of the specific environment.

### 5.2. Avoid "one-size-fits-all" policy

Revoking a **private signing key capable of forging signatures** typically demands halting signing and notifying relying parties urgently. Conversely, retiring a **no-longer-written DEK** may require keeping controlled historical Decrypt access until data is re-encrypted.

A solid policy establishes **baseline principles** while specifying **actions by key type, purpose, and security status**, rather than relying on one blanket DeleteKey call.

## 6. Effective timing rules: from when and for whom does revocation apply?

During a key incident, track at least three timestamps:

- **Suspected exposure time:** Earliest grounded estimate of when the key or usage permissions were breached.
- **Revocation decision time:** When an authorized person or system issued the revocation decision.
- **Enforcement effective time:** When each key-consuming component **actually enforces** the policy, e.g., KMS rejects Sign, JWT caches stop accepting the key, or clients refresh CRLs/truststores.

**Never equate these three timestamps.** A decision at 10:00 might only reach a service cluster at 10:03. Keys remaining cached at 10:02 represent an **exposure window**, not proof the decision was fully enforced.

### 6.1. "Effective immediately" must have technical meaning

When policy mandates immediate revocation:

1. Block **permission to produce new cryptographic values** at the source: KMS/HSM, IAM, and workloads.
2. Block **unauthorized verify/decrypt paths** at consumers.
3. Propagate revocation to caches, gateways, service meshes, relying parties, and DR.
4. Record acknowledgement timestamps per component and run negative tests.
5. Report **incomplete** while unreachable systems or manual update steps remain.

"Immediate" is a **playbook target**, not a distributed-systems guarantee of simultaneous updates. Where maximum lag bounds matter, define measurable targets and test real components.

### 6.2. Never rely on adversary-supplied timestamps as proof

A message may contain `issuedAt`, `signedAt`, or `kid`, yet when asserted by an untrusted sender, they **cannot prove the signature predated key compromise**.

For historical signatures needing acceptance, rely on **trusted timestamps, reliable audit logs, certificate status at relevant points in time, and evidence retention policies**. Requirements differ across legal documents, software packages, JWTs, and webhooks.

## 7. Revoking symmetric keys, DEKs/KEKs, and envelope encryption

For **data-at-rest encryption**, revocation policy must distinguish **directly used keys** from **keys protecting other keys**.

~~~mermaid
flowchart TD
    ROOT["KMS/HSM trust boundary"] --> KEK["KEK production v3"]
    KEK --> WRAP1["Wrapped DEK tenant A v7"]
    KEK --> WRAP2["Wrapped DEK tenant B v4"]
    WRAP1 --> DATA1["Ciphertext tenant A"]
    WRAP2 --> DATA2["Ciphertext tenant B"]
    INCIDENT["KEK incident?"] -.->|"Evaluate all wrapped DEKs"| KEK
    ROTATE["Plan: rewrap and/or re-encrypt"] --> WRAP1
    ROTATE --> WRAP2
~~~

### 7.1. Compromised DEK

If a **raw DEK** leaks, halt new Encrypts under the old DEK, generate a fresh DEK from a trusted random source, and evaluate **re-encrypting** dependent data. During migration, a narrow, approved, audited legacy Decrypt path may be needed.

**Never just rewrap an already exposed DEK** under a new KEK and claim data is safe: attackers can still use their DEK copy to decrypt captured ciphertexts.

### 7.2. Compromised KEK or abused Unwrap permissions

When a **raw KEK leaks**, wrapped DEKs captured by an adversary risk being unwrapped. Inventory dependencies, backups, encrypted datasets, and key export paths, then decide whether DEKs must also be replaced.

If only **Unwrap/Decrypt API permissions were breached**, key bytes may not have been exported. Immediate containment normally means **revoking IAM/sessions/grants**, isolating workloads, and auditing which records/DEKs the API returned. Decisions to rotate or re-encrypt depend on assessed scope, without ignoring the risk of DEK copies leaving KMS.

### 7.3. Rewrap is not re-encryption

| Action | What changes? | What does it NOT fix? |
| --- | --- | --- |
| **Rewrap** | Wraps an existing DEK under a new KEK | Does not replace the DEK encrypting data |
| **Re-encrypt** | Decrypts valid data and encrypts under a new DEK | Does not erase ciphertext/plaintext copies already stolen by attacker |
| **Revoke API permission** | Blocks an identity from calling KMS/HSM per policy | Does not recall already copied raw keys |
| **Disable key** | Blocks KMS-supported operations within the platform | Does not purge copies in apps, caches, and backups |
| **Destroy material** | Eliminates key material per destruction workflow | May break data readability if unmigrated; does not recall leaked secrets |

Policy must clearly specify **which actions are blocked immediately, which remain temporarily allowed for recovery, who approves exceptions, and exception deadlines**. Recovery paths must never turn into permanent fallbacks.

## 8. Revoking digital signing keys, X.509 certificates, and PKI

Digital signatures require coordinating three layers: **private signing key**, **certificate/public verification key**, and **relying parties**.

### 8.1. What to do when a signing key is compromised

1. **Halt Sign** on the affected private key; revoke signing principals/credentials.
2. Audit issued signatures and estimate the compromise window.
3. Generate a new key pair, guarding the private key in HSM/KMS where appropriate, and publish/distribute a trusted public verification key.
4. For PKI, trigger **certificate revocation** per CA/policy; update CRL/OCSP or the designated status channel.
5. Ensure verifiers **actually check chain, identity, Key Usage/EKU, validity, and revocation status** per policy rather than merely calling `Signature.verify`.
6. Preserve incident evidence and resolve historical signatures per appropriate timing/evidence rules.

### 8.2. Roles of CRL and OCSP

- **CRL (Certificate Revocation List):** Signed list of revoked certificates issued by a CA; verifiers must check origin, signature, freshness/update window, and handling policy.
- **OCSP (Online Certificate Status Protocol):** Mechanism querying certificate status, varying by protocol and CA. Evaluate response authenticity, validity window, caching, and behavior when responders are unreachable.

**An unexpired certificate is not guaranteed unrevoked.** Likewise, **a stale cached CRL** does not guarantee current status meets policy at verification time.

**Note:** Revocation checking and responder reachability vary across PKIs and use cases. Private PKIs may use enterprise trust registries/policies rather than public CRL/OCSP. Follow actual specs and verification needs instead of blindly toggling one generic flag.

### 8.3. Handling unreachable status checks

A vital policy question is whether to **fail closed** or allow narrow exceptions when CRL/OCSP is unavailable. For sensitive security operations, avoid blindly accepting certificates lacking satisfactory revocation data.

In high-availability systems, policy may permit **authenticated cached status evidence still within its validity window**, or an approved exception mechanism. Distinguish **temporary connectivity loss** from **confirmed non-revoked status**; never label every unreachable check as `good`.

## 9. JWKS, JWT, and caching revoked keys

OAuth/OIDC systems typically verify signed JWTs using an **issuer** and published **JWKS** public keys. When a signing key is compromised, the issuer publishes a new key and drops the old one from JWKS, yet:

- Many verifiers hold the **old JWK in cache**.
- Issued JWTs may still have unexpired **`exp`**.
- JWT header **`kid` is not trust proof** and can collide across issuers.
- **Issuer, audience, token type, expiry, and authorization** checks must still run after Verify.

### 9.1. Routine JWKS rotation vs. emergency revocation

**Routine rotation:** Publish the new public key **before** signing with the new private key, retaining the old public key for a controlled window to verify unexpired tokens.

**Compromised key:** Never prolong trust in the old key out of convenience. If attackers can sign JWTs with the old key, **stop trusting that key as fast as the playbook allows**, push invalidation to verifiers, consider invalidating related tokens/sessions, and coordinate incident response.

### 9.2. Deleting a JWK is not instant token revocation

An offline or long-caching verifier can keep accepting signatures under a key removed from the endpoint. Systems may need **revocation registries, minimum accepted key epochs, token invalidation, cache invalidation, or online authorization checks**, depending on architecture.

**Never design verifiers to fetch keys dynamically from unverified token-supplied `jku`/`x5u` URLs.** Fetching a valid attacker-chosen public key does not prove a token came from a trusted issuer.

### 9.3. JWT key revocation flow

~~~mermaid
sequenceDiagram
    participant SOC as Security / Key owner
    participant ISS as Token issuer + HSM
    participant REG as Key registry / JWKS
    participant API as API verifier + cache
    SOC->>ISS: Block Sign with key v1; activate key v2
    SOC->>REG: Revoke v1, publish updated trust policy
    REG-->>API: Controlled invalidation / refresh notice
    API->>REG: Reconcile issuer, key ID, version, policy
    API->>API: Reject tokens signed with v1 if policy forbids
    API-->>SOC: Acknowledge + negative test evidence
    Note over SOC,API: Existing tokens/sessions need separate assessment; stale caches pose risk
~~~

JWKS is merely a **public-key distribution mechanism**; true revocation requires **policy, state, and consistent enforcement at relying parties**.

## 10. Revocation policy for MAC keys, peppers, and symmetric protocols

### 10.1. Shared MAC keys between two services

Webhook HMAC relies on a **shared secret**. If exposed, anyone holding the secret can forge valid tags on fake messages.

Revocation steps:

1. Identify partners/workloads, environments, tenants, key IDs, and potential exposure time.
2. Disable or tighten risky acceptance paths still using the old key.
3. Generate a **fresh MAC key** with strong entropy and distribute securely to both sides.
4. Activate the new key at a coordinated cutoff; retain an old-key verify window only if risk allows.
5. Enforce **timestamps, request IDs, and idempotency** for anti-replay; a valid tag never stops replay alone.
6. Fully retire the old key, scrub copies, and audit transaction logs for suspected forgery.

For a **compromised** key, an "accept both v1 and v2" overlap window poses high risk: attackers can still forge with v1. Make an explicit emergency call rather than blindly reusing normal rotation overlaps.

### 10.2. Compromised pepper

In password hashing, a pepper is a secret **distinct from salt**. If the pepper leaks alongside password hashes, attackers can run offline guessing as designed against the KDF. Keep **appropriate Argon2id/scrypt/PBKDF2**, per-record unique salts, and roll out pepper migration/password resets per risk.

**You cannot always "rewrap" or swap peppers across all password verifiers without users' plaintext passwords.** Because password hashing is one-way, migration typically rotates to the new pepper on successful login or forces resets, paired with a deadline for inactive accounts.

### 10.3. Nonce reuse and revoking encryption keys

If an **AES-GCM nonce** repeats under the same DEK, the key may no longer be safe for continued encryption even if raw key bytes never leaked. Revocation policy must support **triggering on cryptographic misuse**, not solely on secrets found in logs.

Rotating the key does not repair ciphertexts already created with repeated nonces. Identify affected ciphertexts, stop using the DEK, evaluate re-encryption, and test anti-reuse across instances sharing keys.

## 11. Propagating revocation state in distributed systems

A system may span a **key registry**, KMS/HSM, IAM, Java services, JWT caches, CDNs, gateways, offline clients, and **DR** regions. Policy only matters if decision points **observe the current state**.

### 11.1. Propagation model

~~~mermaid
flowchart TD
    DECISION["Revocation decision<br/>incident ID + key ID/version + reason"]
    DECISION --> REG["Key registry / security status"]
    DECISION --> KMS["KMS/HSM: disable, revoke grants,<br/>policy enforcement"]
    DECISION --> TRUST["PKI/JWKS/trust policy<br/>for verifiers"]
    REG --> CACHE["Java apps / caches / gateways"]
    TRUST --> CACHE
    DECISION --> DR["Replicas, regions, and DR"]
    CACHE --> ACK["Acknowledgement + negative tests"]
    KMS --> ACK
    DR --> ACK
    TRUST --> ACK
    ACK --> AUDIT["Audit: applied / unapplied<br/>residual risk"]
~~~

### 11.2. Handling stale caches

**Stale caches** are a leading cause of apps trusting old keys:

- A service caches an earlier `active=true` response.
- JWT verifiers cache stale JWKS.
- A DR region restores an outdated configuration.
- A workload retains a secret key in memory even after KMS permissions were revoked.

Mitigations to consider:

1. Cache keyed by **issuer + key ID/version + environment/tenant/purpose**, never treating `kid` alone as a trusted key.
2. Support **revocation invalidation events**, bounded TTLs/version counters, and re-checking status on sensitive operations.
3. For emergencies, support **push or centralized kill switches** to block keys promptly instead of waiting out TTLs.
4. When policy sources are unreachable, **never fail open** for states known to be revoked/compromised.
5. After backup restores, reconcile against a **durable tombstone or revocation epoch** so old trust states never resurrect.

**No cache strategy replaces real KMS/IAM enforcement** if workloads still hold raw keys elsewhere.

### 11.3. SLOs and enforcement confirmation

Policy may set targets for **time to detect**, **time to isolate permissions**, **time until verifiers adopt new policy**, and **acknowledgement coverage**. Thresholds must be approved and tested by the organization; no single number fits every system.

A tracking checklist should record:

| Item | Status to measure | Suitable evidence |
| --- | --- | --- |
| KMS keys / grants | Prohibited operations blocked? | Policy API status, negative request tests |
| Issuer / signer | Stopped Sign v1 and started v2? | Sign audits, active key version |
| JWKS/PKI | Revocation status properly published? | Signed CRL/OCSP proof, registry/JWKS snapshots |
| API verifiers | Stopped accepting untrusted tokens/signatures? | Negative verify tests, cache versions |
| DR/backups | Restores avoid resurrecting old permissions? | Restore drills, state reconciliation |
| Ciphertext data | Dependent ciphertexts migrated? | Key ID/version reconciliation, data read checks |

**Never declare "revocation complete" just because an API returned HTTP 200 OK**; verify **security behavior at actual enforcement points**.

## 12. Operational revocation workflow

A revocation runbook can follow these steps.

### Step 1 — Receive alert and identify target

Record **key ID, version, algorithm, purpose, owner, environment, tenant, trust source**, and link an incident/change ticket. Distinguish **key material exposure**, **permission abuse**, **public key substitution**, **algorithm flaw**, or **normal expiry**.

When uncertain, **suspend** high-risk operations immediately while preserving logs and investigating.

### Step 2 — Block usage permissions and halt new issuance

Depending on key type, block **Encrypt, Wrap, Sign, GenerateMac** on the old key; revoke affected IAM grants and workload credentials. If recovery paths remain needed, isolate them inside a **dedicated approved workflow** rather than letting regular APIs keep hitting the suspected key.

### Step 3 — Assess dependencies and blast radius

Map **root -> KEK -> DEK -> ciphertext**, or **signing key -> certificate/JWKS -> relying parties/tokens**, plus backups, caches, regions/tenants, retention periods, and exposure window.

**Do not count keys alone:** one KEK can protect many DEKs; one signer may have signed millions of stored or active tokens.

### Step 4 — Generate and distribute replacement keys

Generate fresh keys via approved CSPRNG/KMS/HSM with least-privilege rights and a new key ID/version. Switch signers/MAC keys or execute rewrap/re-encrypt as needed. For PKI/JWKS, ensure relying parties have a **trusted delivery path** for the new public verification key.

### Step 5 — Publish and enforce revocation state

Publish a revocation record containing rationale, timestamp, policy version, and required update targets. Sync across registry, KMS/HSM, IAM, PKI/JWKS, verification services, caches, and DR.

### Step 6 — Verify with negative and availability tests

**Negative tests:** Sign/Decrypt/Verify attempts with the forbidden key must fail **in every policy-forbidden context**. **Availability tests:** retained data stays readable via approved migration paths, new tokens/signatures verify properly, and services never silently disable validation to bypass errors.

### Step 7 — Retire/destroy material and archive records

Once dependencies clear or an approved decision accepts readability loss, retire/destroy via provider APIs and policies. While an item sits in **pending deletion**, never report it as destroyed. Keep audit records and residual-risk notes without storing secret material.

## 13. Java 17: policy gate blocking revoked keys

The following example shows how a **Java application can reject an operation** when the key registry reports the key revoked/suspended, wrong environment, wrong tenant, or expired policy snapshot.

**Boundary:** This is **policy gate logic**; it is not a full key-revocation SDK and **does not call KMS directly**. In production, pull state from an **authenticated registry**, configure IAM/KMS permissions independently, and verify blocking on live APIs.

~~~java
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

public final class RevocationPolicyDemo {
    enum KeyState {
        ACTIVE, SUSPENDED, RETIRED, REVOKED, DESTROYED
    }

    enum Operation {
        ENCRYPT, DECRYPT, WRAP, UNWRAP, SIGN, VERIFY, GENERATE_MAC
    }

    record KeyRecord(
            String keyId,
            int version,
            String environment,
            String tenant,
            KeyState state,
            Instant revokedEffectiveAt,
            Set<Operation> approvedOperations
    ) {}

    record AuthenticatedWorkload(
            String principalId,
            String environment,
            Set<String> allowedTenants,
            Set<Operation> allowedOperations
    ) {}

    record PolicySnapshot(
            Instant validUntil,
            String policyVersion
    ) {}

    static boolean allowOperation(
            AuthenticatedWorkload workload,
            KeyRecord key,
            PolicySnapshot policy,
            String tenant,
            Operation operation,
            Instant serverNow
    ) {
        if (workload == null || key == null || policy == null ||
                tenant == null || operation == null || serverNow == null) {
            return false;
        }

        // Never use an expired policy snapshot or one missing trusted metadata.
        if (policy.validUntil() == null ||
                !serverNow.isBefore(policy.validUntil()) ||
                policy.policyVersion() == null ||
                policy.policyVersion().isBlank()) {
            return false;
        }
        if (key.keyId() == null || key.keyId().isBlank() ||
                key.version() <= 0 || key.state() != KeyState.ACTIVE) {
            return false;
        }

        // Block keys whose revocation effective timestamp has arrived.
        if (key.revokedEffectiveAt() != null &&
                !serverNow.isBefore(key.revokedEffectiveAt())) {
            return false;
        }

        // Workload fields originate from authentication,
        // never supplied directly by an HTTP client.
        if (workload.principalId() == null ||
                workload.principalId().isBlank() ||
                !Objects.equals(workload.environment(), key.environment()) ||
                !Objects.equals(key.tenant(), tenant)) {
            return false;
        }
        if (!workload.allowedTenants().contains(tenant)) {
            return false;
        }
        return workload.allowedOperations().contains(operation) &&
                key.approvedOperations().contains(operation);
    }

    public static void main(String[] args) {
        Instant now = Instant.parse("2026-11-28T00:00:00Z");
        PolicySnapshot snapshot = new PolicySnapshot(
                now.plusSeconds(120), "revocation-policy-v2");

        AuthenticatedWorkload signer = new AuthenticatedWorkload(
                "orders-prod-signer", "production",
                Set.of("tenant-a"), Set.of(Operation.SIGN));

        KeyRecord active = new KeyRecord(
                "sign-prod", 2, "production", "tenant-a",
                KeyState.ACTIVE, null, Set.of(Operation.SIGN));
        KeyRecord revoked = new KeyRecord(
                "sign-prod", 1, "production", "tenant-a",
                KeyState.REVOKED, now.minusSeconds(30),
                Set.of(Operation.SIGN));

        System.out.println("Active v2 SIGN: " +
                allowOperation(signer, active, snapshot,
                        "tenant-a", Operation.SIGN, now));
        System.out.println("Revoked v1 SIGN: " +
                allowOperation(signer, revoked, snapshot,
                        "tenant-a", Operation.SIGN, now));
        System.out.println("Expired policy snapshot: " +
                allowOperation(signer, active,
                        new PolicySnapshot(now.minusSeconds(1), "old"),
                        "tenant-a", Operation.SIGN, now));
    }
}
~~~

**Expected output:**

~~~text
Active v2 SIGN: true
Revoked v1 SIGN: false
Expired policy snapshot: false
~~~

### 13.1. Guarantees the code does not provide yet

1. **`KeyState.ACTIVE` must originate from a trusted source.** If clients can mutate records to ACTIVE, the gate fails.
2. Policy snapshots require **versioning, integrity, and urgent invalidation** on emergency revocation; short TTLs alone do not guarantee instant updates.
3. **`allowOperation` is only an early rejection layer.** IAM/KMS/HSM must enforce actual permissions and states directly.
4. The demo rejects **all operations** on revoked keys. If approved **historical signature verification** is required, route it through a **dedicated workflow** with trusted policy and evidence rather than relaxing routine Verify checks.
5. Production must prevent race conditions between **policy checks** and **KMS calls**. The revocation control plane must update KMS/grants so keys cannot continue executing if state flips mid-flight.
6. A compromised key may already exist **outside KMS**. Returning `false` in Java does not erase raw key bytes an attacker copied.
7. Logs should record key ID/version, principal, operation, tenant, policy decision, and correlation ID; **never log private keys, DEKs, MAC keys, peppers, or plaintext**.

### 13.2. Why not automatically allow VERIFY on revoked keys?

A signature can stay mathematically valid even after a key leaked; allowing Verify answers **"should this signature still be trusted for this purpose at this time?"** Long-term archive workflows may check **trusted timestamps, historical certificate state, and record policies**. That is a different problem from accepting live tokens or new requests on a transactional API.

## 14. System scenario: suspected compromise of a production JWT signing key

Suppose a Java platform has:

- **Identity Service** signing access tokens with an RSA private key in HSM.
- **JWKS endpoint** publishing public verification keys by `kid`.
- **12 API services** caching JWKS periodically.
- **KMS/HSM audits** recording multiple Sign calls from an untrusted workload identity.

### 14.1. Policy-driven response

**Initial verification phase:**

1. Open an incident ID tied to signer key v1, verifying principal, timestamps, and Sign logs; do not immediately assume the raw private key was exported.
2. **Pause Sign v1**, revoke suspected credentials/grants, and secure the HSM.
3. Audit tokens/signatures created during the suspected abuse window, distinguishing **Sign API abuse** from **raw key exposure**.

**Replacement and revocation phase:**

4. Activate trusted private key v2; publish public verification key v2 in the registry/JWKS from an authenticated issuer.
5. Issue a revocation policy for v1. Because it is compromised, never treat it as a normal rotation with a long v1 acceptance overlap.
6. Push invalidation/updated trust policy to API services; handle offline or stale-cache APIs per risk severity and fail-closed plans.
7. If needed, invalidate affected tokens/sessions; enforce **`iss`, `aud`, `exp`, token type, scopes**, and post-Verify authorization.

**Enforcement verification phase:**

8. Each API tests a v1-signed token in a now-forbidden context and must **reject** it; valid v2 tokens must succeed.
9. Confirm an API restored from backup does not revert to the old trust policy.
10. Verify HSM rejects Sign v1, log acknowledgements from every service, and track residual risk on un-updated third parties.

### 14.2. What fails if you only delete JWK v1?

| Component | Residual risk |
| --- | --- |
| HSM | Malicious principal can still call Sign with v1 if unblocked |
| API verifiers | Stale caches can keep accepting v1 tokens |
| Tokens | v1 tokens hold mathematically valid signatures and unexpired `exp` |
| DR/backups | Restores can reintroduce old config or trust |
| Key registry | May mark revoked without enforcing on live APIs |
| Auditing | Unknown which systems adopted or missed the update |

**Lesson:** Revocation policy must link **signing, trust distribution, verification, and active sessions/tokens**. Updating a single endpoint creates no system-wide guarantee.

## 15. Auditing, metrics, and exception decisions

### 15.1. What must a revocation record store?

| Field | Purpose |
| --- | --- |
| **revocationId / incidentId** | Connects alerts, decisions, and evidence |
| **keyId + keyVersion + owner** | Identifies exact material and accountable party |
| **keyType / purpose / environment** | Specifies prohibited behaviors and impacted domain |
| **reason + evidence reference** | Revocation justification and proof, excluding key bytes |
| **suspectedAt / decidedAt / effectiveAt** | Distinguishes incident onset, decision, and enforcement |
| **requester / approver / emergency authority** | Enforces permissions and separation of duties |
| **policyVersion / enforcement targets** | Traces applied rules and update targets |
| **acks / negative-test results** | Proves forbidden acceptance/usage actually stopped |
| **migration / residual dependencies** | Data, tokens, signatures, backups still affected |
| **closure + residual risk** | Accurately states what was and wasn't resolved |

### 15.2. Operational metrics worth tracking

- **Time to detect:** Time from initial compromise indicator to detection.
- **Time to contain:** Time from detection to blocking risky usage permissions.
- **Propagation lag:** Delay from decision to enforcement across each verifier/workload.
- **Unacknowledged relying parties:** Components that have not confirmed the updated state.
- **Legacy key usage:** Requests still attempting to use revoked/retired keys.
- **Data migration coverage:** Percentage of ciphertexts/wrapped DEKs migrated per policy.
- **Revocation test failures:** Cases where old keys remained accepted against policy.

Never set nice-looking targets on paper without testing **offline clients, caches, multi-region replication, network failures, and backup restores**.

### 15.3. Exceptions must be time-bound and evidenced

Certain business needs require a **Decrypt recovery** or **historical signature verification** path after retirement. If a key was compromised, exceptions need dedicated vetting and must never permit creating new cryptographic outputs against policy.

Exception records need **rationale, owner, data scope, operations, expiration timestamp, independent approver, and audit**. Never introduce a global `allowRevoked=true` flag usable across services.

## 16. Common mistakes in revocation policies

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Updating only `status=REVOKED` in DB | KMS, HSM, JWT verifiers, or caches still accept key | Sync control plane, IAM, KMS, and relying parties; run negative tests |
| Equating disable with destroy | Raw keys and backups may persist | Separate operations, evidence, and destruction workflows |
| Assuming rotation fixes compromise | Old key copies/ciphertexts remain exploitable | Evaluate DEK replacement, re-encrypt, permission revocation, leaked data |
| Long v1/v2 overlap on leaked MAC key | Adversary keeps forging under v1 | Distinguish compromise revocation from planned rotation |
| Letting clients choose `kid` to bypass trust | Uses wrong issuer/tenant key | Bind issuer, owner, purpose, environment, and key policy |
| Fetching JWKS from unverified token URLs | Key substitution and SSRF risk | Allow only trusted, pre-configured issuers/endpoints |
| Deleting JWK assuming instant token rejection | Stale caches/offline verifiers accept old tokens | Invalidation, trust versioning, token/session policies |
| Letting JWT `exp` govern the entire incident | Forged tokens still carry valid `exp` | Check signing key state, issuer, sessions, and permissions |
| Skipping certificate status checks | Can trust revoked certificates | Enforce PKI revocation checks per policy and context |
| Treating OCSP/CRL errors as `good` by default | Accepts certificates without adequate proof | Specify fail-closed or valid cached status evidence |
| Auto-allowing historical VERIFY on revoked keys | Risks accepting newly forged signatures | Dedicated forensic/historical path with time evidence |
| Revoking grants when raw key bytes leaked | Attacker uses raw key outside KMS | Handle material compromise, replace keys, remediate data |
| Destroying keys while old data still needs reading | Loss of valid data recovery | Inventory, migration, and approval before destruction |
| Forgetting DR, backups, or long caches | Old keys resurrect upon restore | Tombstones, reconciliation, and restore testing |
| Omitting incident/effective timestamps | Cannot bound exposure window or evidence | Log timeline events, acks, and test outputs |
| Logging private keys/DEKs to "debug revoke" | Widens secret leakage | Audit metadata/key IDs only; strictly exclude key material |

## 17. Revocation policy review checklist

Before marking a revocation policy production-ready, answer:

1. **Target:** Are we revoking key material, API permissions, certificates, public verification keys, trust anchors, MAC keys, or peppers?
2. **Cause:** Are suspected compromise, confirmed compromise, expiry, and planned retirement separated?
3. **Scope:** Are key ID/version, owner, tenant, environment, region, purpose, and dependent systems identified?
4. **Authority:** Who can suspend urgently, who approves revocation, and who authorizes destruction?
5. **Effective timing:** Are suspectedAt, decidedAt, effectiveAt, and actual propagation lag tracked?
6. **Operations:** Under revoked/suspended states, which of Encrypt/Decrypt/Wrap/Unwrap/Sign/Verify/GenerateMac are forbidden?
7. **KMS/HSM/IAM:** Are principals/grants actually revoked and APIs blocked rather than merely flipping an inventory field?
8. **PKI:** For certificates, are chains, trust anchors, CRL/OCSP, validity, and verifiers covered?
9. **JWT/JWKS:** Are caches, `kid`, issuers, already-issued tokens, and offline clients handled?
10. **Shared secrets:** Do MAC keys/peppers have tailored re-issuance and migration plans?
11. **Data:** Are DEK/KEK/root dependencies mapped with clear rewrap vs. re-encrypt decisions?
12. **History:** Is there a separate historical verification/forensic path that creates no bypass for new tokens?
13. **Propagation:** Are acks, TTLs/invalidation, negative tests, and stale cache defenses active across environments/DR?
14. **Failures:** When policy services, KMS, OCSP, or registries fail, do systems avoid failing open or falling back to banned keys?
15. **Auditing:** Are incident ID, reason, evidence, timestamps, approvers, and residual scope recorded?
16. **Testing:** Were old signed tokens, revoked keys, cross-tenant attempts, backup restores, multi-node setups, and races tested?
17. **Closure:** Are there explicit exit checks for blocking, migration, backup/retention handling, and scoped destruction?

## 18. Key takeaways

- **Revocation policy** determines **when and how to withdraw trust or usage permissions on a key**. It differs from **rotation, disable, expiry, and destruction**.
- **Revocation must take effect at usage and verification boundaries**, not merely inside a key registry. KMS/HSM/IAM, PKI/JWKS, caches, clients, and DR may each require distinct updates.
- **A compromised key does not become secret again after revocation.** If raw DEKs leaked, assess DEK replacement and re-encryption; rewrapping alone is not enough.
- **Digital signatures and certificates carry a time dimension:** evaluate historical signatures using valid timestamps/evidence/policy, without trusting revoked keys for new requests.
- **JWT/JWKS and HMAC both require handling older keys**, since existing tokens, stale caches, and shared secrets can persist.
- **Authorization, auditing, incident response, and negative testing** turn a revocation decision into a measurable security control.
- **Fail closed** on discontinued operations while designing **approved migration/forensic workflows** when lawful data and retention obligations must be preserved.

When building a **Revocation policy**, start with three questions: **"Which key is no longer trusted and why?", "Which components can still use or accept that key?", and "What evidence proves usage rights and trust have truly been revoked without losing data we must keep?"** Your answers determine whether the policy is enforceable or merely paper compliance.
