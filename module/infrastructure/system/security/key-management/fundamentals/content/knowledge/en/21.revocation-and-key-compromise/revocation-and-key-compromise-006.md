# Replace Key: Replacing Cryptographic Keys After Revocation, Key Exposure, or Loss of Usability

> **Chapter:** Revocation and compromise  
> **Lesson:** Replace key  
> **Module:** `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` — understand the cryptographic key lifecycle from generation, provisioning, storage, usage, and rotation to revocation and destruction; connect symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing to design secure key protection systems.

## 1. Opening scenario: Renaming a key does not fix a key-exposure incident

A system stores invoices as ciphertexts. Each invoice is encrypted with a **Data Encryption Key (DEK)**, and the DEK is wrapped by a **Key Encryption Key (KEK)** in KMS. At the same time, the system issues JWTs using a non-exportable private signing key in an HSM.

The security team discovers:

- A **plaintext DEK** copy appeared in an application crash dump.
- A service account was granted KMS `Decrypt` permissions across tenant boundaries.
- A CI artifact contains a **private signing key** from an older environment, and it is unclear whether it was ever used in production.
- The `current` key alias already points to a new key resource, yet older data still depends on earlier key versions.

An operator proposes: “Point the alias to `key-v2`, delete the old key, and replacement is complete.”

This proposal can simultaneously **fail to remediate key exposure** and **destroy the ability to decrypt legitimate data**.

To replace keys properly, you must determine:

1. **Which key is actually affected?** Raw DEK, KEK, private signing key, certificate, KMS grant, or only a credential?
2. **Was key material exposed, or was only key-usage capability abused?**
3. **Who might already hold copies of the key or ciphertexts prior to replacement?**
4. **What scope needs re-issuance and re-encryption/re-signing?**
5. **How is the new key generated, distributed, activated, and verified?**
6. **How are historical data, backups, signatures, and circulating tokens handled?**
7. **When is it safe to disable, revoke, or destroy the old key?**
8. **What evidence proves replacement actually completed?**

**Replace key** is the process of **replacing old key material or a key pair with fresh key material or a new key pair**, updating usage and dependent objects, and safely handling the old key. It is far more than changing a `keyId` in a configuration file.

> **Key principle:** If the old raw key leaked, rewrapping that same raw key under a new KEK **does not make it secret again**. To remediate a DEK compromise, you typically must create a **fresh DEK and re-encrypt data** within the scope needing protection.

### Learning objectives

After this lesson, you can:

1. Distinguish replacement, key rotation, rekey, rewrap, re-encrypt, revoke, disable, retire, and destroy.
2. Identify **triggers** for key replacement: cryptoperiod, compromise, key loss, policy/algorithm migration, ownership or trust-boundary changes.
3. Build a replacement workflow from **containment → triage → fresh key → trusted distribution → cutover → migration → verification → retirement**.
4. Make distinct decisions for **DEKs, KEKs, HMAC secrets, asymmetric signing keys, TLS/SSH keys, and KMS/HSM grants**.
5. Understand why **compromise** demands a different strategy from planned gradual rotation.
6. Manage metadata, immutable key IDs, versions, dependencies, object versions, backups, and archival requirements.
7. Design access decisions, separation of duties, KMS/HSM policies, and auditing for replacement operations.
8. Read a **Java 17** example simulating Ed25519 signing-key replacement and understand its limitations compared with a real HSM.
9. Plan migration, rollback, and disaster recovery without destroying decryptability of retained data.
10. Test to prove **the old key is no longer used without authorization** and new artifacts genuinely use the new key.

---

## 2. Concepts: Replace key, rotate key, and revoke key are not the same

### 2.1. Definitions by concrete action

| Term | Primary action | What does not happen automatically |
|---|---|---|
| **Replace key** | Introduces **new** key material/key pair in place of an old key for a defined purpose. | Does not automatically migrate all ciphertexts/signatures or revoke grants. |
| **Rotate key** | Policy-driven workflow to move to a new key/version, scheduled or incident-driven. | Not every provider rotation creates a new key resource ID. |
| **Rekey** | Replaces key material protecting data or keying context; exact meaning varies by system. | Does not by default mean rewrap. |
| **Rewrap** | Wraps the **same DEK** under a new KEK or wrapping mechanism. | **Does not change raw DEK** and does not re-encrypt payloads. |
| **Re-encrypt** | Decrypts and re-encrypts data, typically with a fresh DEK/algorithm or nonce. | Does not automatically erase old ciphertexts and backups. |
| **Revoke** | Withdraws trust status or usage rights for a key, certificate, or credential. | Does not erase key copies that appeared elsewhere. |
| **Disable/suspend** | Blocks operations per provider/policy; may be reversible depending on state. | Does not delete keys or make attackers forget raw key copies. |
| **Retire** | Ends some or all usage purposes of a key per lifecycle. | May still need the key for historical decrypt/verify. |
| **Destroy** | Destroys key material per approved policy/mechanism. | Does not delete data copies or undo plaintext disclosure. |
| **Alias cutover** | Logical pointer switched to another key. | Does not convert old ciphertexts/key blobs into new material. |

**Accurate terminology matters in audits.** If you only created a new key and switched an alias, never report `ALL_DATA_REENCRYPTED` or `COMPROMISE_REMEDIATED` without evidence.

### 2.2. Example across three key layers

```text
Plaintext object
     |
     v
AES-GCM encrypt with DEK-A
     |
     v
Ciphertext object

DEK-A --(wrap under KEK-v3)--> Wrapped DEK-A

KEK-v3 --(KMS-managed protected material)--> key identity/grants
```

There are three distinct changes:

- Replacing **KEK-v3 with KEK-v4**, rewrapping DEK-A while keeping DEK-A and the ciphertext: **DEK-A has not been replaced**.
- Replacing **DEK-A with DEK-B**, re-encrypting the payload, and wrapping DEK-B under an approved KEK: **replaces the DEK**.
- Switching the **KMS key alias** from v3 to v4: changes only **key selection for operations using that alias**.

### 2.3. “Generating a new key” is only a small part

A replacement is incomplete if:

- Writers still pick the old key from cache.
- Verifiers do not yet know the new public key.
- Stored objects still hold wrapped DEKs under an old KEK that was destroyed.
- Grants still let a compromised service use the old key.
- Old trust stores still accept forged signatures.
- Backups and noncurrent object versions were overlooked.
- KMS/HSM logs do not confirm actual state.

### 2.4. Replacing key material differs from renewing a certificate

A new certificate can reuse the **same public/private key pair** if policy/provider allows. That is **certificate renewal**, not necessarily **key replacement**.

If the private key leaked, issuing a new certificate while reusing the old private key **does not remediate the compromise**; a fresh key pair is mandatory.

---

## 3. When must a key be replaced?

### 3.1. Common triggers

| Trigger | Example | Top priority |
|---|---|---|
| **Confirmed compromise** | Raw DEK/private key found in a public artifact. | Containment, impact analysis, fresh material, revoke trust. |
| **Suspected compromise** | KMS credential abused; logs show out-of-scope decrypts. | Preserve evidence, reduce risk immediately, verify custody. |
| **Key loss/unavailability** | HSM partition failed; KEK backup unrecoverable. | Recovery paths and migration from wherever still decryptable. |
| **End of originator cryptoperiod** | Key may no longer create new ciphertexts/signatures. | Planned gradual replacement. |
| **Algorithm/parameter deprecation** | Old key type/size no longer meets crypto policy. | Migrate format, consumer support, and dependencies. |
| **Tenant/ownership boundary change** | System moving to another tenant/account. | Key isolation, custody permissions, and AAD/context. |
| **Operator/offboarding event** | Someone who knew a shared secret leaves. | Replace shared secret if residual access risk exists. |
| **Provider/KMS migration** | Changing cloud account/KMS/HSM platform. | Import/export rules, non-exportability, escrow/DR. |
| **Accidental exposure** | CI logs print a private key. | Investigate distribution, rotate, and scrub per incident. |
| **Usage/nonce limits** | Key usage or nonce budget nearly exhausted. | Rekey before violating security limits. |

### 3.2. Suspected compromise does not equal proven extraction

If a KMS API was called without authorization, what may have happened is:

```text
Unauthorized Decrypt operation
```

with no evidence the raw KEK left the HSM. That can still expose plaintext DEKs or data. Separate:

- **Key material exposure** — attacker knows the raw key.
- **Unauthorized key use** — attacker invokes Sign/Decrypt on a non-exportable key.
- **Access policy failure** — overly broad permissions, uncertain whether used.
- **Availability loss** — key lost/disabled, not necessarily leaked.
- **Trust anchor compromise** — CA/private issuer key leaked.

Remediation differs. Replacing a private signing key **does not erase already-issued forged signatures**; replacing a KEK **does not restore confidentiality to already-decrypted plaintext**.

### 3.3. Should you replace when a key is merely lost?

If a key becomes unusable yet was **not leaked**, creating a new key enables future operations. However, data encrypted solely with the old key may be unreadable; **replacement does not resurrect old ciphertexts**.

If a valid backup/escrow exists, test recovery and re-encrypt to the new key before retiring the old path. If the old material is completely lost, report **unrecoverable** rather than claiming replacement recovered the data.

### 3.4. No single fixed period fits every key

A symmetric DEK for a single object and an HSM root key have different blast radii and lifecycles. Replacement cadence must reflect key type, cryptoperiod, usage, threat model, data retention, and provider capabilities—not a single global scheduler.

---

## 4. Threat model of key replacement

### 4.1. Assets to protect

- Raw secret/symmetric key material.
- Private keys/non-exportable key handles and usage permissions.
- DEK/KEK hierarchy and wrapping metadata.
- Public-key trust bindings/issuer identities.
- Ciphertexts, signatures, tokens, backups, and replicas.
- Key inventories, rotation plans, and approvals.
- IAM/KMS grants, HSM sessions, break-glass credentials.
- Audit evidence, provenance, and recovery artifacts.

### 4.2. Adversaries can exploit the replacement process itself

| Risk | Mechanism | Control |
|---|---|---|
| Replacing wrong key | Admin picks wrong tenant/key ref. | Immutable identity, 2-person review, tests. |
| Key substitution | Attacker injects new public key into JWKS/trust store. | Authenticated trusted publication, issuer binding. |
| Rollback to leaked key | Incident misclassified as config error. | Compromise flag, immutable incident policy, no rollback. |
| Raw key leak during migration | Exporting private key from HSM or logging DEKs. | Non-exportable path, approved KMS rewrap, secret-safe logs. |
| Incomplete replacement | Forgotten job keeps using old key. | Inventory, telemetry, direct-KMS access audits. |
| Replay of old artifacts | Valid old signatures reused. | Expiry, sequence/version, revocation state. |
| Premature deletion | Deleting KEK while old object versions remain. | Dependency gates and DR restores. |
| Stale grants active | KMS alias changed while old `Sign` grant stays. | Revoke and provider state readback. |
| Downgrade | Verifier accepts deprecated algorithms or arbitrary `kid`. | Trusted algorithm/key allowlists. |
| Residual data copies | Current object re-encrypted while old backup still readable under leaked key. | Retention, backup controls, risk-aware erasure. |
| Metadata tampering | Wrapped DEK/KekRef altered in sidecar. | Authenticated envelopes/versioned commits. |
| Orphaned material | Retries create multiple untracked keys and packages. | Idempotency, reconciliation, and cleanup. |

### 4.3. The “compromise window” can outlast detection time

If a key appeared in a build artifact three months ago, do not inspect only operations occurring after the alert. Determine:

```text
earliest plausible exposure time
first confirmed misuse
last possible unauthorized access
time old key trust/grants effectively revoked
```

Analyze tokens, signed messages, ciphertexts, and sessions across the appropriate **exposure window**. Never infer zero abuse simply because audits are empty; audits may lack coverage or be bypassed by provider caching.

---

## 5. Decision model: Replace, revoke, rewrap, or re-encrypt?

### 5.1. Conceptual decision tree

```mermaid
flowchart TD
    Alert["Key incident or policy trigger"] --> Material{"Raw key material may be exposed?"}
    Material -->|"Yes / credible risk"| Fresh["Create new independent material"]
    Material -->|"No"| Usage{"Unauthorized key use or privilege?"}
    Usage -->|"Yes"| Revoke["Contain grants, sessions, access policies"]
    Usage -->|"No"| Planned["Planned cryptoperiod/policy migration"]
    Fresh --> Purpose{"Key purpose?"}
    Purpose -->|"DEK"| Data["Re-encrypt affected data using fresh DEK"]
    Purpose -->|"KEK"| KEK["Assess wrapped DEKs and ciphertext exposure; rewrap/re-encrypt as risk demands"]
    Purpose -->|"Signing"| Sign["Replace pair; revoke/limit trust; examine signed artifacts"]
    Purpose -->|"MAC/credential"| Shared["New secret; distribute securely; stop old acceptance"]
    Revoke --> Scope["Determine what was decrypted/signed/issued"]
    Planned --> Overlap["Prepare readers/verifiers; controlled cutover"]
    Data --> Verify["Verification, inventory and evidence"]
    KEK --> Verify
    Sign --> Verify
    Shared --> Verify
    Scope --> Verify
    Overlap --> Verify
```

This aids reasoning; it **is not an automated risk-decision engine**. One incident can simultaneously affect KEKs, DEKs, and signing keys, requiring multiple branches.

### 5.2. Replacing a KEK when the KEK may be exposed

If an attacker holds the **raw KEK** and copied wrapped DEKs:

- Rewrapping old DEKs under a new KEK reduces **future dependence** on the old KEK.
- Yet the attacker may already have unwrapped DEKs from old blobs.
- Re-encrypting data with fresh DEKs may be required within the confidentiality-impacted scope.
- Assess ciphertext copies, backups, scope, and blast radius.

Never conclude “new KEK means old data is safe” when the old KEK/ciphertexts/wrapped DEKs could have been held by an adversary.

### 5.3. Replacing a private signing key when it may be exposed

If an attacker possesses the old raw private key:

- The old public key can still verify signatures created by the attacker.
- Merely switching the issuer to the new key **does not invalidate old forged tokens** if verifiers still accept the old key.
- You may need to revoke old key trust, invalidate sessions/token generations, update JWKS/verifiers, and manage disruption.
- Historical document signatures require separate trust/timestamp policies and validation evidence.

### 5.4. Key loss with no valid copy

If an old symmetric DEK is completely lost:

- There is no general cryptographic way to recover the ciphertext.
- Generating a new DEK only enables encrypting new data.
- Search for authorized plaintext backups, key escrow, DR replicas, or upstream regeneration; if none exist, record data loss.

---

## 6. Eight-phase controlled key replacement workflow

### 6.1. Overview

```mermaid
flowchart TD
    A["1. Detect & triage"] --> B["2. Contain access and preserve evidence"]
    B --> C["3. Inventory impact and dependencies"]
    C --> D["4. Generate fresh approved key material"]
    D --> E["5. Distribute trust/capabilities to recipients"]
    E --> F["6. Cut over new Sign/Encrypt/Wrap"]
    F --> G["7. Migrate data and validate consumers"]
    G --> H{"8. Retirement / revocation / deletion gates"}
    H -->|"Not ready"| G
    H -->|"Approved"| I["Retire or destroy old material safely"]
```

### 6.2. Phase 1 — Detect, classify, and assign owner

Record at minimum:

```text
incident/rotation ID
affected logical key + immutable key ID/version
key type, algorithm, origin, owner, tenant/environment
reason = compromise | suspected | lost | planned | deprecated
first/last known exposure
business systems/data classes affected
incident commander and key custodian
```

Never paste raw keys into incident tickets, chat, or SIEM as “proof.” Preserve evidence in a controlled vault with chain of custody.

### 6.3. Phase 2 — Containment mindful of availability

Possible actions:

- Disable the old key/credential or revoke HSM/KMS grants.
- Block new distribution paths; halt unauthorized `Sign`, `Decrypt`, or `Unwrap`.
- Rotate/revoke compromised workload identities.
- Disable vulnerable endpoints or restrict network access.
- Invalidate tokens/sessions/trust per risk.
- Preserve logs, deployment manifests, and KMS events before retention purges them.

**Never automatically issue irreversible key deletion on the initial alert** if it destroys evidence or essential data; containment and deletion are separate decisions. Yet when a private signing key is clearly exposed, delaying trust revocation increases forgery risk.

### 6.4. Phase 3 — Inventory scope and dependencies

Determine:

- Who held raw keys or capabilities?
- Which DEKs/KEKs lie beneath in the key hierarchy?
- How many objects/versions, archives, backups, or replicas need the old key?
- What are the expirations/retentions of old JWTs/certs/messages/signatures?
- Across which KMSs/HSMs was the key exported/imported?
- All regions/accounts/tenants and offline consumers?
- Are plaintext DEKs, signing keys, or shared secrets cached?

Never declare “scope complete” while `UNKNOWN` entries remain.

### 6.5. Phase 4 — Generate **fresh independent** key material

- Use an approved KMS/HSM or CSPRNG with the right algorithm and length.
- Guarantee the new key is independent, never reimporting old exposed material.
- Verify key purpose, non-exportability, origin, tenant/environment.
- Assign an **immutable key ID/version**; record provenance and owner.
- Restrict IAM/grants by action/recipient.
- Verify cryptographic operations with test fixtures and negative tests.
- Never place private/raw material in app configs, issue trackers, or logs.

### 6.6. Phase 5 — Distribute valid keys/trust

For signing keys, publish the public verification key via an **authenticated trusted keyset**. For HMAC/secrets, distribute the **new secret** to verifiers via a secret manager with proper permissions. For envelopes, prepare readers to understand wrapped DEK/KEK references.

Each recipient must receive the right material/capability at the appropriate trust boundary. A successful `PUT JWKS` does not prove all verifiers fetched the new key.

### 6.7. Phase 6 — Cut over originator use

- New writes/signatures/MACs/wraps use the new key.
- Block old-key new-use in both the app **and provider** where possible.
- Attach immutable key IDs to artifacts/metadata so readers know the exact version.
- Monitor canaries/readiness across regions and service versions.
- Never retry using admin credentials when the provider denies old operations.

### 6.8. Phase 7 — Migrate, reconcile, and verify

- Stored ciphertexts: rewrap or re-encrypt depending on exposed keys and policy.
- Signed tokens: await expiry if planned and the old key is safe; revoke early on compromise.
- TLS/mTLS: update trust/certificates/key pairs and verify handshakes.
- HMAC: halt new creation and govern old-secret acceptance by risk.
- Reconcile stale jobs, caches, replicas, historical objects, and backups.
- Test DR restore/verify across old and new versions per still-valid purposes.

### 6.9. Phase 8 — Conditionally retire, revoke, or destroy

Closure decisions must be backed by evidence:

```text
new key used for all authorized new operations
old key not used for new operations
legacy decrypt/verify requirements explicitly handled
critical dependencies migrated/recovered or lawfully erased
old permissions/grants revoked or constrained
audit and incident evidence preserved
approval + deletion gates passed
```

**Retire differs from destroy.** When historical decryption is mandatory, the old key may be kept in KMS in a restricted state rather than deleted immediately.

---

## 7. Planned replacement differs from compromise incidents

### 7.1. Planned replacement

A scheduled cryptoperiod replacement can proceed as:

```text
K_old creates signatures/ciphertext.
Prepare K_new and publish reader/verifier support.
Cut over new-originator operations.
Allow old historical verify/decrypt for bounded period.
Migrate old dependencies where required.
Retire K_old after evidence gates.
```

When old material shows no signs of exposure, an **overlap** prevents downtime.

### 7.2. Emergency replacement

If an old private key/HMAC secret leaked:

- Accepting old signatures/MACs during an overlap lets the attacker keep forging.
- You may need to revoke old trust/disable operations **before** every consumer upgrades.
- Prepare session invalidation, business fallbacks, and communications.
- Never roll back to a compromised old key just because the new rollout hit a bug.
- Investigate forged artifacts across the entire exposure window.

### 7.3. Rollback eligibility

| Situation | Roll producer back to old key? | Notes |
|---|---|---|
| Planned rotation, old key safe and within cryptoperiod | Possible, with approval and provider policy checks. | Already-created new artifacts still need support. |
| New key misconfigured, old key uncompromised | Can be considered. | Do not drop new trust prematurely. |
| Old private key leaked | **Should not**. | Forward-fix to a clean key. |
| Old DEK leaked | Do not treat old encryption as safe. | Re-encrypt with a fresh DEK. |
| Old algorithm banned | Generally no. | Use new approved algorithm. |
| Old key destroyed/lost | Impossible. | DR/restore or record data loss. |

### 7.4. RTO and security trade-off

In a key-compromise incident, the goal may not be **zero downtime** at all costs. A controlled outage can be better than continuing to trust a compromised signing key.

Decisions must reflect severity, blast radius, business criticality, evidence, and incident commander approval—never apply a default planned-rotation strategy to every incident.

---

## 8. Key inventory: to replace keys, you must know where they live

### 8.1. Key identity is not an alias

Example:

```text
logicalName: billing-kek-current
alias:      kms/billing-current
oldKeyId:   immutable-kms-key-227
newKeyId:   immutable-kms-key-381
```

After cutover, the alias points to `newKeyId`, yet older wrapped DEKs may record `oldKeyId`. If the inventory stores only aliases, dependency discovery will be incomplete.

### 8.2. Recommended inventory fields

| Field | Role |
|---|---|
| `immutableKeyId`, `materialVersion` | Specific key material. |
| `logicalKeyName`, `aliasHistory` | Business name and cutover history. |
| `keyType`, `algorithm`, `strength` | Crypto policy checks. |
| `purpose`, `allowedOperations` | Prevents confusing Sign, Decrypt, Wrap. |
| `keyOrigin`, `providerRef`, `nonExportable` | Provenance and custody. |
| `ownerTenant`, `environment`, `dataClassification` | Scope and blast radius. |
| `state`, `cryptoperiod`, `retireAt` | Usage lifecycle. |
| `compromiseStatus`, `incidentRef` | Blocks rollback and governs trust. |
| `recipients`, `grants`, `policies` | Actual usage permissions. |
| `wrappedDekRefs`, `objectVersions`, `backupRefs` | Data dependencies. |
| `replacementOperationId`, `replacementKeyId` | Old → new lineage. |
| `lastVerifiedAt`, `verificationSource` | State evidence. |
| `deletionEligibility`, `retentionUntil` | Destruction criteria. |

Never store raw private keys, plaintext DEKs/KEKs, or passphrases in the inventory.

### 8.3. Dependency graph

```mermaid
flowchart TB
    Old["Old KEK (KMS key v3)"] --> A["Wrapped DEK-A"]
    Old --> B["Wrapped DEK-B"]
    A --> V1["Invoice current object"]
    B --> V2["Invoice historical version"]
    Old --> Z["Archive/backup envelope"]
    Old --> Grant["KMS grants and readers"]
    New["New KEK (v4)"] --> C["New wrapped DEKs"]
    C --> V3["New objects"]
```

Looking at the graph shows **replace key** cannot finish merely by switching an alias while edges into the old key remain.

### 8.4. UNKNOWN status must block deletion

An unscannable archive or a long-offline mobile client:

```text
dependencyStatus=UNKNOWN
reason=unavailable-for-verification
```

Never report `MIGRATED` or delete an old KEK when safety cannot be proven.

---

## 9. Replacing DEKs for symmetric data

### 9.1. When must a DEK be replaced?

- Raw DEK leaked/suspected exposed.
- DEK usage/nonce limit or cryptoperiod exhausted.
- Algorithm/mode or key size no longer permitted.
- Data moved to a new trust boundary/tenant.
- Compliance requires re-encryption with fresh material.

### 9.2. DEK replacement workflow

```text
1. Identify the exact object and immutable generation affected.
2. Authorize the migration actor/workload, scope, and key usage.
3. Fetch ciphertext + old envelope from a trusted source.
4. Decrypt under old DEK/KEK via an approved path.
5. Verify the old object's AEAD tag and authenticated context.
6. Generate independent DEK_new via CSPRNG/KMS.
7. Encrypt plaintext using approved AEAD with a fresh nonce.
8. Wrap DEK_new under approved KEK, binding context.
9. Store new ciphertext/envelope version via conditional commit.
10. Verify decrypt/tag and new mapping before switching active pointer.
11. Check backups/replicas/noncurrent versions and audit.
12. Clear plaintext/key buffers best effort; never log secrets.
```

### 9.3. Why must the AEAD tag be verified?

Never take unauthenticated data from an old ciphertext and re-encrypt it as valid. If an attacker modified the ciphertext/metadata, tag/AAD verification on the old object must fail before treating the data as trustworthy plaintext.

### 9.4. AES-GCM nonces and fresh keys

With AES-GCM, reusing `(key, nonce)` for different plaintexts is a severe failure.

When replacing a DEK:

- Use a fresh DEK and valid nonce scheme.
- Never reuse the old DEK with an old nonce for modified payloads.
- Guarantee uniqueness across chunks/retries.
- For multipart objects, enforce authenticated manifests and unique nonces per protocol.

### 9.5. Re-encryption does not erase old ciphertext copies

Even after writers switch to new ciphertexts:

```text
old object version
old backup snapshot
CDN/cache copy
attacker-held old ciphertext
```

may still exist. If the old DEK leaked, an attacker can still decrypt **the old ciphertext copy they hold**. Replacement limits future exposure; it does not rewrite history.

---

## 10. Replacing KEKs and managing envelope encryption

### 10.1. KEKs have a larger blast radius than a single DEK

One KEK protects hundreds of thousands or millions of DEKs. If the KEK is lost/disabled, many objects become undecryptable; if raw KEK material leaks, many DEKs may be affected.

### 10.2. Replacing a KEK via rewrap when no compromise occurred

```mermaid
flowchart LR
    Old["DEK-A wrapped by KEK-v3"] --> Unwrap["Authorized unwrap"]
    Unwrap --> Wrap["Wrap same DEK-A under KEK-v4"]
    Wrap --> New["Wrapped DEK-A v4"]
    Cipher["Payload ciphertext AES-GCM under DEK-A"] --> Keep["Keep body unchanged"]
    New --> Commit["Commit versioned envelope"]
    Keep --> Commit
```

A rewrap can change only wrapped-DEK metadata if content AAD does not directly bind the mutable KEK reference. Verify your exact design.

### 10.3. Content AAD and wrapping context should be separated

Example:

```text
contentAAD = canonical(
  "object-content-v1",
  tenantId,
  immutableApplicationObjectId,
  stableContentKeyId,
  encryptionAlgorithm
)

wrapContext = canonical(
  "dek-wrap-v1",
  tenantId,
  immutableApplicationObjectId,
  wrappingKeyId,
  stableContentKeyId
)
```

If content AAD already embedded `wrappingKeyId=v3`, changing it to v4 breaks the GCM tag. Never promise that rewrapping “never touches payloads” if the protocol bound metadata otherwise.

### 10.4. When the old KEK is compromised

Assess:

- Is there evidence the raw KEK leaked, or were only KMS `Decrypt` grants abused?
- Could the attacker hold old wrapped DEKs/ciphertexts?
- Are plaintext DEKs in caches/logs/backups?
- Does the KEK wrap keys across multiple tenants?
- Must data be re-encrypted under fresh DEKs?
- Do retention/legal holds and DR allow migration/deactivation?

**Rewrapping only changes the DEK protection layer**; it does not make attackers forget DEKs they already extracted.

### 10.5. Provider-managed rotation differs from full replacement

A KMS may automatically rotate internal key material of the **same logical KMS key** while keeping old ciphertexts decryptable. Do not assume that equals replacing the entire KMS key resource or migrating data.

Selecting a new KEK resource can require new IAM/grants, a new key ID, batch rewrap/re-encryption, and separate reference migration.

---

## 11. Replacing private signing keys and trust bindings

### 11.1. Signing keys differ from symmetric encryption keys

With asymmetric signing:

```text
Private key S_old -> Sign artifacts
Public key  P_old -> Verify historical artifacts

Private key S_new -> Sign future artifacts
Public key  P_new -> Verify new artifacts
```

Replacing a private key does not mean deleting the old public key. If the old private key was **not compromised**, the old public key may still be needed to verify historical signatures.

### 11.2. Planned replacement

1. Generate a fresh key pair inside an HSM/approved boundary.
2. Verify public/private pairing and key attributes.
3. Publish the new public key via trusted JWKS/PKI/registry.
4. Wait for verifier readiness/cache propagation.
5. Cut over new Sign operations to S_new.
6. Halt new signing with S_old via IAM/HSM usage state.
7. Retain P_old for historical verification per token expiry/retention.
8. Revoke/destroy old private material once policy permits.

### 11.3. Compromise incident

If S_old leaked:

- The attacker can forge signatures that P_old still verifies cleanly.
- Leaving P_old in the active trustset can allow ongoing forgery acceptance.
- You may need to remove P_old from active verification trust, invalidate credentials, and enforce server-side revocation/version policies.
- Historical document signatures must be evaluated with appropriate timestamp/trust evidence—**a leaked private key does not make prior signatures mathematically invalid**.

### 11.4. `Sign` permission does not mean the key was exported

If a private key is non-exportable in an HSM and a workload received unauthorized `Sign` rights, that is **unauthorized key use**. Do not assume raw private key extraction without evidence; yet the generated signatures can cause equivalent business harm.

Check `CKA_SIGN`/attributes, grants, identities, and business authorization; replacing the key does not substitute for fixing a signing oracle.

### 11.5. JWT `kid` is only a selector

A JWT header:

```json
{"alg":"EdDSA","kid":"sign-v4"}
```

Verifiers should resolve `kid` only within the trusted keyset for the right issuer and policy, checking signature, `exp`, `nbf`, `aud`, issuer, and session revocation. Never fetch an arbitrary JWK URL declared inside the token.

---

## 12. Replacing HMAC keys/shared secrets and two-sided synchronization

### 12.1. HMAC has no public verifier

An HMAC secret is held by both producer and verifier. Therefore:

- Distributing the new secret to verifiers must use a protected channel and IAM.
- Verifiers holding the secret can also create MACs.
- Keeping the old secret during an overlap increases the number of exploitable secrets.
- Overlap duration must be bounded and risk-reviewed.

### 12.2. Planned replacement

```text
T0: Producer v1, verifier trusts {v1}
T1: Distribute v2 to verifier via secrets manager
T2: Verifier trusts {v1,v2} with known key/version selector
T3: Producer uses v2
T4: Old messages expire/drain, verifier drops v1
T5: Revoke/destroy old secret under policy
```

For protocols lacking a key-version selector, you may need to check a **small, explicitly allowed set of keys**, avoiding brute-forcing all keys or leaking info via response/timing differences.

### 12.3. When the secret leaked

Never extend dual-acceptance indefinitely just to avoid downtime. Cut over to the new secret and stop accepting old MACs per incident policy. Invalidate old messages/sessions, add replay controls, and assess attacker-generated messages.

### 12.4. Key derivation and differences

If a master secret uses HKDF to derive multiple keys, replacing the master secret changes all derived material. Enforce domain separation, purpose-specific key IDs/versions, and migration for legacy data. Never assume changing a salt/public label replaces an exposed master secret.

---

## 13. Replacing TLS/mTLS and SSH keys: Keys, certificates, and trust chains

### 13.1. Replacing a TLS private key differs from renewing a certificate

```text
TLS private key:  private signing/authentication material
TLS certificate: binds public key to subject under issuer trust
CA chain:        trust hierarchy
```

Renewing a certificate while keeping the same key pair is not a full key replacement.

When a private key is compromised, generate a **new key pair**, issue a new certificate, deploy it, and revoke the old certificate/trust per CA/PKI policy.

### 13.2. Planned TLS/mTLS rollout

- Prepare a new keypair/certificate with correct SAN, EKU, and chain.
- Verify client trust stores and CA/intermediate compatibility.
- Canary deploy and monitor TLS handshake errors.
- Rolling rollout of server identity/cert configs.
- For mTLS clients, ensure server trust/allowlists update before client cutover.
- Verify credential caches, key manager reloads, and session resumption semantics.
- Revoke old cert/key per plan.

### 13.3. TLS private key incidents

Required steps:

- Revoke the certificate if appropriate.
- Replace the keypair/cert across all endpoints/regions.
- Assess MITM/impersonation possibility during the exposure window.
- Check services still trusting/pinning the old cert.
- Never assume CRL/OCSP is checked identically by every client.
- Never dump TLS traffic secrets to “diagnose.”

### 13.4. SSH host key replacement

Host key rotation must protect the **host identity → trusted public key** mapping. Never simply wipe `known_hosts` and disable host-key verification.

If a host private key leaks:

- Issue a new host key.
- Update trusted host key records over a protected channel.
- Restrict/terminate trust in the old key per risk.
- Investigate spoofed hosts/sessions during the exposure window.

### 13.5. SSH user key replacement

Replacing a user public/private pair must address:

- Authorized keys and granting IAM.
- Endpoint/bastion configurations.
- Known copies of the private key and agent forwarding.
- Old-key revocation and access logs.
- Never ask users to send their private key via ticket/chat for verification.

---

## 14. KMS/HSM: Replacing keys while preserving key custody

### 14.1. Key replacement does not require exporting raw KEKs

An HSM can generate a new key object and perform key wrapping/rewrapping **inside the module**. With an approved workflow, the raw KEK never leaves the module.

Never prioritize “faster migration” over non-exportability policies.

### 14.2. Key operation attributes

| Operation/attribute | Considerations during replacement |
|---|---|
| `SIGN` | Old signing grants stopped; new signing key has right purpose. |
| `VERIFY` | Public trust of old/new versions per policy. |
| `ENCRYPT` | New-originator use only under approved key. |
| `DECRYPT` | Historical ciphertext path by key ID/retention. |
| `WRAP/UNWRAP` | Source/destination KEKs and data-key lifecycles. |
| `DERIVE` | Master key/context versions, derived-key dependencies. |
| `EXPORT/IMPORT` | Approval, origin/provenance, wrapping mechanisms. |
| `DISABLE/DESTROY` | Dependencies, SoD, actual provider state. |

PKCS#11 typically uses attributes like `CKA_SIGN`, `CKA_DECRYPT`, `CKA_WRAP`, `CKA_UNWRAP`, `CKA_EXTRACTABLE`; actual semantics depend on key type/token/vendor.

### 14.3. Granting new permissions does not remove old ones

If you create `newKeyId` and update the app, old KMS grants may remain. You must:

```text
create/authorize new grants
verify current workload uses new key
disable/revoke old new-use grants
audit actual state
limit historical use when justified
```

### 14.4. KMS `Decrypt` success does not prove business validity

A backend holding broad `Decrypt` rights can be exploited as a **confused deputy**. Before unwrapping a DEK, validate user and resource/tenant against a trusted registry, then enforce KMS IAM/encryption context on top.

Replacing the KEK will not fix an authorization flaw if the service role still permits decrypting any tenant.

### 14.5. Import/reimport capabilities

Reimporting the same raw bytes into an imported key **is not a fresh replacement**, even if the resource status changes. When old material leaked, you must use independent fresh material; verify BYOK origin, import tokens/sessions, HSM custody, exportability, and audits.

---

## 15. Key selection and backward compatibility during transition

### 15.1. Writers and readers move at different paces

```text
Before:
 writer encrypt/sign with K_old
 reader decrypt/verify with K_old

Transition:
 reader supports {K_old,K_new} where safe
 writer switches new operations to K_new

After:
 writer uses K_new
 reader only allows K_old for approved historical uses, if any
```

**Reader compatibility before writer cutover** reduces errors in planned replacement. When the old key is compromised, you may need to prioritize revocation and accept disruption.

### 15.2. Key/version inside artifacts

Envelope example:

```json
{
  "formatVersion": 2,
  "contentKeyId": "dek-opaque-241",
  "wrappingKeyId": "kms-immutable-kek-84",
  "algorithm": "AES-256-GCM",
  "objectGeneration": "invoice-7821-gen-08"
}
```

JWS example:

```json
{"alg":"EdDSA","kid":"issuer-a-sign-v5"}
```

**Selectors are not authority.** Every key reference must be checked against a trusted registry, scope, algorithm, and issuer/tenant/purpose.

### 15.3. Never try every key until decryption succeeds

Wrong:

```text
for each KMS key in account:
    attempt decrypt until it works
```

This wastes resources, risks cross-tenant data leakage, creates oracles, and breaks auditing. Select the right key via authenticated metadata/registry and verify allowed operations.

### 15.4. Active alias vs immutable key ID

`alias/current` can change. Stored ciphertexts, signed artifacts, and audits must record **specific key material/versions**, never relying on the current alias to infer history.

### 15.5. Never accept algorithm downgrades

When old and new keys coexist, verifiers/readers must not let callers force a deprecated weak algorithm. Bind algorithm/purpose in the trusted key record rather than trusting token/envelope headers alone.

---

## 16. Planned cutover, emergency cutover, and rollback

### 16.1. Planned: layer-by-layer preparation

```mermaid
sequenceDiagram
    participant Owner as Key custodian
    participant KMS as KMS/HSM
    participant Registry as Trusted key registry
    participant Reader as Reader/Verifier fleet
    participant Writer as Writer/Signer fleet
    Owner->>KMS: Generate K_new
    KMS-->>Registry: Immutable key ID and approved attributes
    Owner->>Registry: Publish new trust/decrypt capability
    Registry-->>Reader: New key version available
    Reader-->>Owner: Readiness evidence
    Owner->>Writer: Cutover new use to K_new
    Writer-->>Owner: New-use telemetry
    Owner->>Registry: Migrate old dependencies
    Owner->>KMS: Restrict/retire old key after gates
```

### 16.2. Emergency: Do not let availability break containment

If the old key is compromised:

```text
contain old credential/operation
generate and validate new key
publish new trust
force producers and consumers to switch
invalidate compromised old acceptance
reconcile affected artifacts/data
```

Full normal “dual acceptance” may not be safe. Policy for accepting old verification must be approved by Security/Incident Commander based on forgery risk.

### 16.3. Rollback does not undo already-generated ciphertexts/signatures

If new tokens were signed with the new key, rolling the signer back to the old key does not erase those new tokens. If new objects were encrypted under a new DEK/KEK, readers must still support them.

Never delete new keys/trust during a rollback without checking artifacts already created.

### 16.4. Conditions forbidding rollback

- Old raw key leaked or serious compromise grounds exist.
- Old algorithm/mode is no longer secure/permitted.
- Old key's originator cryptoperiod or usage limits were exceeded.
- Old key was destroyed/lost.
- Security revoked trust and mandated forward-fix.
- Regulatory policy forbids reactivation.

### 16.5. A feature flag is not key custody

A flag `enableNewKey=true` does not generate keys, block old grants, protect key storage, or confirm actual KMS state. You need a control plane, IAM/provider checks, and separate auditing.

---

## 17. Key replacement and access decisions before crypto operations

### 17.1. Who is allowed to execute replacement?

A key replacement workflow typically requires permissions to:

```text
Create/Generate new key
Change policy/alias/grants
Wrap/Unwrap or ReEncrypt data keys
Update trust stores/JWKS
Disable/retire old key
Schedule destruction
```

There is no reason a routine writer service should hold all these permissions.

### 17.2. Separation of duties

- **Key custodian:** manages key origin/lifecycle, approvals.
- **Application owner:** updates key references/reader compatibility, business authz.
- **Security/incident response:** assesses compromise, containment, and evidence.
- **SRE/platform:** rollout, rollback, DR, and monitoring.
- **Auditor:** inspects metadata/logs, needs no raw secrets.
- **Data governance:** retention/legal hold and data erasure decisions.

Keys with large blast radii may require dual-control/quorum before destruction or export.

### 17.3. Decisions before Decrypt/Unwrap

Even a migration worker with broad KMS rights must validate:

```text
subject/workload identity
operation type
approved incident/rotation ID
tenant/object generation
immutable old and new key IDs
source/destination wrapping context
key lifecycle state
migration lease/expiry
allowed data class/region
```

Never take arbitrary old/new KMS IDs from clients as input to a privileged `ReEncrypt` endpoint.

### 17.4. Preventing key substitution during trust updates

Publishing a new public key must verify provenance/issuer/certificate chain and approvals. If an attacker injects their own public key into JWKS, they can forge valid signatures against verifiers trusting the poisoned registry.

### 17.5. Fail closed before dangerous operations

If inventory, approval, or KMS key state cannot be queried, never “allow migration temporarily.” For actions risking data loss/key destruction, `UNKNOWN` must block or enter an approved exception workflow—never default to `PERMIT`.

---

## 18. Versioning, object metadata, and historical copies

### 18.1. One object path can depend on multiple keys

When object storage enables versioning:

```text
bucket/invoices/7821.pdf:
  current v3    -> DEK-C -> KEK-v4
  historical v2 -> DEK-B -> KEK-v3
  historical v1 -> DEK-A -> KEK-v2
```

Replacing KEK-v3 and looking only at current v3 is **not enough**. Noncurrent versions, backups, and archives may still depend on v3 or v2.

### 18.2. Metadata needed for decryption after replacement

| Field | Why store it | What to protect |
|---|---|---|
| `formatVersion` | Parse envelope properly. | Schema allowlist, anti-downgrade. |
| `applicationObjectId/generation` | Immutable context. | Trusted identity/anti-rollback. |
| `contentAlgorithm` | Choose right AEAD. | Approved algorithm policy. |
| `contentKeyId` | Payload keying material. | Stable reference. |
| `nonce/tagLocation` | Verify AES-GCM. | No modification/reuse of nonce; integrity. |
| `wrappedDek` or reference | Unwrap DEK safely. | Must not contain raw DEK. |
| `wrappingKeyId/version` | Resolve historical KEK. | Immutable ID, trusted mapping. |
| `aadSchemaVersion` | Reconstruct expected AAD. | Canonical format. |
| `storageVersionId` | Actual version. | Registry and authorization. |
| `replacementGenerationId` | Migration lineage. | Versioned atomic commit. |
| `migrationStatus` | Progress PASS/FAIL/UNKNOWN. | Reconciliation and auditing. |

### 18.3. Metadata can be attacked too

An attacker able to modify metadata may try altering `tenantId`, `kekId`, `algorithm`, `nonce`, or `wrappedDEK`. The AES-GCM authentication tag authenticates only the ciphertext and **the actual AAD passed to encryption**; it does not automatically protect all JSON fields/metadata.

Use a trusted registry, canonical AAD, authenticated envelopes/manifests, and policy allowlists. Never read `tenantId` from an untrusted blob and treat it as proof of access rights.

### 18.4. Storage version IDs may be unknown at encryption time

Some object stores assign storage version IDs only after PUT. You cannot honestly place a not-yet-existing ID inside content AAD. Assign an **immutable application generation ID** beforehand, then record its mapping to the real version ID in a controlled registry after PUT.

### 18.5. Anti-rollback during key replacement

An old ciphertext with a valid tag can still be a replayed version. Readers must determine **which version is still permitted**, via trusted current pointers/monotonic revisions or archival policies. Cryptographic validation does not replace business authorization and anti-rollback state.

---

## 19. Migrating stored ciphertexts safely

### 19.1. Choosing the right action

| Situation | Action to consider |
|---|---|
| Planned KEK replacement, DEKs unexposed | Rewrap DEKs; body may remain unchanged. |
| KEK leaked, DEKs at risk of unwrap | Evaluate DEK replacement/re-encryption, not only rewrap. |
| Raw DEK leaked | Fresh DEK + re-encrypt affected data. |
| Algorithm banned | Re-encrypt with approved algorithm/protocol. |
| KMS/account migration | Target key and rewrap/re-encrypt per provider semantics. |
| Key lost, no decrypt path | Cannot reconstruct plaintext from ciphertext; seek recovery path or record data loss. |

### 19.2. Single-object workflow

```mermaid
flowchart TD
    Start["Select immutable object version"] --> Auth["Authorize migration and both keys"]
    Auth --> Read["Read ciphertext + trusted envelope"]
    Read --> Old["Decrypt old data and verify integrity"]
    Old --> New["Generate fresh key material"]
    New --> Encrypt["Re-encrypt or rewrap as approved"]
    Encrypt --> Stage["Write immutable new generation"]
    Stage --> Check["Verify decrypt/tag/context/metadata"]
    Check --> Commit{"Conditional commit succeeds?"}
    Commit -->|"YES"| Active["Switch active reference and audit"]
    Commit -->|"NO"| Retry["Reconcile version conflict and retry safely"]
```

Always check the **old AEAD tag/AAD** before trusting plaintext, and the **new AEAD tag/AAD** after migration. Never loop through arbitrary keys trying to decrypt when checks fail.

### 19.3. Application-level atomicity

If ciphertext and envelope live in two separate objects, two PUTs are not inherently an atomic transaction. Options include:

- Immutable generations and versioned manifests.
- Conditional writes/compare-and-swap pointers.
- Transactional registry commits.
- Commit markers and idempotent retries.
- Garbage-collecting old material only after readers and DR transition.

Never delete old references before the new object can be decrypted/verified.

### 19.4. Multi-worker batch migration

- Partition by tenant, key version, data class, region.
- Use operationId/idempotency tokens, leases, and bounded concurrency.
- KMS throttling: retry with backoff/jitter, not unbounded parallelism.
- Retries must never reuse `(DEK, nonce)` with different plaintext.
- Track checkpoints, logs, failed items, and orphaned envelopes.
- Measure KMS costs, object PUT/GET, egress, audit events.
- Never exclude `FAILED` or `UNKNOWN` from completion denominators.

### 19.5. Retention locks and archives

Objects under legal hold/Object Lock may not be overwritable. Migration can create a new generation while the old version remains with its key dependency. Separate **switching active read paths** from **deleting legacy data**, while honoring retention.

---

## 20. Java 17: Demo replacing an Ed25519 signing key and revoking old trust

This example simulates **compromise response**:

1. Starts with an old signing pair and a validly signed artifact.
2. Generates a **new independent Ed25519 pair**.
3. Registers the new public key in the trusted verifier registry.
4. Switches the active signing key to the new private key.
5. Marks the old verifier entry `REVOKED` per incident assumption.
6. Proves new artifacts verify while old artifacts are rejected **by policy**, even though old signatures remain mathematically valid.

This is an **in-memory demo** without real KMS/HSM or issuer/JWKS connections. In production, private keys should stay non-exportable inside an HSM/provider when policy requires, and trust updates must go through an authenticated control plane.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PublicKey;
import java.security.Signature;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public final class ReplaceSigningKeyDemo {

    private static final byte[] DOMAIN =
            "PAYMENT-SETTLEMENT:v1:".getBytes(StandardCharsets.UTF_8);

    enum TrustState { ACTIVE_VERIFY, REVOKED }

    // Demo only: byte[] is mutable; production requires defensive copies.
    record SignedArtifact(
            String immutableKeyId,
            byte[] canonicalPayload,
            byte[] signature) {}

    record VerifierEntry(
            PublicKey publicKey,
            TrustState state) {}

    private final Map<String, VerifierEntry> trustedKeys =
            new HashMap<>();

    private String activeKeyId;
    private KeyPair activeKeyPair;

    static KeyPair generateFreshKeyPair()
            throws GeneralSecurityException {
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("Ed25519");
        return generator.generateKeyPair();
    }

    void initialize(String keyId, KeyPair pair) {
        if (activeKeyId != null) {
            throw new IllegalStateException("Already initialized");
        }
        if (trustedKeys.containsKey(keyId)) {
            throw new IllegalArgumentException("Duplicate ID");
        }

        trustedKeys.put(keyId, new VerifierEntry(
                pair.getPublic(), TrustState.ACTIVE_VERIFY));
        activeKeyId = keyId;
        activeKeyPair = pair;
    }

    static byte[] canonicalPayload(String approvedRecord) {
        byte[] body = approvedRecord.getBytes(StandardCharsets.UTF_8);
        byte[] message = new byte[DOMAIN.length + body.length];
        System.arraycopy(DOMAIN, 0, message, 0, DOMAIN.length);
        System.arraycopy(body, 0,
                message, DOMAIN.length, body.length);
        return message;
    }

    SignedArtifact sign(String simulatedApprovedRecord)
            throws GeneralSecurityException {

        // Production: authorization, canonical business records,
        // purpose/domain checks and quota BEFORE HSM Sign.
        byte[] message = canonicalPayload(simulatedApprovedRecord);
        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(activeKeyPair.getPrivate());
        signer.update(message);

        return new SignedArtifact(
                activeKeyId, message, signer.sign());
    }

    boolean verify(SignedArtifact artifact)
            throws GeneralSecurityException {

        Objects.requireNonNull(artifact);

        VerifierEntry entry = trustedKeys.get(
                artifact.immutableKeyId());

        if (entry == null
                || entry.state() != TrustState.ACTIVE_VERIFY) {
            return false;
        }

        byte[] payload = artifact.canonicalPayload();
        if (payload.length < DOMAIN.length) {
            return false;
        }
        for (int i = 0; i < DOMAIN.length; i++) {
            if (payload[i] != DOMAIN[i]) {
                return false;
            }
        }

        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(entry.publicKey());
        verifier.update(payload);
        return verifier.verify(artifact.signature());
    }

    void replaceCompromisedKey(
            String oldKeyId,
            String newKeyId,
            KeyPair newIndependentPair) {

        if (!oldKeyId.equals(activeKeyId)) {
            throw new IllegalArgumentException("Unexpected old ID");
        }
        if (newKeyId.equals(oldKeyId)
                || trustedKeys.containsKey(newKeyId)) {
            throw new IllegalArgumentException("Not a fresh ID");
        }

        // Production: verify HSM provenance, IAM, approval,
        // authenticated distribution, readiness and audit.
        trustedKeys.put(newKeyId, new VerifierEntry(
                newIndependentPair.getPublic(),
                TrustState.ACTIVE_VERIFY));

        VerifierEntry old = trustedKeys.get(oldKeyId);
        trustedKeys.put(oldKeyId, new VerifierEntry(
                old.publicKey(), TrustState.REVOKED));

        activeKeyId = newKeyId;
        activeKeyPair = newIndependentPair;
    }

    public static void main(String[] args)
            throws GeneralSecurityException {

        ReplaceSigningKeyDemo demo =
                new ReplaceSigningKeyDemo();

        demo.initialize("issuer-sign-v1", generateFreshKeyPair());
        SignedArtifact old = demo.sign("settlement-001");

        System.out.println("Old initially accepted: "
                + demo.verify(old));

        demo.replaceCompromisedKey(
                "issuer-sign-v1", "issuer-sign-v2",
                generateFreshKeyPair());

        SignedArtifact current = demo.sign("settlement-002");

        System.out.println("New accepted: "
                + demo.verify(current));

        System.out.println("Old revoked: "
                + !demo.verify(old));

        byte[] changed = current.canonicalPayload().clone();
        changed[changed.length - 1] ^= 1;

        SignedArtifact tampered = new SignedArtifact(
                current.immutableKeyId(),
                changed, current.signature());

        System.out.println("Tampering rejected: "
                + !demo.verify(tampered));
    }
}
```

### 20.1. Expected output

```text
Old initially accepted: true
New accepted: true
Old revoked: true
Tampering rejected: true
```

This is the **expected output by Java 17 logic**, not an assertion of having compiled or tested against a physical HSM.

### 20.2. What is demonstrated?

- Generates a fresh key pair rather than repointing an alias to the same raw material.
- Verifier picks the public key from a trusted registry by immutable key ID.
- New Sign operations use the fresh private key.
- Old trust is intentionally rejected per incident policy.
- Signatures over modified payloads fail verification.
- No raw secrets are written to audit logs.

### 20.3. Security limitations

- The JVM may retain the old private key in heap/GC; overwriting `activeKeyPair` does not guarantee secure zeroization.
- `HashMap` is not thread-safe; updating multiple services/JWKS requires versioned atomic control-plane rollouts.
- Demo does not authenticate callers or enforce approved business transaction checks.
- `SignedArtifact` holds mutable byte arrays; production requires defensive copying and schema/protocol canonicalization.
- Lacks JWT `iss/aud/exp/nbf`, sessions, historical signature trust validation, or reliable timestamps.
- Lacks KMS/HSM IAM/grant revocation, attestation, audit integrity, or key pinning.
- Immediate revocation can cause outages; compromise cases must weigh containment and notifications per policy.
- `old rejected` does not prove external copies of old tokens cannot be used where other verifiers have not yet received the trust update.

### 20.4. Production boundary

```text
Signer service -> HSM Sign(new immutable key ID, approved payload)
Verifier fleet -> trusted issuer-specific public key registry
Control plane  -> revoke old Sign grants and trust, audit/readiness
Incident team  -> invalidate sessions and investigate forgery window
```

Verifiers never need to know the raw private key.

---

## 21. Pseudocode for replacing a DEK after compromise

Below is **pseudocode**, not the SDK of any specific KMS:

```text
replaceDekForObject(objectGenerationId, incidentOperationId):

  assert authenticatedMigrationWorkload
  assert approvedIncidentScope(incidentOperationId)
  assert authorizedObjectAndTenant(objectGenerationId)
  assert oldKeyRef resolved from trusted registry

  original = getImmutableCiphertextAndEnvelope(objectGenerationId)
  verify envelope identity, metadata and AAD

  oldDek = authorizedKmsUnwrap(
      original.wrappedDek,
      original.oldKekImmutableId,
      original.oldWrapContext)

  plaintext = aeadDecryptAndVerify(
      oldDek,
      original.nonce,
      original.ciphertext,
      trustedOriginalAAD)

  freshDek = kmsGenerateFreshDataKey(
      approvedNewKekId,
      approvedNewWrapContext)

  newNonce = secureUniqueNonceFor(freshDek)

  newCiphertext = aeadEncrypt(
      freshDek, newNonce, plaintext, newTrustedAAD)

  newEnvelope = wrapAndFormatNewDek(
      freshDek,
      approvedNewKekId,
      newContentKeyId,
      newWrapContext)

  stage new immutable object generation + new envelope
  verify AEAD decrypt/tag, size, identity and manifest
  conditionalCommitNewGeneration(expectedOldGeneration)
  record audit and key dependency lineage

  clear plaintext and key buffers best effort
  schedule approved cleanup of old dependencies
```

### 21.1. Nonce reuse on retries

If a worker times out and retries with the same `(DEK, nonce)` on different plaintext, AES-GCM can break catastrophically. Generate a **fresh DEK per immutable attempt/generation** or replay the exact already-created ciphertext bytes rather than re-encrypting altered content under the same nonce.

### 21.2. Never turn integrity failures into “try another key”

An AEAD tag/AAD mismatch must fail safely and trigger investigation; never loop over all KEKs, drop the tag, or return partial plaintext.

### 21.3. Limits of Java memory hygiene

An SDK may return a plaintext DEK to the app. Zeroing arrays in Java is only best effort: crypto providers and GC may hold copies. When policy requires never-exportable keys, perform KMS/HSM operations inside the proper module boundary rather than simulating them in raw configs.

### 21.4. Provider semantics are non-uniform

Different KMSs expose varying `GenerateDataKey`, `ReEncrypt`, `WrapKey`, `UnwrapKey` APIs and policy/region restrictions. Never assume a cross-account rewrap keeps key material wholly inside the HSM; check the real provider contract.

---

## 22. Multi-region and data copies

### 22.1. One key hierarchy spans multiple locations

```text
Primary:
  object g3 -> DEK-v3 -> KEK-region-A

Replica:
  object g3 -> DEK-v3 -> wrapped under KEK-region-B

Archive:
  object g1 -> DEK-v1 -> KEK-legacy
```

Replacing the primary KEK does not automatically replace regional KEKs, replicas, or archival envelopes.

### 22.2. Things to verify

- Destination KMS key resources, grants, and IAM.
- Source decrypt / destination wrap permissions.
- Encryption context/AAD and data residency.
- Object version/manifest/metadata replication.
- Source outage assumptions and key recovery paths.
- Imported/BYOK key custody and provenance.
- Isolated restore tests where possible.

**Never export raw KEKs to another region if non-exportable policy forbids it.**

### 22.3. RPO/RTO must be tied to decryptability

Counting object copies or replication events does not prove DR works. Execute:

```text
restore ciphertext + wrapped DEK/manifest
resolve approved immutable key refs
authorize DR principal
unwrap/re-encrypt as required
verify AEAD tag and object identity
audit result
```

---

## 23. Incident response by key type

### 23.1. Leaked private JWT signing key

1. Identify issuer/key version and scope of distributed artifacts.
2. Block old signing grants; patch CI/log/storage leaks.
3. Generate a fresh independent pair in KMS/HSM.
4. Publish authenticated new public trust.
5. Migrate issuers/verifiers and block compromised old trust per policy.
6. Invalidate affected sessions/token families.
7. Investigate forged JWTs across the plausible exposure window.
8. Checking `iat` is insufficient against forgery: an attacker can set a fake `iat`.

### 23.2. Raw DEK leaked via crash dump

1. Halt unsafe dumps/logs and restrict broad debug storage access.
2. Preserve evidence under strict controls.
3. Map DEK ID to affected object generations/tenants.
4. Generate a fresh DEK and re-encrypt; verify AEAD tags.
5. Handle old versions/backups/snapshots and residual risks.
6. Improve memory handling and add negative log-leak tests.

### 23.3. Raw KEK leaked

A KEK can unwrap multiple wrapped DEKs offline if the attacker holds wrapped blobs. Assess the full DEK graph/ciphertext exposure; rewrap reduces future dependence yet does not by default protect old ciphertexts. You may need to replace DEKs/re-encrypt data within scope.

### 23.4. KMS identity compromised while KEK remains non-exportable

An account abusing `Decrypt` may have received plaintext DEKs without the raw KEK leaving the HSM. Revoke the principal/grants, investigate API calls, access scope, and business authorization; decide KEK/DEK replacement based on evidence and risk rather than guessing.

### 23.5. Preserving evidence without spreading secrets

Never paste raw private keys/DEKs into tickets, chat, SIEM, or email to “prove exposure.” Use controlled evidence storage, secret references, and chain of custody.

---

## 24. Crypto-shredding, deletion, and legal holds

### 24.1. Destroying the old key differs from replacing it

**Cryptographic erasure** can make ciphertexts undecryptable under a threat model if keys/copies/recovery paths no longer exist. However:

- Multiple key escrow/backup copies may exist.
- DEKs may be wrapped under multiple KEKs.
- Caches may retain raw DEKs.
- Attacker may already possess old key + old ciphertext.
- A shared KEK may protect many unrelated objects.

Destroying an old key prematurely can cause data loss and break retention/DR.

### 24.2. Public verification material may need retention

An old private signing key can be revoked/destroyed, yet public keys/certificate chains/timestamp evidence for historical documents may still need retention per validation policy. Never delete all public keys automatically just because the private key was replaced.

### 24.3. If a key is compromised, is destruction enough?

Destruction at the provider stops subsequent operations **through the provider**. It does not make an attacker forget an exported raw key or already-read plaintext, nor stop forged signatures while verifiers still trust the old public key.

### 24.4. Retention-aware key lifecycle

Before destruction, ensure:

```text
no required decrypt dependency
historical verify path handled
legal hold and retention reviewed
backup/DR tested
KMS actual state and copies reconciled
owner and independent approval
audit/evidence preserved
```

---

## 25. Limits that replacement cannot undo

### 25.1. Exfiltrated plaintext

Replacing keys does not make an attacker lose downloaded data. Incidents require aftermath handling, notifications/regulatory steps where applicable, and root-cause remediation.

### 25.2. Attacker already holds raw DEK + old ciphertext

Re-encrypting the active object protects future generations, yet an attacker can still decrypt the old snapshot they hold. Never claim “historical confidentiality has been revoked.”

### 25.3. Signing/decryption oracle persists

If the backend continues signing arbitrary inputs or decrypting unauthorized objects using the new key, replacement merely swaps the oracle's key. Fix business authorization, canonical payloads, tenant/resource mappings, and IAM.

### 25.4. Compromised trust/control plane

If an attacker can edit JWKS/trust stores, they can insert their own public key into the keyset. Generating more key pairs solves nothing; secure trusted publication, access controls, approvals, and auditing.

### 25.5. Old KMS credentials unrevoked

Replacing a KEK while a compromised principal still holds broad `Decrypt`/`Sign` rights allows immediate recurrence. Credential/identity containment is a mandatory part of remediation.

---

## 26. Audits proving replacement completed

### 26.1. Recommended event chain

```text
REPLACEMENT_REQUESTED
INCIDENT_CLASSIFIED / PLANNED_REASON_APPROVED
OLD_KEY_CONTAINMENT_APPLIED
NEW_KEY_GENERATED
NEW_KEY_POLICY_VERIFIED
NEW_TRUST_OR_GRANT_PUBLISHED
CONSUMER_READINESS_CONFIRMED
NEW_USE_CUTOVER_STARTED
NEW_USE_CUTOVER_VERIFIED
OLD_NEW_USE_REVOKED
DATA_MIGRATION_STARTED
DATA_MIGRATION_CHECKPOINT
DATA_MIGRATION_VERIFIED
OLD_DEPENDENCIES_RECONCILED
RETIREMENT_APPROVED
OLD_KEY_RETIRED / DESTROYED (if eligible)
REPLACEMENT_CLOSED_WITH_RISKS
```

A single `NEW_KEY_CREATED` event **does not prove** applications use the new key or the old key stopped running.

### 26.2. Audit metadata

| Field | Purpose |
|---|---|
| `operationId`, `incidentId`, `attemptId` | Correlation/retries. |
| `oldImmutableKeyId`, `newImmutableKeyId` | Material lineage. |
| `keyPurpose`, `algorithm`, `tenant`, `environment` | Scope. |
| `actor`, `approver`, `executingWorkload` | Accountability. |
| `reasonCode`, `compromiseStatus`, `policyVersion` | Decision basis. |
| `stage`, `outcome`, `providerRequestId` | Execution outcome. |
| `consumerCoverage`, `migrationCheckpoint` | Progress. |
| `retentionUntil`, `deletionEligibility` | Lifecycle. |
| `region`, `dependencyRefs`, `inventorySnapshotRef` | DR/reconciliation. |
| `eventTimeUtc`, `ingestedAtUtc` | Time lineage. |

Never log raw DEKs/KEKs/private keys, passphrases, import tokens, full KMS secret responses, or customer plaintexts. Wrapped material usually only needs a reference rather than logging the blob.

### 26.3. Corroborating multiple evidence sources

```text
Application cutover / authorization audit
KMS/HSM actual key/grant states
Inventory and object-version scans
Reader/verifier observed behavior
Backup/DR restore tests
Protected SIEM/incident evidence
```

Zero KMS `Decrypt` calls in one day does not prove zero remaining dependencies due to caching, infrequent reads, or archive tiers.

### 26.4. UNKNOWN is not PASS

Unverifiable archive objects or offline regions must be logged as `UNKNOWN` with an owner and deadline. Never force-delete an old key to hit a completion KPI while unresolved critical dependencies remain.

---

## 27. Monitoring and metrics

| Metric | What it measures | Limitation |
|---|---|---|
| `% new Sign under new key ID` | Whether producers switched keys. | Does not say verifiers received it. |
| `% new Encrypt/Wrap under new key` | New writes. | Does not say old data migrated. |
| `old Sign/Wrap attempts after cutover` | Drift/misuse. | Needs both KMS/HSM and app telemetry. |
| `old Decrypt/Unwrap by principal` | Legacy use or abuse. | Provider caching may mask uses. |
| `unknown-kid / verify failures` | Keyset propagation. | Group by issuer/region. |
| `AEAD tag/context failures` | Integrity/metadata mismatches. | Root cause not yet identified. |
| `object versions migrated/total` | Progress. | Denominator must cover history/backups. |
| `UNKNOWN/FAILED dependencies` | Blocks destruction. | Never omit from reports. |
| `old active grants` | Remaining provider permissions. | Actual-state readback needed. |
| `KMS latency/throttling` | Migration SLOs. | Track per region/operation. |
| `DR decrypt/verify pass rate` | Recovery path. | Must test metadata/key refs. |
| `revocation propagation lag` | Exposure window. | Offline clients pose real limits. |

Alerts: old new-use after cutover, new key accessed by unapproved principal, unauthorized cross-tenant decrypt, mismatched KEK metadata, missing audit, archived dependencies on key slated for deletion, wrong algorithm/kid, Sign spike, failed restore.

---

## 28. Policy-as-code for Replace key

This is an **illustrative pseudo-policy**, not concrete cloud KMS/HSM syntax:

```yaml
policyId: cryptographic-key-replacement
version: 1
defaultEffect: DENY

reasons:
  - PLANNED_CRYPTOPERIOD
  - ALGORITHM_MIGRATION
  - MATERIAL_COMPROMISE
  - MATERIAL_LOST
  - KEY_CUSTODY_CHANGE

mandatory:
  - authenticatedActor
  - approvedOwnerOrIncidentAuthority
  - oldImmutableKeyId
  - keyPurpose
  - tenantAndEnvironment
  - dependencyInventoryReference
  - riskClassification

newMaterial:
  freshIndependent: true
  generatedInApprovedBoundary: true
  immutableNewKeyId: true
  approvedAlgorithmAndStrength: true
  keyUsageRestrictionsEnforced: true
  noRawKeyInLogs: true

compromise:
  allowRollbackToCompromisedKey: false
  requireContainmentEvidence: true
  requireArtifactImpactAssessment: true
  denyRewrapAsFullDekRemediation: true

cutoverGates:
  - newKeyPolicyVerified
  - consumerTrustReadyOrIncidentExceptionApproved
  - newOriginatorOperationsUseNewKey
  - oldOriginatorPermissionsRestricted
  - migrationAndAuditProgressRecorded

destructionGates:
  - noUnresolvedCriticalDependencies
  - allRequiredVersionsAndBackupsConsidered
  - restoreAndVerificationEvidenceRecorded
  - retentionAndLegalHoldApproved
  - independentCustodianApproval
```

A YAML file in Git does not guarantee enforcement. KMS/HSM key policies, PEP/PDP, separation of duties, CI tests, provider readback, and auditing must govern real behavior. Break-glass grants need TTL/scope/audit, never permanent admin roles.

---

## 29. Case study A: JWT signing key leaked via CI

### 29.1. Context

Identity Service signs Ed25519 JWTs; verifiers fetch JWKS via CDN. A CI artifact contains the old private key; unknown who accessed it.

### 29.2. Decisions

1. Classify suspected material compromise.
2. Create a fresh HSM Ed25519 keypair and immutable key ID.
3. Publish the new public key to trusted JWKS for the right issuer.
4. Cut issuers over to the new key.
5. Revoke old HSM Sign grants and key trust per incident policy.
6. Invalidate relevant token/session generations.
7. Scan for forged JWTs and anomalous access across the exposure window.
8. Patch CI artifact retention/access and secret scanning.

### 29.3. Why is checking `iat` alone insufficient?

An attacker holding the old private key can sign tokens with a backdated `iat`. Trusting `iat < cutover` alone fails to separate genuine from forged tokens. You may need server-side session state, token IDs, revocation epochs, or policy revoking old trust.

### 29.4. Long-term signatures

Digital documents may require historical validation and timestamp evidence. Never confuse retaining a public key for archival verification with continuing to accept old JWTs for authentication.

### 29.5. Completion evidence

Old Sign revoked, new key live, verifiers updated, old trust restricted, sessions addressed, CI leak path fixed, audits/alerts active, residual risks documented.

---

## 30. Case study B: Raw DEK leaked in Java crash dump

### 30.1. Context

A worker uses per-object AES-GCM; a crash reporter stored a heap dump holding DEK-A; dump storage had overly broad IAM. Both current objects and old versions depend on DEK-A.

### 30.2. Workflow

1. Stop unsafe dumps/log exports; restrict read access.
2. Preserve forensic evidence in an appropriate vault.
3. Map DEK-A to exact object generations.
4. Check old AEAD tags/AAD and new policy.
5. Generate fresh DEK-B, re-encrypt affected data, wrap with approved KEK.
6. Stage immutable new generation and verify before cutover.
7. Address old versions, backups, and attacker-held copies.
8. Revoke permissions to old dumps and tighten CI/crash-reporter settings.
9. Audit scope and residual confidentiality risk.

### 30.3. Why not only swap the KEK?

Raw DEK-A leaked; rewrapping DEK-A under a new KEK does not restore confidentiality. A fresh DEK + re-encryption is needed for data requiring ongoing protection, yet still cannot undo exposure of copied old ciphertexts.

---

## 31. Case study C: KMS KEK account migration and DR

### 31.1. Context

A SaaS system migrates to a new account/region; the source KEK wraps millions of DEKs, with archive tiers and legal holds remaining.

### 31.2. Planned migration

```text
inventory all old wrapped DEKs and object versions
generate target KEK with approved policy/region
prepare readers and IAM/context in target
cut over new wraps/writes
rewrap legacy DEKs where permitted
reconcile replicas, archive, backup and unknowns
test restore/decrypt isolated from source
retire old KEK only after approved dependency gate
```

### 31.3. If the KEK is suspected compromised

Assess whether an attacker holds old wrapped DEKs/ciphertexts or plaintext DEKs. If risk exists, simple rewrap is insufficient; DEK replacement/re-encryption is needed within scope, along with securing old backups and compromise records.

### 31.4. When old objects cannot be modified

Legal holds may force retaining old ciphertexts and old key references; new generations keep the service running without removing historical dependencies. Document retention/residual risk and do not destroy the key.

---

## 32. Negative tests and acceptance criteria

| Test | Scenario | Expected outcome |
|---|---|---|
| `T-KEY-01` | New raw key identical to old material. | Not counted as independent replacement. |
| `T-KEY-02` | Client chooses arbitrary target KMS ID. | Denied / resolved via trusted registry. |
| `T-KEY-03` | Migration worker lacks tenant permission. | Denied before KMS. |
| `T-KEY-04` | Old HSM Sign grant invoked after cutover. | Provider denies, audited. |
| `T-KEY-05` | Compromised old signature enters active JWT trust. | Rejected per incident policy. |
| `T-KEY-06` | Verifier lacks new public key during planned rollout. | Readiness gate fails. |
| `T-KEY-07` | Old KEK still has archived dependency. | Destruction gate blocks. |
| `T-KEY-08` | New envelope has wrong AAD/metadata. | AEAD failure, no plaintext. |
| `T-KEY-09` | Same DEK rewrapped reported as fresh DEK. | Audit/policy check rejects. |
| `T-KEY-10` | Leaked DEK only rewrapped without re-encryption. | Incident remediation incomplete. |
| `T-KEY-11` | Tenant A requests decrypting object B via migration API. | Denied, zero unauthorized crypto calls. |
| `T-KEY-12` | Retry reuses GCM nonce with new content. | Implementation prevents nonce collision. |
| `T-KEY-13` | Attacker alters new public JWKS key. | Authenticated trust validation rejects. |
| `T-KEY-14` | PDP/KMS unavailable. | Fails safely, no hardcoded fallback. |
| `T-KEY-15` | KMS denies; app tries admin credential. | No bypass, alert fired. |
| `T-KEY-16` | Reader uses `alias-current` for old ciphertext. | Trusted immutable key selection enforced. |
| `T-KEY-17` | Provider key disabled during in-flight operation. | Outcome tracked, no unsafe retry. |
| `T-KEY-18` | Duplicate migration workers / late ack. | Conditional commit and reconciliation. |

Functional tests: new Sign/Verify, new AES-GCM roundtrip, old historical verify/decrypt per policy, rewrap vs re-encrypt semantics, object versions, grants, audits, key inventory, and DR.

Resilience tests: KMS timeouts/throttling, alias drift, stale CDN caches, cross-region failover, legal holds, partial object commit failures, retries/idempotency, log sink outages, revoked-but-cached grants.

**DENY must yield a KMS/HSM invocation count of 0** in PEP tests where calls should be blocked prior to crypto invocation. Provider negative tests use test keys—never delete or disable a production key merely to test.

---

## 33. Production checklist: Replace key

### Identify incident and scope

- [ ] Classify as planned, compromised/suspected, lost, deprecated, or custody change.
- [ ] Capture old immutable key ID, material version, purpose, algorithm, tenant, and owner.
- [ ] Separate raw material exposure from unauthorized key usage.
- [ ] Preserve forensic evidence and plausible exposure window.
- [ ] Assign incident commander/key custodian/app owner and approvals.
- [ ] Inventory recipients, grants, object versions, archives, backups, replicas.
- [ ] Record UNKNOWN dependencies explicitly.

### Generate and protect the new key

- [ ] Fresh independent key material from approved KMS/HSM/CSPRNG.
- [ ] Do not reimport the same compromised material and call it replaced.
- [ ] Assign new immutable key ID/provenance/usage policy/cryptoperiod.
- [ ] Enforce non-exportability where policy requires.
- [ ] Restrictive IAM/grants and separation of duties.
- [ ] Key operation test fixtures pass.
- [ ] Trust publication authenticated; readiness evidenced.
- [ ] Zero raw keys in configs, logs, tickets, debug dumps, or audits.

### Cutover and incident containment

- [ ] New Sign/Encrypt/Wrap use new key and explicit version.
- [ ] Old originator-use blocked at app and provider.
- [ ] Do not leave old trust extended uncontrollably when key is compromised.
- [ ] Never roll back to an old compromised key.
- [ ] HMAC/JWT/TLS/SSH trust and sessions assessed.
- [ ] KMS grants, caches, HSM sessions, background jobs checked.
- [ ] Business authorization blocking Sign/Decrypt oracles patched.
- [ ] Never accept arbitrary key IDs/algorithms from callers.

### Stored data and migration

- [ ] Distinguish alias cutover, rewrap, and fresh-DEK re-encrypt.
- [ ] Leaked DEKs have a fresh-DEK plan per scope.
- [ ] AEAD tags/AAD verified before and after migration.
- [ ] Nonce strategy, retries, and multipart never reuse `(DEK,nonce)`.
- [ ] Versioned envelopes/manifests and conditional commits.
- [ ] Noncurrent versions, replicas, backups, and archives reconciled.
- [ ] Restore tests prove end-to-end decrypt/verify.
- [ ] Retention/legal holds reviewed before cleanup/destruction.
- [ ] Do not claim old exfiltrated copies were revoked.

### Audit and incident closure

- [ ] Audit old/new immutable key IDs, operation/incident IDs, and outcomes.
- [ ] Provider readback proves old grants/Sign rights restricted.
- [ ] SIEM monitors old-key new-use and policy bypasses.
- [ ] Consumer coverage and migration checkpoints evidenced.
- [ ] Do not mark PASS while critical UNKNOWN/FAILED remain.
- [ ] Retirement and destruction carry independent approval.
- [ ] Legal/retention/DR gates verified prior to key deletion.
- [ ] Residual risk and prevention follow-ups documented.

---

## 34. Self-check questions

**Q1.** How does replacing a key differ from switching a KMS alias?

**Hint:** An alias is just a pointer; replacement creates fresh material and transitions usage/dependencies.

**Q2.** Why does rewrapping the same DEK not fix an exposed raw DEK?

**Hint:** The plaintext DEK material remains identical.

**Q3.** What does an exposed KEK impact?

**Hint:** Multiple wrapped DEKs and dependent data; assess ciphertext exposure.

**Q4.** Does unauthorized Sign usage of a non-exportable HSM private key prove raw private key export?

**Hint:** No. Unauthorized use/signing oracle can still cause harm.

**Q5.** Why is continuing to trust an old public JWT key after private key exposure dangerous?

**Hint:** Attacker can sign forged tokens whose signatures still verify.

**Q6.** Does a token with an old `iat` prove it was issued by the legitimate issuer?

**Hint:** No; an attacker holding the private key can set `iat` themselves.

**Q7.** Why does historical document verification differ from active JWT authentication?

**Hint:** Trust goals, timeframes, timestamps, and revocation differ.

**Q8.** If the old key is completely lost, can a fresh key decrypt old ciphertexts?

**Hint:** No; an approved recovery copy/path is required.

**Q9.** Why does re-encrypting the current object not protect an exfiltrated old snapshot?

**Hint:** The attacker still holds the old ciphertext + raw key.

**Q10.** When content AAD binds an old KEK ID, what can editing wrapping metadata cause?

**Hint:** AEAD tag mismatch.

**Q11.** Why can planned replacement overlap, while compromise must not overlap by default?

**Hint:** An old compromised key lets the attacker keep forging/decrypting.

**Q12.** When a new rollout fails, can you roll back to a compromised old key?

**Hint:** No; forward-fix with a fresh trusted key.

**Q13.** Why does `CKA_SIGN=true` not prove the business authorized a signature?

**Hint:** Key usage differs from business authorization.

**Q14.** Does RETIRED mean destroyed?

**Hint:** No; old recipient-use may still be required.

**Q15.** Why do ciphertexts need immutable key references?

**Hint:** Dynamic aliases do not identify historical material.

**Q16.** How does an object under legal hold affect KEK destruction?

**Hint:** Data retains a retention/decrypt dependency.

**Q17.** Why is actual KMS grant readback needed after revocation?

**Hint:** Config/inventory does not prove the provider blocked the permission.

**Q18.** With AES-GCM, which pair must never be reused for different plaintexts?

**Hint:** `(DEK,nonce)`.

**Q19.** Why are UNKNOWN dependencies not a PASS?

**Hint:** Mandatory decryptable data may remain.

**Q20.** Is replacing a KEK sufficient when the backend still holds `Decrypt *`?

**Hint:** No; IAM/confused deputy must be fixed.

**Q21.** Is `NEW_KEY_GENERATED` enough to prove replacement completed?

**Hint:** No; cutover, revocation, migration, trust, and DR are also required.

**Q22.** Should you export a raw private key from an HSM to test if it works?

**Hint:** No if non-exportable; run an approved Sign/Verify test.

**Q23.** Does renewing a certificate while reusing an exposed private key fix compromise?

**Hint:** No; a new key pair is required.

**Q24.** Does successful replication guarantee DR decryptability?

**Hint:** No; KEK, IAM, metadata, and context also matter.

**Q25.** After plaintext leaks, does replacing the DEK make the attacker lose taken data?

**Hint:** No; separate incident response is needed.

**Q26.** If a service still Signs under the old key after cutover, what should you inspect?

**Hint:** Aliases/caches, HSM grants, direct API bypasses, and provider audits.

---

## 35. Summary: Replacing a key means replacing both material and trust relationships

A successful key replacement must answer:

```text
Why was old key replaced?
Which material or capability was exposed?
Is new key independent, approved and correctly protected?
Who now signs/encrypts/wraps under the new key?
Who still verifies/decrypts under the old key and why?
Which ciphertexts, tokens, backups and grants still depend on old key?
Can retained data be restored and verified?
What evidence supports retirement/destruction?
What risks remain because old plaintext/ciphertext already escaped?
```

Core conclusions:

1. **Replace differs from alias cutover, rewrap, and revoke.** It requires fresh material and migrating usage/dependencies.
2. **Compromise differs from planned rotation.** Never roll back to an exposed key or extend trust blindly.
3. **Raw DEK leaks require fresh DEKs/re-encryption** for protected scope; rewrapping does not fix an exposed DEK.
4. **KEK compromise affects the whole DEK graph.** Assess blast radius and ciphertext copies.
5. **Private signing key leaks undermine trust** even though Verify still passes mathematically.
6. **HSM non-exportability does not stop Sign/Decrypt oracles** if IAM/business authz are weak.
7. **Immutable IDs, AEAD/AAD, versioning, and trust bindings** are foundational for migration.
8. **Retire differs from destroy:** historical ciphertexts/signatures may still need recipient-use.
9. **DR must verify real decrypt/verify**, not just replica existence.
10. **Audits and negative tests** prove old grants are revoked, new material is used, and dependencies are handled.
11. **Key deletion requires approval/dependency gates**, especially for KEKs protecting many objects.
12. **Stolen data cannot be undone.** Replacement reduces future risk without erasing past exposure.

A key protection system must treat key replacement as a **system-wide change of trust state**, not merely generating fresh random bytes.

### Foundational references

- **NIST SP 800-57 Part 1**, *Recommendation for Key Management* — key lifecycle, cryptoperiods, compromise, recipient usage, replacement, and destruction.
- **NIST SP 800-130**, *A Framework for Designing Key Management Systems* — KMS roles, key custody, auditing, and governance.
- **NIST SP 800-53 Rev. 5**, *Security and Privacy Controls for Information Systems and Organizations* — Access Control, Incident Response, Audit, Configuration Management.
- **NIST SP 800-61**, *Computer Security Incident Handling guidance* — detection, containment, eradication, recovery; consult the edition applicable to your organization.
- **NIST SP 800-38D**, *Recommendation for GCM and GMAC* — AEAD, nonces, and authentication tags.
- **NIST SP 800-38F**, *Methods for Key Wrapping* — AES Key Wrap/KWP.
- **FIPS 140-3**, *Security Requirements for Cryptographic Modules* — module boundaries, roles, key handling.
- **PKCS #11 (Cryptoki)** — HSM key attributes, Sign/Decrypt/Wrap/Unwrap.
- **RFC 7515**, *JSON Web Signature (JWS)* — signing and key selectors.
- **RFC 7517**, *JSON Web Key (JWK)* — trusted public key distribution.
- **RFC 7519**, *JSON Web Token (JWT)* — claims and validation.
- **RFC 8446**, *TLS 1.3* — key establishment, certificate authentication.
- **Java SE 17 JCA/JCE documentation** — `Signature`, `KeyPairGenerator`, `Cipher`, and provider behavior.
- **OWASP Key Management Cheat Sheet** — key generation, compromise, rotation, destruction.
- **OWASP Cryptographic Storage Cheat Sheet** — DEK/KEK, AEAD, and envelope encryption.
- **OWASP Secrets Management Cheat Sheet** — secret exposure, rotation, and auditing.
- **OWASP Logging Cheat Sheet** — security evidence and avoiding key leaks in logs.
