# Rotation on Algorithm Weakening — Safely Migrating Keys, Algorithms, and Cryptographic Data

**Rotation on algorithm weakening** is the process of **re-evaluating the security of an algorithm, mode of operation, protocol, key length, or cryptographic parameter in use; stopping new operations under the non-compliant configuration; and migrating keys, data, signatures, certificates, and relying parties to an approved configuration**. This is not simply swapping a key ID. If the algorithm protecting data is **no longer sufficiently secure**, merely generating a new key under **the same weak algorithm** may fail to address the root risk.

In the **Cryptoperiods and rotation** chapter of **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, this topic links the full lifecycle **generation → distribution → storage → usage → rotation → revocation → destruction** to symmetric and asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, authorization, auditing, and data recovery.

> **Keep in mind first:** **Replacing a key (key rotation)**, **changing an algorithm or protocol (algorithm/protocol migration)**, and **migrating historical data/signatures (cryptographic migration)** are three related tasks that are **not equivalent**. If the weakness lies in an AES mode, signature hash, key exchange, key wrapping, or protocol suite, a **new key with the old configuration** may remain weak. Conversely, **switching algorithms for new data** does not automatically make historical ciphertexts or signatures safe.

## 1. What Does "Algorithm Weakening" Mean?

In key management, an algorithm or cryptographic configuration is considered **no longer meeting required protection levels** when one or more of the following apply:

1. **New cryptanalysis:** an attack technique significantly shrinks the security margin relative to design assumptions.
2. **Inadequate key length or parameter group:** e.g., an asymmetric key size too short for the desired security strength.
3. **Collision/preimage/forgery risk:** a hash, MAC, or signature shows weak properties for **the purpose in use**.
4. **Misapplied mode or protocol:** ECB usage, GCM nonce reuse, padding oracles, key/IV reuse, missing peer authentication, or algorithm downgrade.
5. **Mechanism deprecated/unsupported:** internal standards, ecosystems, or libraries changed policy, requiring an evidence-based replacement plan.
6. **Threat model shift:** data needs long-term confidentiality or protection against emerging attack capabilities; a once-reasonable configuration no longer meets targets.
7. **Implementation and operational gaps:** libraries/hardware no longer receive security patches, or the KMS/HSM provider cannot enforce required key usages or parameter constraints.

**Distinguish "algorithm weakening" from "key compromise."** An algorithm may remain strong while a raw key was stolen; that demands rotation/revocation for **key compromise**. Conversely, an unexposed key may still require migration because **the algorithm or key usage is no longer adequate**.

### 1.1. Cryptoperiods and When to Migrate

A **cryptoperiod** is the time span during which key material is authorized for one or more operations under policy. Distinguish:

- **Originator-usage period:** window allowed to create **new** ciphertexts, signatures, or MACs.
- **Recipient-usage period:** window allowed to decrypt or verify **previously created data**, with dedicated limits and policy.
- **Validity/trust period:** window during which a certificate, public-key binding, issuer, or key version is accepted in a given context.
- **Retention period:** duration ciphertexts, signatures, evidence, and backups must be retained; **not equal to** the cryptoperiod permitting new signing/encryption.

When an algorithm weakens, it may be necessary to **end originator usage immediately**, yet **not delete all old keys right away** if legitimate data must still be read for migration or recovery. Legacy read rights must be **compartmentalized, time-bounded, monitored, and phased down**.

### 1.2. "Still Decryptable" Does Not Mean "Still Secure"

A ciphertext using a weak algorithm can still decrypt cleanly. That proves only that the system still has a data-processing path—**not that data remains confidential against adversaries**.

A signature created with a weakened algorithm may still return `Verify=true`. That does not prove **origin, integrity, and current trustworthiness** under the updated policy. Distinguish **mathematical verification**, **signing time**, **revocation status**, and **independent evidence**.

## 2. Examples Clarifying the Root Cause of Weakening

| Situation | Affected Property | Migration Direction to Evaluate |
| --- | --- | --- |
| **DES or an overly short symmetric key configuration** | Brute-force difficulty no longer meets targets. | Move to approved AEAD/key strength; re-encrypt still-sensitive data. |
| **RC4 or a cipher/mode removed from security profiles** | Confidentiality or protocol usage fails objectives. | Remove from new encryption / protocol negotiation; migrate ciphertexts or traffic. |
| **AES-ECB on structured data** | Leaks data patterns; no authentication. | Re-encrypt with AEAD using proper nonces/AAD. |
| **AES-GCM with nonce reuse under the same key** | Breaks confidentiality/integrity; usage defect. | Block faulty nonce path, use new DEK, assess re-encryption and impacted data. |
| **SHA-1 in signatures requiring collision resistance** | Collision attacks can threaten integrity/signatures. | Move to approved signature/hash profile; re-evaluate historical signatures. |
| **RSA with unapproved modulus, padding, or profile** | Security strength or signing/encryption scheme safety. | Generate new key pair, adopt approved scheme, update verifiers/certificates. |
| **Unauthenticated key exchange** | MITM / identity misbinding despite strong primitives. | Use evaluated TLS/mTLS or AKE with peer identity and transcript binding. |
| **TLS cipher suite/protocol removed from policy** | Session security and negotiation. | Update endpoints + clients, disable old suite, manage sessions/tickets. |
| **Weakly configured KDF / password hashing** | Easier offline password guessing. | Raise work factor or migrate to approved scheme on auth/reset. |
| **Weakened key wrapping scheme** | Confidentiality/integrity of wrapped DEKs. | Re-wrap DEKs with approved mechanism and verify dependent data. |

**These examples are design scenarios**, not assertions that every algorithm name in the table is universally banned for every purpose at all times. For instance, **SHA-1 has distinct use cases**, and conclusions about digital signatures must not be extrapolated blindly to every hash application. **AES-128 is not automatically broken**, and **AES-GCM is not broken merely because implementers must manage nonces**. Evaluate **algorithm + parameters + mode + implementation + usage + threat model** precisely.

### 2.1. Cases Requiring Immediate Algorithm Change, Not Just Key Change

**Example 1 — ECB:** Invoice data uses AES-ECB. Generating a different AES key while keeping ECB **does not stop pattern leakage**. Migrate to authenticated encryption such as AES-GCM per policy, defining format, nonce/tag, and AAD.

**Example 2 — Signatures using an unapproved hash profile:** Creating a new RSA key while **keeping the old scheme/hash** remains wrong. Change **both the key profile and the signature scheme/hash**, then upgrade verifiers/trust.

**Example 3 — Nonce reuse:** AES-GCM itself may fit, yet nonce generation violated per-key uniqueness. **Fix the nonce mechanism, halt new encryption under the affected DEK**, assess exposure, and migrate data by risk. Merely editing ciphertext metadata or increasing key size **does not heal ciphertexts created with repeated nonces**.

**Example 4 — Unauthenticated key exchange:** Switching from one ECDH curve to another without binding peer identity still allows **MITM**. Fix protocol authentication and the key schedule, not just the elliptic curve.

## 3. Classifying Alert Sources and Making Evidence-Based Decisions

A migration trigger may stem from:

- Cryptanalysis advisories evaluated by experts or standards bodies.
- Changes in applicable technical standards or organizational policies.
- **Implementation or library vulnerabilities**, potentially requiring patches plus key rotation depending on exposure.
- Changes in data classification or required secrecy duration.
- Audits uncovering bad mode, nonce, or key-usage practices.
- Advisories from KMS/HSM/PKI providers or scope-specific feature/certification changes.
- Confirmed or suspected credential/key compromise.

**Never decide solely from an algorithm name in a headline.** Verify **library versions, parameters, environment, purpose, data types, and exploitation evidence** before scoping migration.

### 3.1. Prioritization Matrix

| Factor | Question | Impact on Priority |
| --- | --- | --- |
| **Practical exploitability** | Are viable attacks, public tools, or active exploits present? | Higher means more urgent containment. |
| **Affected property** | Confidentiality, integrity, authenticity, or availability? | Drives re-encrypt, re-sign, revoke, or protocol migration. |
| **Data volume and blast radius** | One DEK for one file or one KEK wrapping millions of DEKs? | Shapes inventory, migration, and response scale. |
| **Required secrecy lifetime** | Days or many years? | Long-lived data may demand earlier migration. |
| **Attack surface** | Does the attacker hold ciphertexts, public keys, session traffic, logs, or tokens? | Sets risk rating for historical data. |
| **Compensating controls** | What real effect do HSM, IAM, network isolation, and trusted timestamps provide? | Can reduce exposure, never invalidates algorithm weakness. |
| **Dependencies and rollback** | Do consumers/backups/SDKs understand the new format? | Governs staging, canary, and dual-read. |
| **Legal/contractual mandates** | Which security profile is required and by when? | Verify against current governing documents. |
| **Migration feasibility** | Do originals exist to re-encrypt/re-sign; do KMS APIs support it? | Determines executable migration strategy. |

**Do not invent "CVSS scores for algorithms"** or assert one universal deadline for all key classes. Security owners should record **decisions, evidence, exceptions/expirations, and approvers** per key family.

### 3.2. Distinguishing Weakening from Compromise

| Incident Type | Can the Old Key Still Be Unexposed? | Typical Action |
| --- | --- | --- |
| Weak algorithm/mode | **Yes.** | Stop weak new operations and migrate format/algorithm; assess historical data. |
| Raw DEK/KEK/private key leaked | **Cannot assume secret.** | Revoke/rotate material; investigate impacted data/signatures. |
| KMS credential leaked | Key material may still sit inside KMS. | Revoke credentials/grants; audit Sign/Decrypt/Unwrap calls. |
| Wrong trust/public-key binding | Raw private key not necessarily leaked. | Fix issuer/trust registry, revoke key mapping, audit verified events. |
| Library ciphertext-handling bug | Depends on bug and exploitation. | Patch implementation, test data, rotate/migrate per specific impact. |

Keeping a key **non-exportable in an HSM** does not save data if **the primitive or mode using it is insecure**. Non-exportability and algorithm choice are **separate control layers**.

## 4. Crypto-Agility Mindset: Replace Both Keys and Mechanisms

**Crypto-agility** is the capability to **identify, configure, replace, deploy, verify, and retire** primitives, parameters, and protocol suites per policy without rewriting the entire system.

A crypto-agile design has:

1. **An inventory of algorithms**, key usages, key families, and dependent data.
2. **Versioned policy profiles** defining allowed-for-new-write, allowed-for-legacy-read, and deny states.
3. **Versioned envelope/message formats** with **authenticated metadata**.
4. **Pluggable provider adapters** that never let callers select arbitrary algorithms.
5. **Rollout controls:** new-write cutover, compatibility windows, batch migration, canaries, and rollbacks **that never reopen weak configs for new writes**.
6. **KMS/HSM key custody** separated from app-specific crypto, with governed lifecycles.
7. **Audits/metrics** broken down by algorithm suite, key version, operation, outcome, and policy.
8. **Backup/DR tests** proving old and new data stay readable under authorized permissions.

**Agility does not mean letting clients send `algorithm=anything` and executing it blindly.** Algorithm negotiation must use a **trusted allowlist**, preventing **downgrade** or algorithm-confusion attacks.

### 4.1. What Should a Profile Include?

~~~yaml
# Illustrative policy schema, not a specific KMS standard.
profileId: "billing-data-crypto-v2"
purpose: "BILLING_DATA_ENCRYPTION"
cryptographicDomain: "production"
newWrite:
  format: "envelope-v2"
  dataAlgorithm: "AES-256-GCM"
  noncePolicy: "unique-per-key"
  tagBits: 128
  keyOrigin: "approved-KMS"
legacyRead:
  allowedFormats:
    - "envelope-v1"
  requiresApproval: true
  boundedMigrationWindow: true
deny:
  newWriteFormats:
    - "envelope-v1"
  allowUntrustedAlgorithmSelection: false
audit:
  redactRawKeyMaterial: true
~~~

**Not every field can be enforced inside KMS.** Some belong to the application, KMS policy, repository/build gates, or data validators. Verify runtime behavior, not just YAML.

### 4.2. Algorithm Version vs. Key Version

| Field | Meaning |
| --- | --- |
| **formatVersion** | Encoding of metadata, nonce, ciphertext, tag, AAD, wrapped DEK. |
| **algorithmSuiteId** | Permitted algorithm/mode/parameter suite. |
| **keyId/keyVersion** | Specific key material protecting data/signatures. |
| **kekRef / wrappingVersion** | KEK and wrapping scheme protecting the DEK. |
| **schemaVersion** | Interpretation of tenant/object/purpose and business data. |
| **policyVersion** | Allow/deny rule active at usage time. |
| **revision** | Record version for concurrent CAS/migration. |

**Do not overload one vague `version=v2` field for everything.** You can rotate a KEK while keeping the DEK and algorithm suite; change the algorithm suite and DEK together; or re-sign an artifact without altering business content. Each evolution axis has its own purpose.

## 5. Finding Everywhere the Weak Algorithm Is Used

Rotation for algorithm weakening succeeds only when you know **which keys, which data, which recipients, and which versions** still depend on it.

### 5.1. Layered Crypto Inventory

~~~text
Application / workflow
  |-- USES --> algorithm suite + parameters + library/provider
  |-- CALLS --> KMS/HSM key object/version + purpose/usage
  |-- CREATES --> DEK / session key / signing key / HMAC key
  |-- PRODUCES --> ciphertext / MAC / signature / certificate / token
  |-- CONSUMED_BY --> service / mobile client / partner / archive
  |-- BACKED_UP_IN --> snapshots / object storage / DR region
  |-- TRUSTED_BY --> PKI / JWKS / certificate chains / verifier rules
~~~

**A key inventory alone is insufficient without an algorithm inventory.** A key object may obey KMS permissions while the application misuses its outputs in a broken mode. For private signing keys, record the **hash/signature scheme**, not just RSA/EC key type.

### 5.2. Sources to Inspect

- Source/config and crypto library call sites **within the operations team's scope**.
- KMS/HSM key metadata: type, origin, key usage, state, version, policy, and grants.
- Certificate inventory and public-key trust: issuers, algorithms, validity, revocation.
- JWT/JWS signing profiles, JWKS `kid`, allowed algorithms, and consumer caches.
- TLS terminators, client libraries, gateways, service meshes, and cipher/protocol policies.
- Database ciphertext schemas, wrapped DEKs, nonces/tags, and AAD/encryption contexts.
- Password verifier schemes/work factors, MAC/HMAC implementations, and PSK inventories.
- Object stores, offline archives, backups, snapshots, migration queues, and recovery regions.
- Third-party consumers, mobile apps, firmware, or long-lived slow-updating clients.
- Audit logs and release artifacts requiring historical integrity verification.

**Do not export raw KEKs/private keys from KMS just to guess which algorithm is used.** Rely on authoritative metadata, key registries, SDK contracts, and categorized logs.

### 5.3. Dependency Graph to Select the Right Action

~~~mermaid
flowchart TD
    ALG["Data algorithm suite v1 weakened"] --> CT["Ciphertexts created by v1"]
    CT --> DEK["DEK-A / DEK-B"]
    DEK --> WRAP["Wrapped DEKs"]
    WRAP --> KEK["Production KEK"]
    CT --> BACKUP["Archives, replicas, snapshots"]
    SIGN["Signature scheme v1 weakened"] --> ART["Signed events / artifacts"]
    ART --> VERIFY["Ledger, clients, partners"]
    VERIFY --> TRUST["PKI, JWKS, certificates"]
    ALG --> PLAN["Migrate data crypto format"]
    SIGN --> SIGNPLAN["Migrate signer + verifier policy"]
~~~

**Common mistake:** spotting a KEK in inventory and rotating only the KEK even though the flaw is **AES-ECB at the DEK data-encryption layer**. Rewrapping DEKs under a new KEK leaves the **weak ciphertexts unchanged**. Trace exact **ENCRYPTS, WRAPS, SIGNS, VERIFIES** edges in the graph before deciding.

## 6. Choosing Migration Type by Weakened Layer

| Weak Layer | Primary Operation | What Is Insufficient |
| --- | --- | --- |
| **Data cipher/mode/parameters** | Generate compliant DEK, decrypt via permitted legacy path, **re-encrypt data** under new AEAD/format. | Merely rewrapping the same DEK or renaming key ID. |
| **Key wrapping algorithm/KEK profile** | Re-wrap DEKs using **compliant wrap mechanism/KEK** while evaluating DEK exposure. | Changing KEK alias without updating blobs when provider requires it. |
| **Signature scheme/hash/key strength** | Create new signing key/profile, publish trust, switch Sign; assess re-signing/evaluating old signatures. | Changing only `kid` or public-key URL. |
| **MAC scheme/PSK** | Rotate secret and change MAC construction/profile; update all parties. | Changing only the secret while keeping a flawed protocol. |
| **Password verifier/KDF** | Switch password hashing/KDF policy; rehash when valid password is presented or reset. | "Decrypting" password hashes or altering salt in metadata. |
| **TLS/transport key exchange** | Upgrade protocol/cipher policy, update endpoints/clients, disable weak suites. | Rotating certificate while leaving weak protocol suites enabled. |
| **PKI/certificate/trust** | Reissue certificates/signers and update verifier acceptance per policy. | Updating server only without updating client trust. |
| **KMS/HSM implementation** | Patch/upgrade/replace provider, rotate affected keys if needed, check attestation/restore. | Updating only an app dependency if key custody was impacted. |

A system may need **multiple tracks concurrently**. For example, a TLS certificate using weak key strength on an endpoint still permitting old protocols requires both a **key/certificate transition** and a **protocol/cipher-suite transition**.

### 6.1. Never Equate "Re-Wrap" with "Re-Encrypt"

In envelope encryption:

~~~text
Data layer:
  C1 = Encrypt_Data(legacy-algorithm, DEK-A, plaintext)

Wrapping layer:
  W1 = Wrap(KEK-v1, DEK-A)

After changing only the KEK:
  W2 = Wrap(KEK-v2, DEK-A)
  C1 still uses legacy algorithm + DEK-A

After changing the data cipher:
  DEK-B = GenerateFreshKey()
  C2 = AEAD_Encrypt(approved-algorithm, DEK-B, plaintext)
  W2-B = Wrap(approved-KEK, DEK-B)
~~~

If the **wrapping layer** is weak, re-wrapping may be central; if **data encryption** is weak, you must change the **data ciphertext format/mode**. If **DEK/KEK leaked**, run an independent compromise assessment because old copies may have left the control boundary.

## 7. General Runbook for Rotation Due to Algorithm Weakening

~~~mermaid
flowchart TD
    NOTICE["Weakened algorithm/profile detected"] --> TRIAGE["Threat analysis + security decision"]
    TRIAGE --> INV["Inventory keys, algorithms, data, consumers, backups"]
    INV --> PROFILE["Approve replacement suite + key usage + trust"]
    PROFILE --> PREP["KMS/HSM new key, IAM, versioned format, DR"]
    PREP --> CANARY["Canary / compatibility tests / production read-path"]
    CANARY --> SWITCH["Create new data/signatures only with new suite"]
    SWITCH --> MIGRATE["Historical migration by type: re-encrypt / re-wrap / re-sign"]
    MIGRATE --> VERIFY["Reconcile integrity, authenticity, versions, and audit"]
    VERIFY --> LEFT{"Dependencies still require legacy?"}
    LEFT -->|Yes| RESTRICT["Restrict legacy read/verify with approval"]
    RESTRICT --> MIGRATE
    LEFT -->|No| REVOKE["Retire legacy usage and revoke permissions"]
    REVOKE --> DESTROY["Key destruction/retention per approval"]
~~~

### 7.1. Step A — Decide and Lock Down New Creation

- Pinpoint the exact **algorithm/profile, usage, key family, and data** at risk.
- Write a **threat assessment**: severity, attack vector, long-term confidentiality needs, and priority order.
- If the weakness is urgent, **immediately halt new ciphertext/signature generation** using that configuration via authorized decision.
- Never let a runtime config `ALLOW_WEAK_ALGORITHM=true` become a permanent bypass.
- Keep a **temporary read-only path** when needed for data recovery, scoped, audited, and given a sunset date.
- Assign **owner, approval ID, policy version, and completion criteria**.

**Do not destroy old private keys/KEKs immediately** if needed to decrypt historical data or support investigation. Revoking **new-write rights** and destroying **key material** are separate steps.

### 7.2. Step B — Select a Well-Founded Replacement

Evaluate any replacement on:

1. **Security strength** matching data lifetime and threat model.
2. **Algorithm/mode/parameters** approved by policy, standards, and providers.
3. Proper **nonce, IV, salt, tag, padding, and context rules**.
4. **Algorithm/key separation** across encrypt, wrap, sign, MAC, and key agreement.
5. **KMS/HSM compatibility** with key type, usage, non-exportability, and audit.
6. **Interoperability** with clients, DB schemas, certificates, consumers, and archives.
7. **Migration/DR:** ability to read old data, write new data, and restore backups.
8. **Performance/quotas/latency** and production impact.
9. **Deprecation plan** to remove the old path by a specific date.

**Never invent hybrid algorithms, custom padding, or homebrew KDFs** just to work around an SDK limitation. Use an **evaluated profile** and official provider contracts.

### 7.3. Step C — Prepare New Keys and Formats

- Generate **new DEKs/KEKs/signing keys** as required by the migration type.
- Attach **key ID, cryptographic domain, usage, owner, policy/algorithm versions, and successor/predecessor**.
- Configure **workload identity/IAM** under least privilege; never hardcode raw material.
- Introduce **format versions** and testable AAD/encryption context schemas.
- Upgrade **readers/verifiers before or alongside writers** in an order preserving compatibility.
- Build **test vectors and negative tests using test data/keys**; never copy production keys.
- Establish canaries, metrics, and rollbacks **that never revert new writes to the weak config**.

### 7.4. Step D — Cutover: New Writes on New Suite, Time-Bounded Legacy Reads

For data encryption:

~~~text
From cutover onward:
  New Encrypt --> format v2 + approved AEAD + DEK v2
  Decrypt v2  --> policy v2 + AEAD verify
  Decrypt v1  --> restricted legacy reader + migration path
  Encrypt v1  --> DENIED

Post migration/sunset:
  New Encrypt --> v2 only
  Decrypt v1  --> DENIED or archive quarantine per policy
~~~

Never automatically **"try v2 and if it fails try v1 for every input."** That fallback acts as a **downgrade oracle**. Old formats must be recognized from **trusted metadata and explicit schemas**, allowed by policy—never requested arbitrarily by clients.

### 7.5. Step E — Migrate and Verify

- Migrate in **small batches with durable checkpoints and bounded concurrency/quotas**.
- Use **CAS/transactions** to avoid overwriting records modified while workers process them.
- Verify **new AEAD tags, integrity, and business invariants**, not just whether encryption produced bytes.
- If the legacy mode **lacked integrity protection**, find **independent evidence** or suitable verification; never assume decrypted plaintext is trustworthy by default.
- Reconcile **live DBs, archives, snapshots, backups, queues, replicas, and caches**.
- Log events with **operation/outcome/reasonCode/keyRef/algorithmVersion** without raw keys or plaintext.
- Track completion by **actual migrated data**, not simply worker exit status.

### 7.6. Step F — Retire and Destroy

- Stop authorizing new data/signatures under legacy algorithms.
- Revoke temporary grants and unneeded legacy permissions.
- Notify consumers; check revoked/trust states and old-key read policies.
- Test **DR restores** with new keys/formats and retained historical data.
- Destroy key material only after **dependency scans, retention/legal holds, approvals**, and recovery verification.
- Document **irreversible historical risk**, especially if ciphertexts may have been harvested before migration.

## 8. Data at Rest: Migrating from Weak Cipher/Mode to AEAD

Encrypted data at rest typically comprises **ciphertext, key reference, IV/nonce, tag, metadata/AAD, and wrapped DEK**. Distinguish:

- **Data encryption mode:** how the DEK protects plaintext.
- **Key wrapping scheme:** how the KEK protects the DEK.
- **Transport:** how records move between services.
- **Trust/authorization:** which principals may read/decrypt an object.

### 8.1. Versioned Record Format

~~~yaml
# Illustrative example; contains no real keys or data.
formatVersion: "billing-envelope-v2"
securityDomain: "production"
tenantRef: "tenant-A"
objectRef: "invoice-123"
dataAlgorithmSuite: "AES-256-GCM"
dataKeyRef: "dek-invoice-123-v2"
wrapping:
  kekRef: "kms://production/billing/kek-v4"
  wrappingFormat: "provider-approved"
  wrappedDek: "<encoded-encrypted-data-key>"
nonce: "<encoded-96-bit-nonce>"
ciphertextWithTag: "<encoded-ciphertext-and-tag>"
recordRevision: 72
~~~

A v1 record may have a **different format and no tag**; never disguise it as v2 by changing `formatVersion` while keeping the old ciphertext bytes.

### 8.2. AAD Must Bind the Right Object

Example with AES-GCM:

~~~text
AAD:
  formatVersion  = billing-envelope-v2
  securityDomain = production
  tenant         = tenant-A
  object         = invoice-123
  purpose        = billing-invoice
  dataKeyRef     = dek-invoice-123-v2
~~~

**AAD is authenticated but unencrypted**, so never put secrets or sensitive PII inside it if metadata reaches logs. In some KMSs, **encryption context** also appears in provider audit logs.

**AAD/context does not replace application authorization.** Even if a service holds broad `DecryptDataKey` permissions, the app must still verify **the user/workload is authorized for that tenant/object**.

### 8.3. When Legacy Data Lacks an Authentication Tag

A legacy encryption mode may fail to assure plaintext integrity. `Decrypt` returning plausible-looking text **does not prove the data was never tampered with**.

Remediation options:

- Look for **independent MACs/signatures** from trusted origins, clean backups, or protected reference checksums.
- Check business invariants, provenance, and authoritative source systems where available.
- Place **unverifiable** data into **quarantine/manual review** or an authorized risk-acceptance workflow.
- Never automatically re-sign or attach a new AEAD tag to potentially attacker-modified data and call it trusted.

**Re-encryption does not restore lost historical integrity.** It protects plaintext **from that point forward**, without proving past authenticity.

## 9. For Key Wrapping and KMS/HSM

When the weakness lies in the **DEK wrapping scheme** rather than the data cipher, **re-wrapping DEKs** can upgrade the wrapping layer.

### 9.1. When Re-Wrap Targets the Right Layer

~~~text
Data:
  C = AES-GCM(DEK-A, plaintext, nonce, AAD)   // still policy-compliant

Old wrapping:
  W1 = LegacyWrap(KEK-1, DEK-A)

New wrapping:
  W2 = ApprovedWrap(KEK-2, DEK-A)

Post-migration:
  C unchanged, DEK-A unchanged, wrapped DEK/KEK metadata updated.
~~~

This makes sense when **the data cipher and DEK remain secure** and migration targets the **wrapping layer**. Still assess who may have captured old wrapped DEKs, legacy wrapping integrity/security, and whether DEKs could have been unwrapped.

### 9.2. Prefer KMS-Native Rewrap When Supported

Some KMS/HSMs provide server-side re-encrypt/rewrap or key-transfer operations **inside the protection boundary**, keeping raw DEKs out of worker RAM. However, **not every provider offers identical APIs, cross-region, or cross-account capabilities**.

If unsupported, use an approved unwrap+wrap workflow inside an authorized boundary, or **re-encrypt data** per design. Never export a non-exportable KEK or private key to plaintext just to "make migration easier."

### 9.3. Key Origin and Non-Exportability

**KMS/HSM non-exportability** is a key-material protection property, **not proof that the algorithm used with it remains secure**. A key generated/imported under an old profile may still need replacement even if its raw key was never exported.

When creating the new key, verify:

- Entropy source / DRBG / CSPRNG and provenance.
- Key type, algorithm/usage/strength, and provider compatibility.
- IAM key policies, grants, owner, and separation of duties.
- Backup/recovery, import/BYOK rules, and ciphertext migration paths.
- Key version/alias history; never treat `current` as immutable material.
- Audit coverage for Sign/Decrypt/Unwrap and deletion scheduling permissions.

## 10. Digital Signatures and PKI When Schemes or Hashes Weaken

Digital signatures differ from encryption. Data can be signed with a private key **that never leaves an HSM**, yet verification relies on **public-key binding, issuer, signature scheme/hash, timestamps, and trust policies**.

### 10.1. Transitioning Signers and Verifiers in Order

~~~mermaid
sequenceDiagram
    participant Sec as Security/key owner
    participant KMS as KMS/HSM
    participant Signer as Payment Service
    participant Reg as PKI/JWKS/trust registry
    participant Verify as Ledger Service
    Sec->>KMS: Create signing key S2 and new profile
    KMS-->>Reg: Public key/certificate via approval
    Reg->>Verify: Distribute authenticated S2 trust mapping
    Verify->>Verify: Check issuer/audience/algorithm/version
    Sec->>Signer: New Sign uses S2/new profile only
    Signer->>Verify: Event with new signature profile
    Verify->>Verify: Verify signature + authorization + anti-replay
~~~

**Publishing/preparing verifiers before cutting over signers** prevents the system from rejecting all valid events. If the weakness is critical, **halting signing or rejecting the old profile early** may be necessary per incident/security owner decision.

### 10.2. What Does Re-Signing Historical Data Mean?

Sometimes **artifacts, release manifests, contracts, transactions, or evidence logs** were signed under an old profile. You cannot simply overwrite signature bytes in a record and pretend the new signature existed since the original date.

Options depending on legal/business value:

1. **Preserve the original signature** as historical evidence, alongside provenance and algorithm status at signing time.
2. **Append a new signature** over **content/artifacts verified from an independent source**, without overwriting the old signature.
3. Use **trusted timestamps / evidence renewal** per applicable standards and policies when long-term validation is needed.
4. If original content cannot be authenticated, **never "launder" potentially altered data with a fresh signature**.
5. Transition verifier trust/acceptance across **issuer, audience, key usage, algorithm, key status, and time**.

**Mathematical verification alone does not prove business authorization.** The ledger must still check replay/idempotency, event ID, tenant, and policy at processing time.

### 10.3. Hash Collision vs. Hash Preimage

If a digital signature uses a hash with **weakened collision resistance**, risk depends on whether an attacker can produce two payloads with the same digest under the signature scheme's conditions. Do not conclude every hash is broken for every property.

If records rely solely on **unauthenticated hashes**, an attacker controlling storage can modify both data and hash. Migrating to SHA-2/SHA-3 can be part of the fix, yet **signed/MACed provenance or a trusted reference source** is still needed.

### 10.4. PKI/Certificate Migration

A weak signing profile may touch:

- Certificates issued under legacy algorithms/signatures.
- Root/intermediate trust anchors or key strengths needing replacement.
- Public-key registries/JWKS and consumer caches.
- Signed releases and artifact verification.
- Revocation/CRL/OCSP per deployment model.
- Historical signatures requiring timestamps/evidence and retention.

**Replacing a certificate while keeping an inadequate private key or scheme may be insufficient.** Conversely, when only the CA chain changes rather than weak key material, the migration path differs; pinpoint the exact affected assets.

## 11. HMAC, MAC, KDF, and Password Storage

### 11.1. MAC Schemes or Shared Secrets

If an app uses a non-compliant MAC scheme:

- Generate a **new MAC key** with proper entropy and key usage.
- Switch to an approved **MAC construction/profile**, not just a new secret.
- Update both producers and verifiers; bound acceptance of old MACs.
- Record **version/domain/purpose** in authenticated metadata.
- Review messages/tokens verified under the old profile and enforce anti-replay.

**An HMAC key must never be reused as an AES key or password pepper** merely because all are secret byte arrays.

### 11.2. Password Hashes Are Not Ciphertexts

Passwords must be stored using dedicated **password hashing/KDFs** with salts, work factors, and policy—never reversible encryption or fast raw hashes.

When a password verifier scheme or work factor is too weak:

- **You cannot decrypt password hashes** to compute new hashes, because one-way hashes store no plaintext.
- You can **rehash upon successful user login** while plaintext resides transiently in RAM during legitimate authentication.
- If urgent risk demands immediate replacement, trigger **credential resets / forced re-enrollment** per policy.
- Store **salt, scheme, work factor, and version** to verify and upgrade verifiers.
- If a pepper/credential leaked, evaluate rotation and impact as a separate secret incident.

Algorithms such as **Argon2id, scrypt, or PBKDF2** must be selected per environment, library availability, security profile, and approved work factors. **Java 17 JCA does not include a standard Argon2id `SecretKeyFactory` in the base library**, so never claim a built-in JCA provider supports Argon2id without an additional provider.

### 11.3. KDFs for Session Keys and Key Establishment

When upgrading a key-agreement suite, update the protocol's **KDF/key schedule, peer authentication, transcript binding, and key confirmation**. Never improvise by hashing `sharedSecret + nonce` and assuming it replaces an evaluated TLS or AKE protocol.

## 12. TLS, Session Keys, and Protocols When Suites Are Deprecated

Some risks live in **protocol negotiation and parameters**, not KMS key objects.

### 12.1. Components to Review Together

- TLS protocol versions and cipher suite / algorithm negotiation.
- Key exchange / authentication mechanisms and certificate identities.
- Session ticket / resumption policies and lifetimes.
- Client compatibility across service meshes, reverse proxies, gateways, and mobile clients.
- Server certificate key type/length, signature algorithm, and validity.
- Peer identity verification, hostname validation, and mTLS trust.
- Audit/telemetry of connections still negotiating legacy profiles.

**Never let clients pick a "weak fallback" just to connect at any cost.** Any legacy protocol support requires a **scoped exception, end date, segmentation, and monitoring** if policy permits. In some cases fallback is forbidden even at the cost of availability.

### 12.2. Rotating Certificates Does Not Fix Weak Cipher Suites

If an endpoint still allows unapproved protocols/suites, issuing a new certificate **leaves the weak negotiation path open**. Conversely, disabling suites without updating valid clients causes outages. **Inventory clients, run canary rollouts, and execute negative negotiation tests.**

### 12.3. Forward Secrecy and Historical Data

An AKE designed with forward secrecy can bound the fallout of **future long-term key compromise**, yet cannot save **directly compromised session keys** or replace peer authentication.

If past traffic was captured under weak parameters, upgrading TLS today **does not make previously recorded ciphertexts safer**. Historical data evaluation must consider **harvest-now-decrypt-later** threats for data needing long-term secrecy.

## 13. Post-Quantum Cryptography Considerations and Long-Term Planning

One motivation for crypto-agility is **evolving threat models**, including advances in quantum computing. Impacts differ across algorithm families:

- **Public-key agreement/encryption and signature schemes** resting on specific mathematical problems face different risks than symmetric encryption.
- **Data requiring long secrecy lifetimes** must evaluate **harvest-now, decrypt-later** risks.
- **AES, hashes, HMAC**, and symmetric primitives are not evaluated identically to RSA/ECDH/EdDSA; never assume every algorithm "breaks the same way."
- Families such as **ML-KEM** for key establishment and **ML-DSA** for signatures are examples to evaluate in upgrade roadmaps aligned with applicable standards/ecosystems.
- **Hybrid key establishment**, certificate/trust distribution, and algorithm negotiation must follow **evaluated profiles**, never homebrew primitive combinations.

**Never assert one mandatory post-quantum transition deadline across all organizations.** Follow your organization's active policies, standards, requirements, provider capabilities, and data-protection horizons.

**Crypto-agility pays off even before post-quantum migration**: systems tracking key usage, algorithm suites, format versions, consumer inventories, and migration paths adapt far more easily to any advisory.

## 14. Java 17: Coordinating Migration from Legacy Ciphertext to New AES-GCM

This example illustrates a **migration coordinator** converting a **legacy record whose format is no longer permitted for new encryption** into **AES-256-GCM with a fresh KMS-provided DEK**.

Key security points:

- **Never re-implement or simulate weak legacy algorithms** inside the demo. `ApprovedLegacyReader` must be implemented by an authorized system with **independent integrity/provenance evidence** when the old mode lacked authentication.
- **No hardcoded raw keys:** `KmsDataKeyPort` supplies fresh per-operation DEKs and wrapped DEKs under the new KEK per provider.
- Accept only **explicit policy-approved legacy formats**, never arbitrary caller-supplied algorithm names.
- Enforce **trusted workload identity, tenant/object authorization, and approved KMS key references**.
- New encryption uses **AES-GCM + random 96-bit nonce + stable AAD**, with **CAS** updating ciphertext, wrapped DEK, nonce/tag, and format **atomically**.
- If legacy integrity/provenance cannot be verified, **quarantine**—never "re-encrypt and pretend the data is clean."

**Limitation:** this is a compilable Java 17 *orchestration skeleton*, not a production migration tool. KMS adapters, legacy readers, authorization, DB storage, evidence systems, and audits must be implemented for the real environment. The demo intentionally **provides no weak-algorithm decrypt path** to avoid turning the lesson into instructions for keeping weak primitives alive.

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Map;
import java.util.Objects;
import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class WeakAlgorithmRotationCoordinator {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final String OLD_FORMAT = "billing-envelope-v1";
    private static final String NEW_FORMAT = "billing-envelope-v2";
    private static final String NEW_PURPOSE = "billing-invoice";
    private static final int DEK_BYTES = 32;   // AES-256
    private static final int NONCE_BYTES = 12; // 96-bit AES-GCM nonce
    private static final int TAG_BITS = 128;

    enum Result { MIGRATED, ALREADY_MODERN, CONFLICT }

    // Legacy source metadata read from an authenticated store.
    // Never let external callers choose arbitrary algorithms or keyRefs.
    record LegacyRecord(
            String recordId, String tenantRef, String securityDomain,
            String format, byte[] oldCiphertext,
            long revision) {}

    // LegacyReader is only allowed during the migration window
    // and must provide an approved integrity/provenance verification path.
    record VerifiedLegacyPlaintext(
            byte[] bytes, boolean independentIntegrityVerified,
            String trustedEvidenceRef) {}

    interface ApprovedLegacyReader {
        VerifiedLegacyPlaintext readAndVerify(
                LegacyRecord record) throws Exception;
    }

    interface TrustedContext {
        // Returns platform-authenticated workload identity,
        // never taken from caller-supplied HTTP headers.
        String currentMigrationPrincipal();
        void requireMigrationPermission(
                String principal, String tenant, String recordId);
    }

    interface KeyRegistry {
        // Canonical/approved key reference for the production domain.
        String activeApprovedKek(String securityDomain);
        void requireAllowedDomainAndKey(
                String principal, String domain, String keyRef);
    }

    record DataKey(
            byte[] plaintextDek, byte[] wrappedDek,
            String effectiveKeyRef) {}

    interface KmsDataKeyPort {
        // Provider/KMS IAM guarantees origin, usage, policy;
        // adapter must issue a fresh DEK for every encryption.
        DataKey generateDataKey(
                String approvedKekRef, Map<String, String> context)
                throws Exception;
    }

    record ModernRecord(
            String recordId, String tenantRef, String securityDomain,
            String format, String dataAlgorithm, String kekRef,
            byte[] wrappedDek, byte[] nonce,
            byte[] ciphertextWithTag, long revision,
            String legacyEvidenceRef) {}

    interface Store {
        LegacyRecord load(String recordId);
        // Single CAS transaction: verify record ID/tenant/domain/format/
        // old revision, then replace all metadata+ciphertext.
        boolean compareAndSwap(
                LegacyRecord observed, ModernRecord replacement);
    }

    private final TrustedContext context;
    private final KeyRegistry registry;
    private final KmsDataKeyPort kms;
    private final ApprovedLegacyReader legacyReader;
    private final Store store;

    public WeakAlgorithmRotationCoordinator(
            TrustedContext context, KeyRegistry registry,
            KmsDataKeyPort kms, ApprovedLegacyReader legacyReader,
            Store store) {
        this.context = Objects.requireNonNull(context);
        this.registry = Objects.requireNonNull(registry);
        this.kms = Objects.requireNonNull(kms);
        this.legacyReader = Objects.requireNonNull(legacyReader);
        this.store = Objects.requireNonNull(store);
    }

    private static byte[] aad(
            String domain, String tenant, String recordId)
            throws Exception {
        // Deterministic encoding: each field is length-prefixed.
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(bytes);
        for (String field : new String[] {
                NEW_FORMAT, domain, NEW_PURPOSE, tenant, recordId }) {
            byte[] value = field.getBytes(StandardCharsets.UTF_8);
            out.writeInt(value.length);
            out.write(value);
        }
        out.flush();
        return bytes.toByteArray();
    }

    private static Map<String, String> wrappingContext(
            String domain, String tenant, String recordId) {
        // KMS context is typically NOT secret data;
        // do not put plaintext or sensitive PII into logs/context.
        return Map.of(
                "domain", domain,
                "purpose", "billing-dek-wrap-v2",
                "tenant", tenant,
                "object", recordId);
    }

    public Result migrateOne(String trustedRecordId)
            throws Exception {
        String principal = context.currentMigrationPrincipal();
        if (principal == null || principal.isBlank()
                || trustedRecordId == null || trustedRecordId.isBlank()) {
            throw new SecurityException("Missing migration identity");
        }

        LegacyRecord row = store.load(trustedRecordId);
        if (row == null || row.format() == null
                || !trustedRecordId.equals(row.recordId())
                || row.tenantRef() == null || row.tenantRef().isBlank()
                || row.securityDomain() == null
                || row.securityDomain().isBlank()) {
            throw new SecurityException("Unknown record/format");
        }

        context.requireMigrationPermission(
                principal, row.tenantRef(), row.recordId());

        if (NEW_FORMAT.equals(row.format())) {
            return Result.ALREADY_MODERN;
        }
        if (!OLD_FORMAT.equals(row.format())
                || row.oldCiphertext() == null
                || row.oldCiphertext().length == 0) {
            throw new SecurityException("Unapproved legacy record");
        }

        String kekRef = registry.activeApprovedKek(
                row.securityDomain());
        if (kekRef == null || kekRef.isBlank()) {
            throw new SecurityException("No approved KEK");
        }
        registry.requireAllowedDomainAndKey(
                principal, row.securityDomain(), kekRef);

        // Legacy reader must verify independent evidence: signature/MAC,
        // canonical data, or an approved integrity source.
        VerifiedLegacyPlaintext verified =
                legacyReader.readAndVerify(row);
        byte[] plaintext =
                verified == null ? null : verified.bytes();
        byte[] dek = null;
        try {
            if (plaintext == null
                    || !verified.independentIntegrityVerified()
                    || verified.trustedEvidenceRef() == null
                    || verified.trustedEvidenceRef().isBlank()) {
                throw new SecurityException(
                        "Unverified legacy data; quarantine");
            }

            DataKey generated = kms.generateDataKey(
                    kekRef, wrappingContext(
                            row.securityDomain(),
                            row.tenantRef(), row.recordId()));
            dek = generated == null ? null : generated.plaintextDek();

            if (dek == null || dek.length != DEK_BYTES
                    || generated.wrappedDek() == null
                    || generated.wrappedDek().length == 0
                    || !kekRef.equals(generated.effectiveKeyRef())) {
                throw new SecurityException("Invalid KMS data key");
            }

            // Assumes adapter generates a fresh DEK per migration call.
            byte[] nonce = new byte[NONCE_BYTES];
            RANDOM.nextBytes(nonce);
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.ENCRYPT_MODE,
                    new SecretKeySpec(dek, "AES"),
                    new GCMParameterSpec(TAG_BITS, nonce));
            cipher.updateAAD(aad(
                    row.securityDomain(),
                    row.tenantRef(), row.recordId()));
            byte[] ciphertextWithTag = cipher.doFinal(plaintext);

            ModernRecord replacement = new ModernRecord(
                    row.recordId(), row.tenantRef(),
                    row.securityDomain(), NEW_FORMAT,
                    "AES-256-GCM", kekRef,
                    generated.wrappedDek().clone(),
                    nonce, ciphertextWithTag, row.revision() + 1,
                    verified.trustedEvidenceRef());

            // CAS updates all related fields in a single transaction.
            boolean changed = store.compareAndSwap(row, replacement);
            return changed ? Result.MIGRATED : Result.CONFLICT;
        } finally {
            if (dek != null) Arrays.fill(dek, (byte) 0);
            // Zero plaintext array only if the worker owns it.
            // Demo contract: legacyReader returns a dedicated copy to caller.
            if (plaintext != null) Arrays.fill(plaintext, (byte) 0);
        }
    }

    // No main or hardcoded fake KMS key: adapter implementations
    // must use real KMS/HSM SDKs and approved policies.
}
~~~

### 14.1. What the Code Intentionally Enforces

1. **v1/v2 format distinction:** never chooses an algorithm from an arbitrary client-sent string.
2. **Authorization before crypto:** workflow must be authorized for the tenant/record and domain.
3. **Legacy reads encapsulated in a restricted interface:** weak algorithms do not leak into the new-write path.
4. **Mandatory evidence:** if v1 plaintext lacks independent integrity/provenance verification, migration **fails closed / quarantines**.
5. **Fresh keys from KMS:** `generateDataKey` supplies a temporary DEK and wrapped DEK without hardcoded raw keys.
6. **Exact KMS effective key ID:** avoids issuing DEKs under a KEK outside the approved domain.
7. **Fresh AES-GCM:** fresh nonce, 128-bit tag, AAD binding format/domain/tenant/record.
8. **Atomic CAS:** prevents pairing v2 ciphertext with v1 wrapped DEK or vice versa.
9. **No logging of keys/secrets:** audit implementations store only metadata and outcomes.
10. **Best-effort zeroization:** only narrows byte retention in owned arrays; the JVM/SDK may still hold other copies.

### 14.2. What Must Be Added Before Production

- `ApprovedLegacyReader` must uphold a **real integrity contract**; if legacy ciphertexts lack authenticated integrity, locate independent trusted data provenance or manual approval—**never default `independentIntegrityVerified=true`**.
- `Store` must implement **real transactions/CAS**, checking record ID, tenant, domain, format, and revision rather than separate check-then-put calls.
- `ModernRecord` and `DataKey` hold mutable `byte[]`; clone at boundaries and manage plaintext memory lifetimes.
- `KeyRegistry` must validate **canonical KMS key/account/type/usage** rather than trusting aliases or self-reported tags.
- `TrustedContext` must rely on platform identity/approvals, never user-supplied `ENV` or HTTP headers.
- Real schemas must persist **key versions, algorithm parameters, nonces/tags, wrapped DEK format, AAD definitions, and provider encryption context**.
- Add **AES-GCM read-back verification** of written records and an approved byte-level reconciliation path.
- If another worker already migrated `LegacyRecord`, `Store.load` could return a v2 record; real interfaces should model a **union type across record versions** rather than forcing v2 into `LegacyRecord`. `ALREADY_MODERN` here merely illustrates idempotency.
- Add **rate limiting, retry/backoff, KMS quotas, checkpoints, dead-letter queues, monitoring, DR drills, approvals, and dry-runs**.
- No **legacy decrypt** source code or weak-algorithm repair code is included—an intentional choice so the lesson never becomes a guide for deploying weak primitives.

### 14.3. What If Legacy Plaintext Cannot Be Verified?

Some weak algorithms/modes provide no authentication. Without a trusted MAC/signature or authoritative original to compare against, **never silently treat a successful `Decrypt` as verified integrity**.

Options:

- Route records to **quarantine** for manual reconciliation or comparison against an authoritative source.
- Risk-classify the data source; obtain an **approved exception** when migration is mandatory and bounds are proven.
- Where evidence is insufficient, **document historical data uncertainty**; re-encryption cannot repair prior undetected tampering.
- If the data no longer needs retention, evaluate deletion per permissions and legal holds rather than migrating blindly.

## 15. Atomicity, Idempotency, and Concurrency During Migration

### 15.1. Why Is CAS Needed?

Suppose a worker reads a v1 record at revision 12; while decrypting and re-encrypting, a legitimate request updates the object to revision 13. Unconditional overwrite causes **lost updates** or pairs old-data ciphertext with new metadata.

Updates must predicate on **record ID, tenant/domain, revision, and format**:

~~~sql
-- SQL pseudocode; all parameters are bound, never string-concatenated.
UPDATE encrypted_object
SET format_version = :new_format,
    algorithm_suite = :new_algorithm,
    kek_ref = :new_kek_ref,
    wrapped_dek = :new_wrapped_dek,
    nonce = :new_nonce,
    ciphertext_with_tag = :new_ciphertext_with_tag,
    legacy_evidence_ref = :trusted_evidence_ref,
    revision = revision + 1
WHERE id = :record_id
  AND tenant_ref = :trusted_tenant_ref
  AND cryptographic_domain = :trusted_domain
  AND format_version = :expected_old_format
  AND revision = :expected_revision;
~~~

If **0 rows update**, **reload** and determine whether the record was already migrated, modified, or deleted. Never blindly retry with stale encryption output.

### 15.2. No Distributed Transaction Across KMS and DB

KMS `GenerateDataKey` may succeed while the DB write fails. Workers may generate a fresh DEK/blob on retry per policy, provided **no inconsistent partial update is persisted**.

Therefore maintain:

- **Idempotency keys/checkpoints** per record and migration plan.
- Retry paths distinguishing **KMS timeout/throttling**, **`AccessDenied`**, **invalid context**, **legacy integrity failure**, and **DB CAS conflict**.
- Never log raw DEKs, plaintext, or wrapped key blobs when dead-lettering.
- Bounded concurrency preserving online read capacity.
- **Pause/resume/abort** controls that never reopen weak new writes.

### 15.3. Conditional Dual-Read, Not Downgrade

**Dual-read** means readers understand **v1 and v2 formats**, selecting strictly by **trusted record format + policy**. It never means trying every algorithm until plaintext appears.

**Single-write v2** is the safety rule: post-cutover, every writer emits **v2 ciphertexts**, even when reading v1 input through legacy support.

**Never leave `legacy-read` enabled forever.** Set a sunset date, exception owner, and monitor remaining v1 reads.

## 16. Backups, DR, Cryptoperiods, and Old-Key Destruction

Changing algorithms can produce situations where:

- The live DB uses v2, yet **old snapshots hold v1 ciphertexts**.
- Key rotation moved the KEK, yet backups hold wrapped DEKs under the old KEK.
- The DR region holds a newer data snapshot yet lacks matching KMS key material/objects.
- Production verifiers stopped trusting v1 signatures, while archive artifacts need historical event verification.
- HSM backups or imported key material follow different recovery policies from provider-generated keys.

### 16.1. Four Questions Before Retirement

1. **Which data still needs the v1 algorithm/key to read?** Include archives, cold storage, backups, queues, caches, and replicas.
2. **Can those copies be migrated?** If not, is there an **isolated, time-bounded, approved legacy decrypt service**?
3. **Are RPO/RTO still met?** Do restores preserve key versions, nonces/tags, AAD/context, and current trust state?
4. **Would destruction cause irreversible data loss?** Did data/security owners approve with recorded evidence?

### 16.2. Restore Drills Must Test Data, Not Just Key Existence

A test checking only that KMS `DescribeKey` returns `ENABLED` **does not prove ciphertexts can decrypt and verify**.

Using authorized representative test data:

- Restore both v1 and v2 point-in-time snapshots.
- Confirm readers/verifiers select the proper format/profile and key state.
- Decrypt data under valid permissions and verify AEAD tags and business invariants.
- Confirm current revocation/algorithm policies are not **rolled back by old snapshots**.
- Revoke temporary KMS/DR permissions and log audits.

**Replication does not replace independent backups** if accidental deletions, compromises, or broken policies replicate across regions.

### 16.3. Crypto-Shredding vs. Migration

**Crypto-shredding** aims to make encrypted data **unrecoverable** by eliminating required key material within controlled boundaries. Migration aims to **keep data readable under a stronger profile**.

**A successful migration cannot be called crypto-shredding** if old DEK/KEK copies persist in HSM backups, logs, or outside the organization. Equally, never destroy old keys while backups still require reading under retention.

## 17. IAM, KMS Policy, Separation of Duties, and Auditing

### 17.1. Who Should Do What?

| Role | Should Be Allowed | Should Not Have by Default |
| --- | --- | --- |
| **Application writer** | Encrypt/Sign new data using approved active profile/key. | Writing legacy algorithms post-cutover; editing policy. |
| **Legacy migration reader** | Decrypt v1 within short-lived approved scope. | Exporting KEKs, arbitrary Signing, reading all tenants. |
| **KMS/HSM operator** | Manage key lifecycles/backups per approved plan. | Unnecessary access to business plaintext. |
| **Security/crypto owner** | Approve replacements, exceptions, sunsets, and incident response. | Bypassing audits/quorum. |
| **Data owner** | Data classification, retention, migration order, exceptions. | Picking algorithms outside security policy. |
| **SRE/DR** | Canaries, metrics, restore tests, compliant app rollbacks. | Re-enabling prohibited primitives. |
| **Auditor/SOC** | Read authorized evidence and policy history. | Raw DEKs, private keys, recovery shares. |

**Break-glass** access must be scoped to specific key refs, operations, domains, TTLs, approvals, and audits; never create wildcard `kms:*` accounts just to "run migration faster."

### 17.2. Sample Key-Free Audit Event

~~~json
{
  "eventType": "CRYPTO_ALGORITHM_MIGRATION",
  "service": "billing-service",
  "cryptographicDomain": "production",
  "recordRef": "opaque-invoice-ref",
  "sourceFormat": "billing-envelope-v1",
  "targetFormat": "billing-envelope-v2",
  "sourceAlgorithmSuiteRef": "legacy-data-profile",
  "targetAlgorithmSuiteRef": "AES-256-GCM",
  "targetKekRef": "billing-kek-v4",
  "operation": "MIGRATE_ENCRYPTED_RECORD",
  "outcome": "MIGRATED",
  "policyVersion": "crypto-policy-v7",
  "approvalRef": "approved-change-ref",
  "correlationId": "opaque-request-id"
}
~~~

**Never log** plaintext, raw DEKs/KEKs, private signing keys, seeds, tokens, HSM recovery shares, or raw full KMS responses. Algorithm/key references and tenant IDs are also access-controlled metadata.

### 17.3. Metrics to Monitor

- Count of **new writes** still using old algorithm suites **after cutover**: target is zero.
- Share of v1/v2 records/ciphertexts across archives and backups.
- Volume of **legacy Decrypt/Verify** by principal, key ID, and policy exception.
- Migration successes, quarantines, DB CAS conflicts, invalid tags, and independent provenance failures.
- KMS quotas/throttling/`AccessDenied` and key policy edits.
- Verifiers still accepting retired signatures/algorithms out of policy.
- Clients/TLS sessions still negotiating legacy suites.
- Restore drill RPO/RTO and key-version coverage.
- Percentage of old-key dependencies verifiably eliminated.
- Blocked **algorithm downgrade** attempts at gateways and data readers.

A report reading "100% jobs processed" does not mean "100% data migrated" if **quarantined rows, unscanned snapshots, or un-upgraded consumers** remain.

## 18. Difficult Edge Cases and How to Handle Them

### 18.1. Missing Original Plaintext or Legacy Key

If the key needed to decrypt v1 is lost, **creating key v2 cannot decrypt v1 ciphertexts**. Only valid recovery/backups can help, or data owners must accept loss of access.

If the key exists yet legacy ciphertexts fail verification, apply **provenance checks/quarantine**—never rewrite metadata to legitimize unverified data.

### 18.2. Third-Party Clients Cannot Upgrade on Time

A partner or mobile client may support only suite v1:

- Classify impacted data and protocols.
- Offer a **compatibility plan** if security policy allows, with segmentation and a firm end date.
- Announce the sunset, ship new versions, and measure adoption.
- Never let one client **downgrade the entire system** solely for legacy support.
- If safe compatibility is impossible, **reject legacy connections/operations** under authorized decision.

### 18.3. Concurrent Key Rotation and Algorithm Migration

You may have to replace **data suite, DEK, KEK, certificate/signing key, and format** within the same initiative. The risk is **not knowing which layer caused a failure**.

Stage through **independently verifiable milestones**, e.g.:

1. Prepare v1/v2 reads and metadata schemas.
2. Create new KMS KEK/DEK for v2 and key usage policies.
3. Canary v2 new-writes; verify v2 reads.
4. Migrate a small v1 batch; reconcile integrity and performance.
5. Scale migration while separating KMS/DB/format/legacy-integrity errors.
6. Disable v1 new-writes; end legacy-read once data/DR permit.
7. Retire/destroy old keys per dependencies/retention.

**Do not change too many layers simultaneously without rollback/diagnostic isolation.** Yet if a primitive poses an emergency risk, prioritize containment and move quickly per incident decisions.

### 18.4. Algorithm Policy Drift Between Signer and Verifier

Signer switches to S2 while verifiers still permit weak algorithms due to caching—or verifiers block S1 before clients receive S2, causing an outage.

Mitigations:

- Use **signed/trusted key metadata** carrying issuer, audience, algorithm, version, and validity/revocation.
- Roll out verifier readiness before new Sign when risk allows.
- Monitor weak signatures still accepted, not just Sign counts.
- Audit trust updates and prevent rollbacks.
- Distinguish conditional **historical Verify** from **accepting new transactions**.

### 18.5. Rotating Keys Inside HSM Without Changing the Protocol

An HSM may protect an RSA key well while the application uses an unapproved **padding scheme or signature profile**. KMS/HSM custody **does not replace validation of algorithms and context**.

Conversely, a strong new cipher mode is unsafe if private signing keys or KEKs leak into logs or build artifacts. Migration must inspect **the full control chain**.

## 19. Realistic Scenario: Billing, Payment, and Ledger

Suppose a platform comprises:

- **Billing Service:** stores invoice ciphertexts via envelope encryption.
- **Payment Service:** signs payment events and release artifacts.
- **Ledger Service:** verifies signatures and posts entries under authorization and anti-replay.

### 19.1. Billing: From Legacy Encryption Format to AEAD v2

Before migration:

~~~text
format-v1:
  Ciphertext: legacy-mode( DEK-A, invoice )
  Wrapped DEK-A: under KEK-v3
  Metadata: lacks authenticated AAD or verification evidence

format-v2:
  Ciphertext + tag: AES-256-GCM( DEK-B, invoice, nonce, AAD )
  Wrapped DEK-B: under KEK-v4
  Metadata: format, suite, keyRef/version, domain, tenant, object
~~~

**The core issue is not that KEK-v3 "expired,"** but that **data cipher/profile v1 no longer meets policy**. Rewrapping DEK-A under KEK-v4 alone is insufficient. Billing must:

1. Block v1 new writes.
2. Ensure v2 readers and registry entries are deployed.
3. Read v1 via a restricted reader and verify provenance of old data.
4. Generate DEK-B and AES-GCM encrypt with AAD v2 and new metadata.
5. CAS-update records and verify tags/consistency.
6. Reconcile backups/archives; retire legacy keys only once no valid dependency remains.

If attackers read v1 data prior to migration, **moving to v2 does not revoke already-exposed information**.

### 19.2. Payment: Replacing an Old Signature Profile

Payment uses an unapproved legacy signature profile. Required steps:

1. Create **signing key S2** in KMS/HSM with an approved scheme.
2. Register trusted public key/certificate S2 with issuer, audience, key usage, and version.
3. Ensure Ledger/partners can verify the new profile.
4. Cut over new Sign to S2 while monitoring events still signed under the old profile.
5. Assess historical signed artifacts with provenance and time policy to decide whether re-signing or evidence renewal is required.
6. Revoke S1 Sign privileges and update verifier trust appropriately.

**A fresh signature on an event must never claim the event was originally signed with the new algorithm before migration.** Preserve accurate history and evidence.

### 19.3. Ledger: Verification Is More Than Math

Ledger must verify:

- Key comes from the right **trusted issuer/registry**.
- Signature scheme/algorithm belongs to the **current allowlist**.
- `kid`, key usage, issuer, audience, tenant, cryptographic domain, and status.
- Signature bytes match the canonical event.
- Event ID, authorization, and replay/idempotency.
- Explicit policy for historical events and valid timestamps once the old algorithm is unsafe.

`Verify=true` under any attacker-supplied public key **does not prove Payment Service signed it**.

### 19.4. One Program, Three Migration Targets

| Service | Weakness | Actual Work Required |
| --- | --- | --- |
| **Billing** | Legacy data cipher/profile. | Data re-encryption, DEK successor, and envelope schema. |
| **Payment** | Legacy signature/hash/key profile. | New signing key/algorithm, public trust rollout, legacy signature policy. |
| **Ledger** | Verifier still trusts legacy profile out of policy. | Trust/verification rule migration and audit of historical acceptance. |

**Calling a program "rotate all keys" poorly describes these tasks.** Break down by **operation, root cause, target asset, and acceptance evidence**.

## 20. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Generating new keys while keeping weak mode. | Vulnerable to the same attack class. | Upgrade algorithm suite, format, and implementation. |
| Rewrapping DEK when weakness is in data cipher. | Weak ciphertexts stay unchanged. | Re-encrypt data using new data algorithm/DEK. |
| Renaming `algorithm=v2` in metadata. | Readers parse wrong bytes/parameters; integrity fails. | Actually migrate ciphertexts/schemas and verify. |
| Treating all SHA-1 uses identically. | Unfounded conclusions or missed critical uses. | Evaluate specific security property and purpose. |
| Treating AES-GCM nonce reuse as an AES key-size flaw. | Nonce generation goes unfixed; risk persists. | Nonce uniqueness, key usage budgets, DEK rotation. |
| Keeping `Encrypt(v1)` as a permanent fallback. | Downgrade risk and lasting technical debt. | Single-write new; time-bounded, monitored legacy read. |
| Trying every algorithm when Decrypt fails. | Downgrade oracle and cross-context decryption. | Trusted format/version, allowlist, fail closed. |
| Skipping verification on legacy plaintext. | Re-encrypts tampered data and treats it as clean. | Independent provenance, manual review/quarantine. |
| Changing keys without updating verifiers/clients. | New signatures rejected or weak ones still trusted. | Publish-before-switch and trust policy rollout. |
| Re-signing modified artifacts as originals. | "Launders" false provenance and misleads audits. | Trusted content source, append signature, keep evidence. |
| Replacing certificate while keeping weak TLS suites. | Legacy protocol path stays open. | Protocol/cipher negotiation tests and deprecation. |
| Upgrading password hash by changing metadata salt. | Breaks password verifier without adding security. | Rehash upon valid password presentation or reset. |
| Assuming KMS non-exportable suffices. | HSM can still run weak schemes or suffer API abuse. | Algorithm policy + IAM + crypto usage review. |
| Not recording key/algorithm versions. | Cannot reliably decrypt/verify history. | Registry + format version + key lineage. |
| Binding mutable `current` alias into AAD. | Rotation breaks AES-GCM tags. | Stable AAD and proper migration formats. |
| Granting KMS admin to migration workers. | Out-of-scope escalation/Export/Destroy risk. | Least privilege, JIT, and separation of duties. |
| Logging KMS responses for debugging. | Leaks plaintext DEKs/credentials into observability. | Typed allowlist audits, secret-free logging. |
| Skipping CAS during online migration. | Mismatched ciphertext/wrapped DEK or lost updates. | Atomic updates, revisions, idempotency. |
| Ignoring snapshots/archives/DR. | Deleting old keys renders history unreadable. | Dependency graphs and restore drills. |
| Watching only "100% jobs done." | Misses failed/quarantined rows or non-live stores. | Reconcile by inventory and coverage. |
| Assuming rotation erases data attackers already read. | Misjudges residual risk. | Analyze exposure history and notifications. |
| Switching to unvetted new libraries. | New crypto bugs, interop failures, or outages. | Approved providers, test vectors, canary/rollback. |
| Asserting one profile is permanent across years/orgs. | Compliance failure or missed transitions. | Cross-check standards/policies active at deployment. |

## 21. Pre-Completion Checklist for Algorithm-Weakening Rotation

1. **Trigger:** Identified which algorithm/profile weakened, why, and with what evidence?
2. **Scope:** Are crypto operations, key families, material versions, and data inventories complete?
3. **Threat:** Analyzed impact on confidentiality/integrity/authenticity and historical data?
4. **Cryptoperiod:** Separated new-write originator period from legacy-read recipient period?
5. **Replacement:** Are suite/parameters/key length/mode approved by policy and providers?
6. **Key origin:** Generated new keys via CSPRNG/KMS/HSM with proper domain/usage and provenance?
7. **IAM:** Scoped worker, application, and KMS grants by resource/operation/tenant?
8. **Data format:** Versioned format, authenticated metadata, nonce/tag, AAD, and exact key references?
9. **Binding:** Algorithms and key IDs selected from trusted policy rather than client strings?
10. **New-write cutover:** Stopped all writers from emitting ciphertexts/signatures under the old profile?
11. **Migration type:** Clear on whether **re-encrypt, re-wrap, re-sign, rehash, or protocol migration** is needed?
12. **Legacy integrity:** Can legacy plaintext origin/provenance be verified independently before re-encryption?
13. **Concurrency:** CAS/idempotency, error classification, and durable checkpoints in place?
14. **Verifier readiness:** Do clients/partners, PKI/JWKS, and trust policies support the new profile?
15. **Historical evidence:** Do old signatures/artifacts have time policies, timestamps/provenance, and retention?
16. **Password storage:** Work factors/salts/KDFs migrated via login/reset rather than "decrypting hashes"?
17. **TLS:** Weak suites/protocols disabled and client negotiation tested against fallbacks?
18. **Operations:** Monitoring migration latency, quotas, error budgets, and weak new writes?
19. **Inventory coverage:** Scanned live data, replicas, archives, snapshots, queues, and backups?
20. **DR:** Restore drills with old/new key/algorithm versions and current revocations passed?
21. **No secrets in logs:** Zero raw DEKs/KEKs/private keys, tokens, seeds, or plaintext in logs/traces/CI?
22. **Retirement:** Legacy new-use revoked; read-only exceptions time-bounded and approved?
23. **Destruction:** All dependencies assessed before destroying old keys?
24. **Residual risk:** Documented historical data/signatures potentially exploited before cutover?
25. **Postmortem:** Improved crypto-agility, inventory, and algorithm-downgrade detection?

## 22. Self-Check Questions

1. How does **rotation on algorithm weakening** differ from **scheduled rotation** and **key compromise**?
2. Why does generating a new AES key while continuing ECB fail to fix the problem?
3. How does **originator-usage cryptoperiod** differ from **recipient-usage**?
4. When is **re-wrapping DEKs** sufficient vs. when must you **re-encrypt ciphertexts**?
5. Why does re-wrapping the same DEK fail to rescue data encrypted under a weak mode?
6. If a raw DEK leaked while the algorithm remains strong, what changes in the plan?
7. Why store `algorithmSuiteId`, `formatVersion`, and `keyVersion` separately?
8. Why should a verifier never try every signature algorithm declared by a token?
9. Is a mathematically verifiable historical signature enough to prove a current event is trustworthy?
10. When re-signing artifacts, why preserve evidence of the original instead of overwriting the old signature?
11. Under what conditions does a hash's collision risk impact signatures without generalizing to every hash application?
12. Can weak password hashes be upgraded by "decrypting the hash"?
13. If an HSM holds a private key as non-exportable, do signature-profile weaknesses vanish?
14. Why can a TLS cipher-suite migration not finish merely by reissuing certificates?
15. What does **forward secrecy** protect, and can it save a directly compromised session key?
16. Why verify **independent integrity** before re-encrypting legacy data lacking an authentication tag?
17. If KMS `GenerateDataKey` succeeds yet DB CAS fails, how can you retry safely?
18. Why must `legacy-read` be time-bounded and audited instead of permanent?
19. Why might production-DR still need old key versions after the live DB uses the new suite?
20. If backups/v1 keys needed to read data are lost, can creating key v2 recover that data?
21. What metadata and governance paths prepare a system for post-quantum migration?
22. When Billing upgrades its data cipher, Payment its signature scheme, and Ledger its verifier, why is "rotate all keys" insufficient?
23. What proves migration covered **archives, snapshots, and consumers**, not just the live DB?
24. When can legacy keys be destroyed without breaking recovery and retention?
25. Which audit metadata supports investigation without leaking secrets?
26. Why can migration never recall information an attacker captured before cutover?

**Takeaway:** **Rotation on algorithm weakening** requires **pinpointing the inadequate algorithm, mode, protocol, or parameters**, deciding from the threat model, and **migrating the right cryptographic layer**: **re-encrypt data** when the data cipher is weak; **re-wrap DEKs** when the wrapping scheme/KEK must change while DEKs stay safe; **re-sign/update trust** when a signature profile weakens; **rehash/reset** when password verifiers are too weak; or **upgrade protocol suites** for TLS/AKE. Only architectures with **key inventories, versioned formats, KMS/HSM custody, least-privilege IAM, separate cryptoperiods for new writes and legacy reads, CAS/idempotency, audits, backup/DR, and sunset policies** can swap algorithms without losing data or leaving downgrade paths. Migration **strengthens future protection**, yet **cannot erase past exposure of already-attacked ciphertexts or signatures**.
