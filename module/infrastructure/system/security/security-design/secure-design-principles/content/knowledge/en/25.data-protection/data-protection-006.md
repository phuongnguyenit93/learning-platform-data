# Key Separation and Key Rotation

> **Chapter:** Data protection  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Focus:** Separating keys by **purpose, environment, tenant, trust level, and usage rights**; designing **rotation, revocation, disabling, rewrapping, and re-encryption lifecycles** for systems handling sensitive data. This lesson applies **least privilege**, **secure defaults**, **defense in depth**, **fail secure**, **trust boundary** identification, **attack surface** reduction, and pre-deployment architecture decision reviews.

## 1. Opening Scenario: One Key Protecting Too Many Things

A SaaS platform manages documents for three tenants: A, B, and C. In its initial version, the engineering team creates a single environment variable:

```text
MASTER_SECRET=<a-long-secret>
```

They then reuse this secret directly to:

- Encrypt documents for every tenant.
- Generate webhook HMACs.
- Sign internal session tokens.
- Encrypt backup archives and exported data.
- Generate verification codes for support tasks.

When an export worker leaks its environment variables, operators want to "rotate `MASTER_SECRET` right away." Yet changing that single variable triggers three conflicting impacts: legacy data becomes undecryptable, active webhooks/tokens invalidate unpredictably, and backup decryption becomes uncertain. Conversely, keeping the old key for compatibility leaves the exposed blast radius dangerously wide.

**The architectural flaw is not merely the leaked key**: the system failed to separate **key purpose**, **key ownership**, **decrypt/verify capabilities**, **tenant scope**, and **independent key lifecycles**. An incident in a report-export worker should never automatically enable an attacker to forge auth tokens or decrypt every backup across the entire platform.

**Two complementary principles:**

1. **Key separation:** Never arbitrarily reuse the same secret material across distinct purposes, assets, tenants, or trust domains with differing privileges; partition usage and administration scopes to contain blast radius.
2. **Key rotation:** Replace active key material/versions through a controlled lifecycle, **preserving access or verification for valid retained data** while retiring legacy key privileges per policy.

A new key alias or environment variable name **does not mean key material was replaced**. A new key **does not mean old data was re-encrypted**. Disabling a key **does not erase already-exposed plaintext or data copies**.

### Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish symmetric encryption keys, AEAD keys, HMAC keys, signing private keys, verification public keys, data-encryption keys (DEKs), key-encryption keys (KEKs), root/master keys, and key references.
2. Design key separation by purpose, tenant/cell, environment, region, workload, and KMS permissions.
3. Understand *envelope encryption*, wrapping/unwrapping DEKs, and distinguish **rewrap**, **data re-encryption**, and **signing-key rotation**.
4. Build lifecycles `issue → active → decrypt/verify-only → retire → disable → destroy` suited to each key and data class.
5. Analyze risks around nonces/IVs, AAD/encryption context, key IDs, metadata versioning, and key caches.
6. Plan scheduled rotations and compromise responses, covering backups, queues, DR, tokens, and multi-region setups.
7. Evaluate least privilege, separation of duties, access control, HSM/KMS, auditing, and tests preventing data loss or fail-open behavior.

## 2. Glossary: "Key" Encompasses Artifacts with Distinct Jobs

| Concept | Function | Output / Evidence | Must Not Be Conflated With |
|---|---|---|---|
| **Encryption key** | Protects content confidentiality under suitable algorithm | Ciphertext, often with nonce/tag | Signing key or HMAC |
| **AEAD key** | Encrypts while protecting integrity via authenticated encryption | Ciphertext + tag, typically with nonce/AAD | Preventing unauthorized access post-decryption |
| **DEK – Data Encryption Key** | Encrypts business data or a data group | Encrypted document/report ciphertext | KEK / root key |
| **KEK – Key Encryption Key** | Protects/wraps a DEK or another key | Encrypted/wrapped DEK | The payload encrypted by the DEK |
| **Root / master key** | Root of administrative or derivation hierarchy, per design | Authority to govern or derive subkeys | A shared secret used directly for all operations |
| **HMAC key** | Computes/verifies message authentication tags | Authentication tag / MAC | Encryption key or password verifier |
| **Signing private key** | Digitally signs data, tokens, or artifacts | Digital signature | Document decryption key |
| **Verification public key** | Verifies signatures | Verification result | Secret granting signing authority |
| **Key reference / ID** | Identifies key and version inside a trusted namespace | ID/version in metadata/KMS | Key material or proof of decrypt authorization |
| **Key alias** | Product-specific logical pointer to a key/version | `reports-active` | Proof that key material rotated |
| **Nonce / IV** | Mode-specific input parameter | Stored alongside ciphertext where appropriate | A second arbitrary secret key |
| **AAD** | Associated data authenticated without necessarily being encrypted | Tenant/resource/purpose binding | Self-asserted client metadata trusted blindly |
| **KMS / HSM** | Policy-enforced key management and cryptographic service | Key operations, audits, and lifecycle | Complete business AuthZ for every object |

### 2.1. Key Material, Identity, and Authorization

```text
Key identity:      kms://region/service/tenant-A/documents/v7
Key material:      secret bytes held by the key management system
Allowed usage:     Encrypt/Decrypt/Wrap/Unwrap per policy
Authorized actor:  document-api-prod or scoped export-worker
Lifecycle:         ACTIVE / DECRYPT_ONLY / DISABLED / DESTROYED
```

Not every KMS exposes these exact state or operation names; this is a logical model. A Key ID may appear in metadata, yet the ID **never proves a caller is authorized to use the key**. Key material must never appear in logs, source code, URLs, events, or API responses.

### 2.2. Length Alone Does Not Make a Secret a Valid Key

Use keys generated by a cryptographic random source with sufficient entropy and algorithms/modes supported by trusted libraries. Human-chosen passwords should never be used directly as AES keys; if password-derived encryption is required, use a password KDF with appropriate cost parameters and threat model.

Similarly, `SHA256(password)` is not by itself a secure key or password management scheme. **Key separation is an architectural decision**, not renaming variables or arbitrarily hashing a shared secret.

## 3. Why Key Separation Matters in Security Design

An attacker does not need to break cryptography if they can steal a key or trick a service holding KMS access into decrypting on their behalf. Blast radius depends on **what the key can do and where it resides**.

| Incident | With One Shared Master Secret | With Proper Key & Privilege Separation |
|---|---|---|
| Export worker suffers RCE | Compromises platform-wide key across all purposes | Worker decrypts only job/cell scope; cannot sign auth tokens |
| Webhook HMAC key leaks | Exposes document decryption and token forgery if reused | Limited to affected partner messages; still requires rotation |
| Tenant A offboards | Cannot govern A's lifecycle independently | A-scoped keys/grants support controlled revocation and retention |
| Backup restore exposed | Compromises live data and signing authority if shared | Separate backup keys/restore rights; still requires AuthZ at use |
| Token signing key leaks | Forges tokens and decrypts data if shared | Confined to signing scope; clean signer replacement workflow |
| Scheduled rotation | Single swap disrupts every workflow | Schedules tailored per purpose, dataset, SLA, and retention |
| Audit / DR recovery | No clear owner for legacy keys and copies | Key catalog/versions, backups, and recovery runbooks |

### 3.1. Separation of Duties in Key Management

**Separating material** is insufficient if one runtime role can:

- Unwrap every DEK.
- Create, disable, or delete any KMS key.
- Edit key policies to grant itself decryption.
- Repoint key aliases to another tenant.
- Read all ciphertexts and exercise all wrapping authorities.

Separate **key administration** from **key usage**, production from staging, and protect provisioning/revocation controls with auditing. An operator authorized to adjust configurations should not automatically gain plaintext access to customer data.

### 3.2. Avoid Infinite Granularity

A unique KMS key per **byte or request** skyrockets KMS costs, operational load, and recovery complexity. Reasonable scoping often follows **purpose × tenant/cell × classification × environment**, paired with per-object or per-batch DEKs. Choose granularity based on blast radius, revocation needs, performance, retention, and key catalog complexity.

## 4. Threat Model: Who Reads Data, Who Uses Keys?

A Document SaaS stores files, reports, and webhooks:

```text
User -> API -> Object Storage (ciphertext + metadata)
         |
         +-> KMS/Key Service
         |
         +-> Queue -> Export Worker -> Result Storage
         |
         +-> Audit/Analytics

CI/CD, SRE, Support -> IAM/KMS/Policy Control Plane
```

**Assets:** Ciphertext, in-memory plaintext DEKs, wrapped DEKs, KEKs/secrets, key IDs/versions/AAD, KMS `Decrypt/Sign` permissions, key policies, logs, and backups.

| Adversary or Failure | Initial Capability | Risk | Invariant to Uphold |
|---|---|---|---|
| User A swaps resource ID | Holds A's token, calls API | Decrypt B's object | Resource AuthZ + binding / least privilege |
| Worker suffers RCE | Holds process credentials and memory | Unwrap all tenants; forge tokens | Scoped workload role, isolation, purpose separation |
| Holder of storage snapshot | Reads ciphertext and wrapped DEKs | Recover plaintext if key leaks | AEAD, key secrecy, KMS controls |
| Over-privileged IAM admin | Alters key policies/grants | Self-grants decryption | SoD, reviews, audits, bounded admin rights |
| Attacker tampers with metadata | Swaps tenant/key ID/AAD/ciphertext | Document swap or cross-decryption | AEAD plus trusted metadata and authorization |
| Botched rotation | Switches version/config | Loses access to legacy data | Catalog, phased rollout, recovery tests |
| Exposed backup | Holds old ciphertext and wrapped keys | Decryption if legacy key compromised | Backup scope, lifecycle, incident response |
| Compromised token issuer | Mints high-privilege credentials | Impersonates callers to KMS | Trust boundaries, IAM, audits, revocation |

**Key point:** A KMS may guard key material securely, yet a **legitimate process holding `Decrypt`** can be abused as a *decryption oracle* if object authorization or KMS call preconditions fail. Constrain **who uses keys, for which data/context, for which tasks, and where plaintext exists**.

## 5. Separation by Usage Purpose

| Purpose | Key / Mechanism | Authorized Principal | Must Never Share With |
|---|---|---|---|
| `document.data.encrypt` | DEK / AEAD | Document encryption layer | JWT signer / webhook handler |
| `document.dek.wrap` | KEK / KMS | Authorized document service | Public consumers or out-of-scope services |
| `report.export.encrypt` | Scoped DEK / result key | Export worker / output service | Admin session token signer |
| `backup.archive.encrypt` | Policy-governed backup/DR key | Controlled backup/restore service | User-facing applications |
| `token.sign` | Private signing key | Auth / token issuer | Report workers / tenant APIs |
| `token.verify` | Public verification key | Resource servers matching issuer/audience | Permission to call `Sign` |
| `webhook.mac.partner-X` | Partner/purpose-scoped HMAC key | Matching sender / verifier | Other tenants or KMS data decrypt |
| `audit.integrity` | MAC / signing key if used | Authorized audit producer/sink | Runtimes permitted to alter logs |
| `service.transport` | TLS/mTLS private key | Authorized workload/agent | Document encryption or JWT signing |

### 5.1. Signing Is Not Encryption

Digital signatures verify provenance and integrity under a key model; standard signed JWTs keep no secrets merely by being signed. Avoid placing sensitive PII in tokens unnecessarily, and never reuse signing private keys as encryption keys just because both are cryptographic.

### 5.2. HMAC Does Not Replace Password Hashing

HMAC uses a secret key to authenticate messages; password verifiers require dedicated password KDFs with salts and appropriate work factors. Avoid reusing one secret across webhook HMACs, password verifiers, and encryption.

### 5.3. Purpose Must Be Enforced by Policy, Not Just Naming

```text
KeyRecord:
  key_id: kms://prod/cell-1/tenant-A/document-wrap/v7
  purpose: document.dek.wrap
  tenant_scope: tenant-A
  environment: production
  allowed_operations: GenerateDataKey / Decrypt / ReEncrypt
  status: ACTIVE
  owner: platform-key-management
```

This is a logical model, not standard KMS syntax. A key ID containing `tenant-A` **does not enforce isolation** if the runtime role can invoke every key. Usage contracts must be enforced by KMS/IAM or a trusted service PEP.

## 6. Separation by Tenant, Environment, and Trust Domain

- **Per environment:** Production and staging separate key material and policies.
- **Per purpose:** Data encryption, backups, token signing, and webhook MACs remain isolated.
- **Per tenant/cell:** An incident in A does not grant decryption of B if key mappings/IAM hold.
- **Per dataset/classification:** Higher-sensitivity records carry tighter keys or policies.
- **Per object/DEK:** Each object or batch uses a distinct DEK under a scoped KEK.
- **Per workload:** Runtimes invoke only required keys and hold no key-administrator rights.

| Approach | Benefits | Costs / Tradeoffs |
|---|---|---|
| Single platform-wide KEK | Fewest keys and policies | Huge blast radius; hard to isolate tenant lifecycles/rotations |
| Purpose/environment KEK | Curbs cross-purpose reuse | Tenants still share key domain |
| Cell-scoped KEK | Balances blast radius and key count | Mapping and migration management |
| Per-tenant KEK | Clean per-tenant lifecycle and revocation | Quotas, cost, IAM complexity |
| Dedicated KEK for special datasets | Isolates high-classification data | Complex key catalog and recovery |
| Per-object DEK under KEK | Bounds single-DEK exposure; supports envelope encryption | Wrapped-key metadata, caches, migration |

There is no rule that "per-tenant KEK is always best." Where cryptographic tenant isolation is claimed, prove that **material, usage permissions, and control-plane scopes** are all separated. Distinct keys sharing one runtime role able to decrypt all tenants may fail to contain a process compromise.

### 6.1. Production and Staging

QA workers must never invoke production KMS. Copying production ciphertext into staging does not grant staging decryption rights; for test data, use masking/sanitization or authorized policy-governed transforms.

### 6.2. `tenantId` in Ciphertext Metadata Is Not Authorization

If a client swaps `tenantId=B` and the service blindly uses it to pick KEK B, the service becomes a *confused deputy*. Key selection must rely on **authoritative tenant/resource metadata** and principal/action policies, never client-supplied object prefixes alone.

## 7. Key Derivation and Domain Separation via KDF

A system may need multiple **purpose-separated keys** from one protected root secret. Standardized *Key Derivation Functions (KDFs)*—such as HKDF under proper usage conditions—can derive keys using unambiguous context labels.

```text
Root secret (held in a strictly restricted zone)
    |
    +-- HKDF(info = "app-X / documents / tenant-A / v1")
    |       -> K_doc_A
    |
    +-- HKDF(info = "app-X / webhook-MAC / partner-B / v1")
            -> K_webhook_B
```

This achieves **domain separation under a shared secret**, not complete isolation if the root leaks. Root compromise still affects all derived subkeys; IAM/KMS/HSM separation and tight root access controls remain essential.

### 7.1. Sound Design Conditions

- Use a **standardized KDF** from a maintained cryptographic library; never invent concatenated-hash formulas.
- Root secrets require high entropy and strong protection; HKDF never replaces password-guessing-resistant KDFs.
- `info` labels must unambiguously capture application, purpose, tenant/cell, version, and role using canonical encoding.
- Understand **salt** vs. **info** per KDF spec; never assume "salt is a second secret" unless specified by the design.
- Never distribute root secrets to workloads needing only child keys; prefer KMS/HSM or scoped derivation services.
- Define lifecycles for both child keys and roots; if a root rotates, track which legacy records depend on which root.

### 7.2. Homemade Derivation Anti-patterns

```text
// Do not treat either formula as reliable key separation:
keyA = SHA256(password)
keyB = SHA256(rootSecret + callerSuppliedTenantId)
```

Fast-hashing a password fails password-hashing goals; `callerSuppliedTenantId` must never act as authoritative key selection. Security depends not just on output length, but on **provenance, usage domain, unpredictability, versioning, and key-issuance authority**.

### 7.3. Independent Keys vs. Derived Keys

| Creation Method | Useful When | Review Items |
|---|---|---|
| Independent CSPRNG keys | Clear per-key lifecycle/isolation needed | Storage, backup, and per-key administration |
| KMS generates random DEK, wrapped by KEK | Large objects, many records, envelope encryption | Plaintext DEK handling, wrapped DEKs, KMS permissions |
| HKDF from protected root | Protocols defining explicit domain separation | Root compromise, context collisions, derivation controls |
| Password-based KDF | Forced to derive keys from low-entropy human secrets | Password strength, cost parameters, salts, recovery |

Having KMS generate DEKs for AEAD often keeps root keys out of application memory altogether. Avoid adopting HKDF merely for "clean-looking subkeys" when your KMS already manages independent keys cleanly.

## 8. Envelope Encryption: Separating Data Encryption from Key Wrapping

For large files, calling a KMS to encrypt raw payloads directly rarely fits API limits or latency budgets. **Envelope encryption** typically:

1. Generates a **random DEK** to encrypt data using an approved AEAD algorithm.
2. Uses a **KEK** managed in KMS/HSM to wrap/encrypt the DEK.
3. Stores **data ciphertext**, **wrapped DEK**, **key reference/version**, and required metadata.
4. On read, authenticates and authorizes principal/action/resource first, and only then unwraps the DEK, decrypts, and verifies the authentication tag.

```mermaid
flowchart TD
    IN["Document plaintext"] --> AEAD["AEAD Encrypt with DEK"]
    KMS["KMS/HSM KEK tenant/purpose scoped"] -->|"Generate/wrap DEK"| WRAP["Wrapped DEK"]
    KMS -->|"Provides plaintext DEK via authorized API"| AEAD
    AEAD --> C["Encrypted document + nonce + tag"]
    C --> STORE[("Object Storage: ciphertext")]
    WRAP --> STORE
    META["Key ID/version + trusted AAD schema"] --> STORE
    READ["Authorized read request"] --> PEP["PEP by principal/action/resource"]
    PEP -->|"ALLOW"| UNWRAP["KMS unwrap with right key/context"]
    STORE --> UNWRAP
    UNWRAP --> DECRYPT["AEAD decrypt + verify tag"]
    STORE --> DECRYPT
    DECRYPT --> OUT["Scoped plaintext response"]
```

This diagram is logical; `GenerateDataKey` may return both plaintext and wrapped DEKs into application memory under granted rights, whereas some HSM/crypto services never export DEKs. **Your threat model must define where plaintext DEKs may exist.**

### 8.1. Suggested Record Structure

```json
{
  "format_version": 2,
  "object_id": "doc-A-17",
  "tenant_id": "tenant-A",
  "purpose": "document.content",
  "algorithm": "AES-256-GCM",
  "kek_ref": "tenant-A/document-kek/v7",
  "wrapped_dek": "<binary-encoded-data>",
  "nonce": "<binary-encoded-data>",
  "ciphertext": "<binary-encoded-data>",
  "tag": "<binary-encoded-data>",
  "aad_schema_version": 1
}
```

This is an **illustrative schema**, not an interoperable cryptographic specification. Never accept `algorithm`, `kek_ref`, or `tenant_id` from attacker-crafted objects without provenance checks, allowlists, and policy validation. Metadata included in AAD/integrity checks must stay consistent across encryption and decryption.

### 8.2. Wrapping Rights Differ from Read-All Rights

A service allowed to call `GenerateDataKey/Wrap` for new objects does not automatically need `Unwrap/Decrypt` across all objects. Where supported, separate roles:

- `document-writer`: Creates ciphertexts or new keys within tenant/cell scope.
- `document-reader`: Unwraps only after the API PEP verifies object permissions.
- `rotation-worker`: Rewraps strictly along an approved object list and version plan.
- `backup-restorer`: Uses backup keys strictly under controlled recovery workflows.
- `key-admin`: Manages policies/rotations without routine plaintext visibility.

**Logical role names create no real boundary** if all roles share a single broad principal/KMS credential. Verify effective IAM/key policies and where applications hold `Decrypt`.

### 8.3. Wrapped DEKs Are Not Plaintext Secrets, Yet Still Need Integrity Protection

Wrapped DEKs may sit alongside ciphertexts in envelope encryption, yet callers must never swap in another DEK or tamper with key/tenant mapping metadata. Enforce integrity, context binding, resource association, and version checks to block **key substitution**, mix-and-match attacks, and cross-tenant confused deputies.

## 9. AEAD, Nonces, Tags, and Associated Data (AAD)

Encryption key rotation cannot rescue improper algorithms or mode-violating nonce reuse. AEAD modes like AES-GCM or ChaCha20-Poly1305 protect confidentiality and integrity only when **keys, nonces, AAD, and APIs are used properly**.

### 9.1. Nonce Rules

**Nonces usually do not need to be secret**, yet many AEAD modes strictly forbid **reusing a nonce with the same key**. Nonce reuse under AES-GCM can catastrophically destroy confidentiality and integrity; never treat a nonce as a casual timestamp or repeatable prefix.

```text
Ciphertext = AEAD_Encrypt(
  key   = DEK,
  nonce = nonce_unique_for_this_key,
  aad   = canonical_context,
  data  = plaintext
)
```

Choosing random nonces vs. counters/sequences must account for **algorithm limits, ciphertexts per key, distributed writers, and crash/retry behavior**. AES-GCM typically uses 96-bit unique nonces; random nonces carry collision probabilities rising with volume, while counters require distributed coordination and crash recovery. Never claim "a UUID is always a safe nonce for every mode."

Some AEAD schemes offer stronger **nonce-misuse resistance** under specific conditions, yet still have limits and do not excuse sloppy nonce management. Select modes based on your threat model and approved libraries.

### 9.2. AAD Binds Ciphertext to Asset and Context

**Associated Authenticated Data (AAD)** is authenticated alongside ciphertext, though AAD itself may be plaintext. For a document, AAD might include:

```text
aad = canonical_encode({
  application: "document-service",
  purpose: "document.content",
  tenant_id: resource.owningTenantId,
  document_id: resource.id,
  format_version: 2
})
```

During decryption, the service reconstructs AAD **from trusted metadata** and verified policies. If ciphertext is swapped from document B to A across differing contexts, the AEAD tag check fails when AAD truly differs. Yet **AAD is not user authorization**: a process authorized to decrypt can still read document B if it constructs B's AAD without proper access checks.

### 9.3. KMS Encryption Context

Some KMS providers offer `encryption context`, functioning like AAD for key operations. It can bind wrapped DEKs to `tenant_id`, `object_id`, `purpose`, or data class under policy. In many APIs, encryption context **is not secret** and appears in audit logs; never place tokens, passwords, or unneeded PII inside it.

Key policies/IAM can enforce context conditions depending on the provider; however, if a runtime role lets callers pass arbitrary `tenant_id` and holds permission across all tenants, caller-supplied context **creates no isolation boundary**. The PEP must resolve authoritative principal/resource metadata before calling KMS.

### 9.4. Never Alter AAD During Rotation While Forgetting Legacy Data

If AAD embeds `format_version`, `tenant_id`, and `document_id`, tenant transfers or schema upgrades must define **explicit semantic migrations**. You cannot decrypt legacy ciphertext with an arbitrary new AAD. Retain trusted old AAD schemas/versions to decrypt and re-encrypt whenever context bindings change.

## 10. Key Catalog and Metadata: Knowing Which Key Protects Which Data

Never assume a single `CURRENT_KEY` can decrypt ten years of historical ciphertexts. Every ciphertext or record needs sufficient metadata **to select the exact approved key version and algorithm**, independent of mutable active aliases.

| Metadata | Purpose | Security Requirement |
|---|---|---|
| Data format version | Select decoder/schema | Allowlist supported versions; validate lengths/types |
| Algorithm identifier | Select decryption mode | Reject weak or unapproved modes from attackers |
| Key ID / version | Locate wrapping key | Trusted namespace; principal/resource policy checks |
| Wrapped DEK | Unwrap matching data key | Integrity, scope, context binding |
| Nonce / IV | Decryption parameter | Validate length/uniqueness assumptions per mode |
| Authentication tag | Verify integrity/authenticity | Always verify before exposing plaintext |
| AAD schema / version | Reconstruct exact associated data | Canonical encoding from authoritative attributes |
| Resource / tenant reference | Bind ciphertext to business object | Never derive permissions from client-supplied metadata |
| Creation / rotation state | Support migration, auditing, retries | Never treat as `ALLOW` if attacker-tampered |

### 10.1. Key Alias vs. Key Version

```text
Alias: document-tenant-A/active
  at T0 -> KEK v7
  at T1 -> KEK v8

Object X was wrapped under v7 at T0.
Object Y was wrapped under v8 at T1.
```

If a reader resolves the active alias `v8` to unwrap both X and Y without multi-version handling, X breaks. Store metadata or KMS blobs identifying **the exact key material/version used**, retaining decrypt-only permissions on `v7` until migration and retention finish.

Some KMS platforms manage versions inside one logical key and auto-select material from the ciphertext blob; others use distinct key IDs/resources. Never assume aliases, IDs, and versions share identical semantics across providers.

### 10.2. Prevent Key ID Injection

If a request supplies `kek_ref=tenant-B/root-key` and the application passes it to KMS, a privileged service can be abused. Readers must verify resource/tenant ownership, allowlist key namespaces, validate formats, and enforce policies; never let clients dictate arbitrary KMS paths.

## 11. Purpose-Aligned Key Lifecycle Model

A typical lifecycle:

```mermaid
stateDiagram-v2
    [*] --> PLANNED: Policy/owner/usage defined
    PLANNED --> GENERATED: Generate by approved authority
    GENERATED --> ACTIVE: Activate for new writes/signs
    ACTIVE --> READ_ONLY: Stop new encrypt/sign, allow approved decrypt/verify
    READ_ONLY --> RETIRED: No remaining required usage
    RETIRED --> DISABLED: Block key operations
    DISABLED --> DESTROYED: Approved destruction after evidence/retention
    DESTROYED --> [*]
    ACTIVE --> COMPROMISED: Incident suspected
    READ_ONLY --> COMPROMISED: Incident suspected
    COMPROMISED --> DISABLED: Emergency containment per policy
```

**This is a logical model.** Many KMS providers lack a native physical "decrypt-only" state and instead achieve it through IAM/grants, key aliases, or application enforcement. Never mark a key `READ_ONLY` in a DB while applications keep encrypting/signing with cached credentials.

### 11.1. Different Rotation Semantics

| Key Type | During Version Transition | When Old Key Must Remain Retained |
|---|---|---|
| Data-encrypting DEK | New writes use new DEK; old ciphertexts keep old DEK | While data remains readable, unless re-encrypted |
| DEK-wrapping KEK | New wraps use new KEK; old DEKs stay wrapped by old key | While un-rewrapped DEKs exist and old key is required |
| JWT / token signing | New tokens signed with new private key | While verifiers validate unexpired legacy tokens per policy |
| HMAC webhook | New messages use new key/ID version | During bounded overlap while valid legacy messages arrive |
| mTLS private key | New cert/key deployed to services | During controlled connection/rollout overlap |
| Backup encryption | New backups follow new key policy | While valid archives/restores still require old keys |

### 11.2. What Rotation Cannot Do

- It cannot erase plaintext already read by unauthorized parties.
- It cannot revoke copies of ciphertexts and DEKs an attacker already exfiltrated.
- It cannot fix AuthZ bugs letting a service decrypt arbitrary objects.
- It does not automatically re-encrypt data if you only swap aliases or KEKs.
- It does not purge key copies from prior backups, dumps, memory, or logs.

**Rotation must tie into an incident model, never treated as a magic reset erasing compromise impact.**

## 12. Rewrap vs. Re-Encrypt: The Crucial Question in KEK Rotation

Under envelope encryption:

```text
Payload ciphertext = AEAD_Encrypt(DEK_v1, plaintext)
Wrapped DEK        = Wrap(KEK_v7, DEK_v1)
```

When KEK rotates from v7 to v8, at least **two distinct strategies** exist.

### 12.1. Rewrap DEK: Change the Wrapper, Keep Data Ciphertext

```text
Before:
  ciphertext = Encrypt(DEK_1, document)
  wrapped    = Wrap(KEK_7, DEK_1)

After rewrap:
  ciphertext = Encrypt(DEK_1, document)       # unchanged
  wrapped    = Wrap(KEK_8, DEK_1)             # updated
```

A KMS `ReEncrypt` API or equivalent can convert a wrapped key from source KEK to target KEK without exposing plaintext DEK to application memory, **depending on the product and key type**. If the application unwraps and rewraps locally, plaintext DEK enters memory; evaluate process isolation, logging, and memory lifecycle.

**Appropriate when:** Scheduled KEK rotation, reducing reliance on legacy key material, DEKs remain uncompromised, and existing ciphertext needs no algorithm/scope changes.

**Insufficient when:** The DEK itself leaked or attackers hold **plaintext DEKs**—rewrapping under a new KEK does not block decryption using the stolen DEK. Similarly, if `KEK v7` leaked and attackers already captured wrapped DEKs alongside ciphertexts, later rewrapping **cannot invalidate offline copies**.

### 12.2. Re-Encrypt Data: Replace Both DEK and Ciphertext

```text
Before:
  ciphertext_1 = AEAD_Encrypt(DEK_1, plaintext)
  wrapped_1    = Wrap(KEK_7, DEK_1)

After data re-encrypt:
  plaintext    = AEAD_Decrypt(DEK_1, ciphertext_1, old_context)
  ciphertext_2 = AEAD_Encrypt(DEK_2, plaintext, new_context)
  wrapped_2    = Wrap(KEK_8, DEK_2)
```

Re-encryption produces fresh ciphertext, fresh nonce, and a new DEK per policy, and can migrate AAD/metadata schemas. It consumes I/O and CPU, exposes plaintext inside an authorized migration worker, requires concurrency safety while data updates, and must account for copies, indexes, and backups.

### 12.3. Decision Table

| Scenario | Measures to Consider | Rationale |
|---|---|---|
| Scheduled KEK rotation, no compromise | New key for new wraps; rewrap legacy wrapped DEKs if policy requires | Avoids reading/rewriting large payloads |
| DEK compromised | Generate new DEK and re-encrypt data still needing protection | Old key can still decrypt old ciphertexts |
| `KEK v7` suspected compromised; wrapped DEKs may be stolen | Contain, audit accessed data, rewrap/re-encrypt per risk assessment, handle copies | Rewrapping cannot revoke already-exfiltrated material |
| Algorithm/mode or AAD schema upgrade | Re-encrypt under approved format; verify data | Old ciphertexts do not change semantics via alias swaps |
| Tenant offboarding | Revoke access and handle keys/data/backups per retention/deletion | Key deletion risks destroying valid data or missing copies |
| Token signer suspected compromised | Rotate signing key and restrict accepting old signatures | No wrapped DEKs to rewrap |
| HMAC webhook key leaked | Rotate secrets on both ends; bound overlap and enforce anti-replay | Legacy messages and verifiers follow distinct semantics |

**Review question:** Does "rotate key" in this ticket mean **new writes use the new key**, **wrapped DEKs are rewrapped**, **payloads are re-encrypted**, or **legacy capabilities/sessions are rejected**? Never use a vague `ROTATED` status claiming all four occurred.

## 13. Planned Rotation: Dual-Read, Single-Write

A standard migration pattern is **writing new records with the new active key** while **reads continue supporting older key versions** during an approved window—often called *single-write / multi-version read* (or *dual-read* for two versions).

```mermaid
sequenceDiagram
    participant CTRL as Key Admin / Change Control
    participant KMS as KMS/Key Store
    participant API as Document API
    participant DB as Metadata + Ciphertext
    participant MIG as Rotation Worker
    CTRL->>KMS: Provision KEK v8 under approved policy
    CTRL->>API: Publish active key reference v8
    API->>KMS: Generate/wrap DEK for new writes with v8
    API->>DB: Store new ciphertext + wrapped DEK + version
    MIG->>DB: Select old wrapped DEKs (v7)
    MIG->>KMS: Authorized rewrap v7 -> v8
    KMS-->>MIG: New wrapped DEK (protected)
    MIG->>DB: Conditional metadata update old->new
    API->>DB: Read object (v7 or v8 metadata)
    API->>KMS: Authorized unwrap under stored version/context
    CTRL->>DB: Check remaining references, restores, evidence
    CTRL->>KMS: Remove v7 usage after approved retire plan
```

### 13.1. Rollout Phases

1. **Inventory:** Locate all data stores, wrapped DEKs, backups, archives, object versions, jobs, clients, and regions holding legacy keys.
2. **Policy:** Define the new key, purpose, tenant/cell, region, IAM/grants, quotas, and success criteria.
3. **Provision:** Generate/register the new key in the authorized management system with least-privilege policies.
4. **Readiness:** Verify legacy decryption, new encryption/decryption, and safe rollback paths.
5. **Switch writes:** All new writers use the new active key; prevent legacy writers from emitting v7 material indefinitely.
6. **Compatibility reads:** Authorized readers retain scoped decryption rights per stored version.
7. **Migrate:** Rewrap or re-encrypt with idempotency, concurrency guards, and checkpoints.
8. **Verify:** Reconcile object counts, perform risk-based sampling, test restores, and validate integrity/metadata.
9. **Retire:** Stop legacy decrypt/verify once valid demand ceases and all dependencies are resolved.
10. **Disable / destroy:** Execute per policy, approvals, retention schedules, and evidence confirming zero unintended data loss.

### 13.2. Why "Dual-Write Old + New" Demands Caution

Some migrations write **two ciphertexts** during transition, doubling sensitive copies and access paths while risking divergence under concurrent updates. Dual-write is unnecessary when versioned metadata lets readers resolve prior keys. If dual-write is chosen, specify the authoritative source, consistency rules, legacy TTL, and cleanup.

### 13.3. Bound the Coexistence Window

If v7 and v8 both keep write/sign permissions indefinitely, rotation never truly completes. Enforce blocking v7 from **new writes** via real controls; bound legacy decrypt/verify overlap to actual requirements. Under key compromise, overlap may be **unacceptable**—prioritize containment over availability.

## 14. Online Migration: Version Guards, Retries, and Idempotency

Rotation workers can disconnect, restart, or race with users updating documents. Never load v7 metadata, rewrap, and blind-save the whole record—doing so can overwrite concurrent document versions or newer keys committed by another writer.

### 14.1. Illustrative Conditional Update

```sql
-- Update wrapped DEK only while object remains at expected old key/version.
-- Production requires tenant scope, AAD binding, and proper transactions.
UPDATE encrypted_objects
SET wrapped_dek = :new_wrapped_dek,
    kek_ref = :new_kek_ref,
    crypto_metadata_version = crypto_metadata_version + 1
WHERE object_id = :object_id
  AND tenant_id = :authorized_tenant
  AND kek_ref = :expected_old_kek_ref
  AND crypto_metadata_version = :expected_crypto_metadata_version;
```

If `affected_rows=0`, the worker must never force an overwrite; another worker may have migrated it or the object changed. Reload metadata and skip/retry accordingly. Never log sensitive payloads or plaintext DEKs on conflict.

### 14.2. Per-Object Checkpointing, Not Vague Global State

```text
RotationJob:
  job_id: rotate-tenant-A-2026
  source_key: KEK_v7
  destination_key: KEK_v8
  tenant_scope: A
  data_scope: document objects + declared archives
  migration_mode: REWRAP
  policy_approval: change record
  state: DISCOVERING | MIGRATING | VERIFYING | DONE | FAILED
  progress: scanned, attempted, succeeded, skipped, conflict, failed
  audit: actor/workload, key refs, timestamps, reason codes
```

Idempotency matters because objects may be reprocessed. Workflows must detect when an object already resides at the target version and **avoid accidentally re-encrypting identical data with reused nonces or mismatched metadata**.

### 14.3. In-Flight Decryption Jobs

If an export job reading v7 is mid-flight when an admin disables v7, the job may fail. Depending on risk:

- For scheduled rotation, let jobs drain within a controlled read-only window.
- For key compromise, abort jobs or wait for safe re-provisioning rather than "re-enabling the key to hit SLAs."
- For backups/restores, retain keys strictly per approved retention and separate privileges.

Never let retries switch arbitrarily to fallback keys when `Decrypt` returns access denied or integrity failure.

## 15. Rotating Signing Keys, Verification Keys, and Tokens

Signing key rotation has different semantics from envelope encryption. With asymmetric JWT signing, the **private key remains strictly on the issuer**, while resource servers fetch public verification keys per trust policy.

### 15.1. Scheduled Signing-Key Rollover

```text
T0: Issuer signs new tokens with private key K1.
T1: Publish trusted verification key K2 to verifiers (prepublication if appropriate).
T2: Issuer begins signing new tokens with K2; stops signing with K1.
T3: Verifiers continue validating remaining K1 tokens per policy.
T4: Once all valid K1 tokens expire/conditions clear, remove K1 from verify set.
```

Exact sequencing depends on JWKS/key distribution, cache TTLs, max token lifetimes, and rollout speed. Handle unknown `kid` values via **bounded lookups against trusted sources**, never fetching trust anchors from URLs embedded inside untrusted tokens.

### 15.2. Compromised Signing Key: Beyond Already-Issued Tokens

If an attacker obtains private signing key K1, they can mint forged tokens trusted by verifiers **until K1 is purged from trust**. Waiting for issued tokens to expire fails if attackers forge arbitrary `exp` claims when verifiers trust K1 without strict claim/lifetime/issuer bounds.

Containment requires:

- Identifying the signer, key ID, and dependent verifiers.
- Issuing a fresh key from a trusted source and removing the compromised key on an emergency schedule.
- Purging verifier caches, JWKS/discovery endpoints, failovers, and infrequently connected resource servers.
- Enforcing issuer, audience, time, max lifetime, algorithm allowlists, and token revocation as needed.
- Accepting forced session invalidation where necessary to protect the system; never keep a leaked private key active "to avoid logging users out."

### 15.3. Symmetric Signers Need Tighter Privilege Separation

With MAC-based token signing, any party holding the secret to **verify** can typically also **sign** using the same material/algorithm. Distributing one symmetric secret across all verifiers expands blast radius. Where protocol, latency, and trust boundaries allow, asymmetric signing separates **Sign** from **Verify** cleanly.

### 15.4. Never Confuse `kid` with Authority

`kid` is a key-selection hint, not proof a token came from an authoritative key for any issuer or audience. Verifiers must pin allowed algorithms, issuers, key sources, and acceptance policies per purpose. Tampering with `kid` in a header must never cause a verifier to trust keys outside its trust store.

## 16. Rotating HMAC / Webhook Secrets with Third Parties

Webhook MACs typically rely on a shared secret between sender and receiver. Changing secrets often requires **two-sided coordination**, so an unverified "instant rotate" risks dropping deliveries or keeping old secrets alive too long.

### 16.1. Transition Pattern

1. Provision secret S2 from an authorized source inside a secret manager.
2. Share or sync S2 with the verifier over an authenticated administrative channel.
3. Sender begins signing with S2; messages carry a key ID/version or agreed selection hint.
4. Verifier accepts S1 only during a bounded overlap window if risk allows.
5. Monitor valid S1 vs. S2 traffic, retries, backlogs, and delayed deliveries.
6. Stop accepting S1; revoke and audit logs, queues, and partner configs for lingering S1 copies.

**When S1 is suspected compromised**, continuing to accept S1 lets attackers forge webhooks. Apply containment policies and coordinate swiftly with partners; never keep a compromised secret live for availability without explicit risk sign-off.

### 16.2. Valid MACs Still Need Replay Protection

A webhook signature proves integrity and source authenticity **only if the shared secret is uncompromised**, yet signed messages can still be replayed. Combine timestamps, nonces, or message IDs, short acceptance windows, idempotency, and constant-time MAC comparisons via vetted libraries. Key rotation does not replace anti-replay or payload action authorization.

### 16.3. Never Share One HMAC Secret Across All Partners

If Partner B knows the same shared secret used by Partner A, B can forge MACs appearing to come from A. Separate secrets per partner and purpose, validating the true sending partner; consider asymmetric signatures where protocols support them.

## 17. Key Compromise Incidents: Shift Priority from "Smooth" to "Safe"

**Scheduled rotation** and **incident-driven rotation** have different objectives. Scheduled rollovers can keep read-only legacy keys alive for gradual migration. Under suspected compromise, assess **who holds the key, which data attackers copied, and where the key remains active**.

### 17.1. Incident Triage Table

| Exposed Asset | Potential Impact | Actions to Consider |
|---|---|---|
| **Single plaintext DEK** | Decrypt ciphertexts encrypted under that DEK | Scope impact, replace DEK and re-encrypt retained data, audit copies |
| **Tenant-specific KEK** | Unwrap DEKs where attacker holds wrapped blobs and context | Block misuse, rotate/rewrap; consider re-encryption and copy containment |
| **Runtime KMS credentials** | Call `Decrypt/GenerateDataKey` within role rights | Revoke sessions/credentials, tighten policies, audit KMS calls, inspect data reads |
| **Signing private key** | Forge signed tokens/artifacts | Remove key from trust, provision new signer, invalidate tokens/grants as needed |
| **Webhook shared secret** | Forge partner messages | Rotate both ends, block S1, enforce replay defense, audit triggered actions |
| **Private CA / issuer key** | Issue forged identities/certificates across principals | Execute PKI incident response; re-verify full trust chains |
| **Backup key / restore credential** | Decrypt archives or trigger unauthorized restores | Block access, secure key management, audit recovery endpoints |

### 17.2. Response Workflow

```text
1. CONTAIN: block compromised credentials/roles/callers; preserve logs and evidence.
2. IDENTIFY: affected key material/ID/purpose, tenants, datasets, and time window.
3. ASSESS: did attacker obtain ciphertext, wrapped DEKs, plaintext, or KMS rights?
4. REVOKE: disable abused privileges/capabilities without destroying forensic evidence.
5. REPLACE: provision clean keys; switch writers/verifiers per incident policy.
6. MIGRATE: rewrap or re-encrypt based on compromise type and retained data.
7. VERIFY: validate integrity, access, recovery, signed tokens/webhooks, and caches.
8. RETIRE: disable/delete legacy keys per documented decisions and retention.
9. LEARN: close leak vector, shrink blast radius, review IAM and monitoring.
```

**Never rush to delete old keys before understanding recovery dependencies and mandatory retained data**, unless keeping the key poses greater immediate danger and emergency destruction is formally approved. Isolate/disable access first, preserve evidence, and execute destruction through governance.

### 17.3. Why Rewrap Does Not "Erase Tracks"

Suppose an attacker stole `KEK_v7`, wrapped DEKs, and ciphertexts from yesterday's backup. Even if today the system rewraps every DEK under `KEK v8` and disables v7, the attacker **can still decrypt the offline copy they already hold**. Rotation protects current and future operations and limits credential windows; it cannot undo prior exfiltration or decryption.

If a plaintext DEK itself leaked, rewrapping changes nothing. Pick your strategy based on **what was actually compromised**, not a generic "key leak" ticket title.

## 18. KMS/HSM Authorization: Who Can Encrypt, Decrypt, Administer, and Revoke?

A KMS protecting key material securely still fails if a compromised service can **call `Decrypt` on out-of-scope data** due to overly broad policies. Threat models must inspect two planes:

1. **Data plane:** Can callers read ciphertexts/wrapped DEKs and invoke key operations to decrypt?
2. **Control plane:** Can callers create keys, repoint aliases, edit policies, issue grants, disable keys, or schedule deletion?

### 18.1. Role Separation

| Principal | Permissions Potentially Needed | Permissions That Should Not Be Default |
|---|---|---|
| **Document writer** | Generate/wrap DEKs under scoped tenant/purpose key | Unwrap across all tenants, edit KMS policies, delete keys |
| **Document reader service** | Decrypt objects already cleared by app PEP | Sign JWTs, decrypt backups, alter aliases |
| **Export worker** | Use keys/capabilities within authorized job and cell | Pick arbitrary tenants and invoke any key |
| **Rotation worker** | Rewrap/re-encrypt within scoped rotation jobs | Grant perpetual admin access or alter platform-wide key policies |
| **Backup service** | Encrypt archives and run dedicated backup ops | Runtime user-session API keys |
| **Restore operator** | Trigger approved restores into controlled targets | Arbitrary plaintext data browsing without controls |
| **Key administrator** | Create/disable/rotate keys and govern policies per authority | Routine customer-data decryption |
| **Security auditor** | View minimized audit metadata | Read private keys or sign tokens |
| **CI/CD deployer** | Deploy approved artifacts and configs | Self-grant `kms:Decrypt` across production workloads |

Exact syntax varies by KMS/provider, yet you need an **operation × principal × resource × context matrix**. A `resource: *` KMS wildcard can nullify every per-tenant key separation regardless of clean key naming.

### 18.2. Separating Key Administrators from Key Users

Apply separation of duties:

```text
Key Admin:
  create / schedule rotate / manage grants with approvals
  may not decrypt protected customer documents

Document Runtime:
  decrypt within assigned tenant/cell/purpose
  may not modify key policy or create arbitrary grants

Security Auditor:
  inspect key usage audit and change history
  may not call decrypt/sign or disable policy
```

**Practical caveat:** A cloud account owner or super-admin able to edit any IAM policy can still escalate across multiple steps. Identify **highest-privilege principals** in the threat model, add compensating controls (approvals, account isolation, monitoring, hardware/organizational controls), and never claim "admins cannot decrypt" if they can silently grant themselves `Decrypt`.

### 18.3. KMS Encryption Context Must Bind Authoritative Sources

```text
KMS request:
  actor_workload = document-api-prod
  operation = Decrypt
  key = tenant-A/document-wrap
  encryption_context = {
    tenant_id: A,
    purpose: document.content,
    document_id: doc-A-17
  }
```

When context comes from trusted document metadata and policies enforce scope, DEKs cannot easily be abused in wrong contexts. Yet if an attacker controls `document_id` and `tenant_id` while the role can decrypt across all tenants, caller-supplied context **creates no tenant boundary**. **Application AuthZ precedes KMS usage**, while KMS/IAM adds a second defense layer.

### 18.4. Keys in Caches and Memory

A runtime may cache plaintext DEKs to cut KMS latency and calls. This introduces clear risks:

- A DEK may remain usable past policy revocation.
- If cache keys omit tenant/resource/context, Tenant A's DEK could serve Tenant B.
- Process dumps or RCE expose multiple plaintext DEKs simultaneously.
- KEK rotation does not immediately clear DEKs cached in RAM.

Bound plaintext key lifetimes, restrict process access, cap objects per DEK, and implement cache purges per policy. **Never promise instant memory erasure** in runtimes with internal copies, garbage collection, or unverified memory hygiene.

## 19. Backups, Archives, Disaster Recovery, and Multi-Region

Rotations often succeed on "hot" live data yet break on **backups and long-term archives**. A backup may contain v5 ciphertexts, DEKs wrapped under KEK v2, and legacy metadata schemas. Deleting KEK v2 solely because live DBs moved on can render valid backups unrestorable.

### 19.1. Inventories Must Include All Copies

| Data Area | Key Dependencies | Rotation Hazards |
|---|---|---|
| Primary object storage | Active DEK/KEK and current metadata | Readers/writers out of sync on versions |
| Database backups / snapshots | Keys, encrypted columns, storage-level keys | Restores require legacy keys |
| Object version history | Pre-overwrite ciphertexts | Old key versions remain outside current index |
| Audit archives | Integrity keys or encrypted fields | Integrity verification and retention |
| Search indexes / analytics | Encryption at rest and field ciphertexts | Derived data needs re-indexing/re-encryption |
| Export files / download caches | Result-specific DEKs/KEKs or storage policies | Issued links and files still exist |
| Replication / multi-region | Local keys or replicated key policies | Divergent key material/IDs, lag, consistency |
| Offline disaster recovery | Key escrow / restore procedures per policy | Losing keys destroys recovery despite intact copies |
| Legacy data formats | Old algorithms, AAD schemas, key IDs | Unmaintained decoders or migration paths |

### 19.2. KMS Key Replication Is Not Automatically Safe

Multi-region setups may use independent regional keys or provider multi-region keys. **Identical key names do not guarantee identical material**, and **identical material does not guarantee identical IAM/revocation policies**. Verify:

- Which regions are permitted to store plaintext, ciphertext, and wrapped DEKs?
- Do data-residency rules and operational permissions cover key replicas?
- What is key version/replication lag, and how do clients pick keys during failover?
- If a source key is compromised, which regions and backups are affected?
- When revoked in one region, do other regions still accept the legacy key?

### 19.3. Rehearse Restores with Proper Permissions

A backup marked `SUCCESS` does not prove it can be **decrypted and restored for business use**. Periodically rehearse restores in isolated environments using real identities, permissions, and key references against policy-aligned data:

```text
Backup v-old -> Restore:
  verify metadata, wrapped DEK and key version
  obtain approved restore capability
  verify AEAD tags / integrity
  restore selected data without broad data exposure
  apply current tenant/user permissions where required
  avoid reactivating revoked principal or public bucket settings
```

Restoring ciphertext can resurrect **stale ACLs/permissions**; restore workflows must reconcile current policies rather than stopping at "decryption succeeded."

### 19.4. Key Escrow and Recovery

Some systems require retaining key material or recovery capabilities for legal/DR needs. This creates a **sensitive access path** requiring approvals, dual control where appropriate, monitoring, secret protection, and periodic audits. Never build an "emergency key backup" by dumping plaintext KEKs into a file readable by every SRE.

## 20. Cryptographic Erasure (Crypto-Shredding): Capabilities and Limits

When a dataset is encrypted with an independent key, **irreversibly destroying the required key** can make remaining ciphertexts undecryptable under the threat model. Often called *cryptographic erasure* or *crypto-shredding*, it supports lifecycle goals when copies are widely dispersed.

Yet running `DisableKey` or `ScheduleDeletion` **is not by itself proof that data vanished everywhere**.

### 20.1. Conditions to Evaluate

1. Data is encrypted with a sufficiently strong mechanism and high-entropy keys.
2. No plaintext copies remain in caches, logs, exports, endpoints, analytics, or other backups.
3. No recoverable key material, DEKs, or wrapping capabilities survive in escrow, replicas, snapshots, memory, or old key versions.
4. The key covers strictly the dataset/tenant slated for deletion; never destroy a shared key needed by retained data.
5. Destruction is **approved**, audited, and backed by evidence confirming the key is no longer in use.
6. Retention requirements, legal holds, and actual data-deletion policies are evaluated.

### 20.2. Case: Shared KEK with Per-Object DEKs

If documents A and B use separate DEKs both wrapped by a shared KEK, destroying the shared KEK **breaks B too**. Deleting only A requires inspecting A's DEKs, DEK copies, wrapped DEKs, KEK usage, and any plaintext/ciphertext copies. Per-tenant keys simplify scoping, yet still fail if plaintext backups or exported keys exist.

### 20.3. Disable vs. Destroy

**Disable** typically blocks key operations temporarily per policy; material remains managed and re-enableable by authorized admins. **Destroy** targets irreversible removal within the system, usually guarded by waiting periods and safeguards against accidental deletion. Exact behavior depends on KMS/HSM implementation, backups, and organizational policy.

Never claim crypto-erasure unless you can prove **all recoverable key copies and out-of-scope data copies have been addressed**.

## 21. Fail Secure: KMS, Key ID, and Integrity Errors Must Never Expose Plaintext or Bypass Controls

In practice, decryption paths encounter failures:

| Scenario | Anti-pattern | Secure Behavior |
|---|---|---|
| KMS timeout | Fall back to broad hardcoded key | Bounded wait/retry or reject protected action |
| `AccessDenied` from KMS | Auto-escalate to platform-admin role | Never self-escalate; fix IAM via change control |
| Unknown Key ID | Brute-force every key in vault to find a match | Reject/investigate metadata; allowlist namespaces/formats |
| Key disabled | Temporarily re-enable old key in code on error | Follow key-owner/incident workflow; never bypass |
| AEAD tag mismatch | Return "best effort" plaintext | Return no plaintext; flag integrity failure |
| Wrong-tenant AAD | Use client-supplied AAD to force decryption | Use trusted resource metadata; reject mismatches |
| Legacy key format | Fall back to weak default cipher/algorithm | Use approved migration path; never auto-downgrade |
| Plaintext DEK cache miss | Read wrapped DEK and unwrap out of scope | Unwrap only under authorized principal/key context |
| KMS quota / rate limit | Switch new writes to "unencrypted" mode | Apply backpressure, queuing, fail-safe policy |
| Rotation v7/v8 skew | Write new ciphertext with v7 metadata | Enforce atomic metadata/version and designed rollback |
| Backup key unavailable | Skip archive encryption to meet SLA | Never emit unapproved plaintext; fail backup with alerts |
| Key material import error | Accept unverified material | Reject activation; verify provenance and integrity |
| Mandatory audit fails | Proceed with key deletion untracked | Require durable logging or abort operation |
| Wrong-tenant client | Allow decrypt because cell key is shared | Enforce action/resource PEP and scoped KMS usage |

### 21.1. Fail Secure Differs from Fail Silent

Critical KMS/integrity errors should log **sanitized reason codes, key references, job/resource references, and correlation IDs**—never plaintext, raw DEKs, KEKs, tokens, or full key material. Alert on unexpected key mismatches, rotation drift, or spikes in `Decrypt` denials.

### 21.2. Never Use Decryption Success as the Sole AuthZ Check

If an API checks only whether an object decrypts under a key, a process authorized to use Tenant B's key can still serve B's data to User A. **Decryption capability is a technical privilege**, not principal/action/resource authorization.

### 21.3. Handling Errors on Compromised Keys

Never reuse a suspected compromised key "to restore availability" via a hidden fallback. Emergency procedures must weigh availability vs. confidentiality with authorized owners/approvers. Under high risk, halt specific operations, keep ciphertext intact, and execute controlled migrations rather than opening plaintext access.

## 22. Case Study: Key Architecture for a Multi-Tenant Document SaaS

A platform features:

- Tenants A, B, and C sharing an application cluster.
- Documents with varying classifications; reports exported by background workers.
- User tokens on the API; distinct workload identities for workers.
- Metadata DB, object storage holding ciphertext, KMS protecting KEKs.
- Controlled cross-tenant document sharing with partners.
- Support and SRE operating the platform without default access to customer contents.

### 22.1. Flawed Initial Architecture

```text
All services:
  MASTER_SECRET from the same environment variable

API:
  Encrypt/Decrypt all tenants using MASTER_SECRET
Worker:
  Reads any object, holds MASTER_SECRET for exports
Token Service:
  Signs tokens using MASTER_SECRET
Backup:
  Also encrypts under MASTER_SECRET
Support:
  isEmployee=true -> exports any tenant's documents
```

If a worker is compromised, attackers obtain material used for data encryption, auth tokens, and backups. Sudden secret rotation breaks legacy reads. Even `if principal.tenantId == request.tenantId` fails against BOLA if the request self-asserts tenant.

### 22.2. Proposed Design

```mermaid
flowchart TD
    U["User/partner"] --> API["Document API: AuthN + object AuthZ"]
    API --> META[("Metadata DB: trusted tenant/owner/version")]
    API --> PEP["Permission evaluator"]
    PEP --> IAM["Scoped KMS usage authority"]
    IAM --> KMS["KMS/HSM: KEK per tenant/cell + purpose"]
    API --> AEAD["AEAD data encryption/decryption with DEK"]
    AEAD --> OBJ[("Private object ciphertext + wrapped DEK")]
    API --> Q["Queue: bounded export job"]
    Q --> W["Export worker: separate workload identity/PEP"]
    W --> IAM
    W --> OBJ
    SIGN["Auth Issuer: separate signing private key"] --> API
    BACK["Backup/DR: distinct keys & restore authority"] --> OBJ
    ADMIN["Key admin: policy + rotation job approval"] -. "No routine document plaintext" .-> KMS
```

**Critical boundaries:** User/partner authorization remains enforced by the object-owning service. KMS operates strictly with tenant/purpose-scoped keys and roles. Workers validate jobs rather than letting callers pass `tenant=B` to unwrap Tenant B DEKs. Signing keys remain isolated inside the issuer, never inside report workers.

### 22.3. Illustrative Document Record and Binding

```text
Document:
  id: doc-A-17
  owning_tenant: tenant-A
  classification: confidential
  content_version: 13
  crypto_version: 4
  ciphertext_object: private://cell-1/doc-A-17/v13
  kek_ref: kms://prod/cell-1/tenant-A/documents/v8
  wrapped_dek_ref: encrypted-object-metadata
  aad_schema: document-content-v2
```

To read `doc-A-17`:

1. Verify user/workload credentials against issuer, audience, and principal.
2. Load **trusted document metadata from DB**, ignoring request-supplied owner/tenant.
3. Evaluate `document.read` across principal, object, ACL, classification, state, and share grants.
4. On `VALID_ALLOW`, invoke KMS policy to unwrap the DEK under the object's **tenant/purpose/context**.
5. Verify the AEAD tag using AAD built from trusted metadata, returning only the minimal projection.
6. Never log plaintext, tokens, or raw DEKs/KEKs; emit scoped action/key-usage audits.

### 22.4. Key and Privilege Matrix

| Principal | Key / Purpose | Granted Operations | Prohibited Operations |
|---|---|---|---|
| Document API cell A | Cell/tenant-scoped Document KEK | Create/unwrap for AuthZ-approved objects | Sign tokens or restore backups |
| Export Worker cell-1 | Job/cell-scoped Document KEK | Decrypt verified objects/jobs only | Decrypt all of cell B or alter policies |
| Auth issuer | Token signing key | Sign tokens for valid issuer/scope | Decrypt document DEKs/KEKs |
| Partner-X webhook sender | Partner-X HMAC key | Sign/verify partner-X messages per protocol | Partner-Y MACs |
| Backup system | Archive key & storage role | Encrypt backups for assigned datasets | Auth token signing and document API grants |
| Restore operator | Restore key in approved session | Restore needed data to isolated target | Default plaintext export across all tenants |
| Key administrator | Scoped KEK lifecycle/policy | Create/rotate/disable under approval | Routine document plaintext reads |
| Tenant admin A | Product-level key lifecycle requests, if offered | Request Tenant A rotation per policy | Directly extract KEK material or access B's keys |

Not every product lets tenant admins invoke KMS directly. A stronger design routes **tenant admin requests** through a PEP-enforced control plane while dedicated principals execute KMS operations via workflow.

### 22.5. Rotation Scenario v7 → v8

```text
T0: Legacy objects wrapped under KEK A/v7; writers active on v7.
T1: Key admin creates/activates A/v8; verifies permissions and recovery.
T2: Writers switch to v8; v7 loses new wrap/encrypt permissions.
T3: Rotation worker rewraps DEKs under v8 with canonical context.
T4: Readers accept v7 or v8 metadata during approved overlap.
T5: Audit progress; locate remaining v7 objects in archives/backups.
T6: Rehearse restores for retained data from relevant snapshots.
T7: v7 retired/disabled per retention, policy, and approvals.
```

If `v7` is **suspected compromised**, reorder priorities: revoke abused rights, isolate workloads, seal suspect paths, and consider re-encrypting payloads. Never cite routine schedules to keep a compromised `Decrypt` key live indefinitely.

### 22.6. Cross-Tenant Sharing

If Bob in Tenant B is granted read access to document `A17`, the system **never** hands Tenant A's KEK to Bob or Tenant B. Document API validates the explicit share grant, decrypts inside an authorized service, and serves data over a protected channel. E2EE or BYOK recipient-key-sharing models differ and require dedicated protocols and distribution rights.

Never clone data for B by changing `tenant_id` on existing ciphertext and arbitrarily swapping AAD. Ownership transfers and copies require explicit policies, encryption contexts, key scopes, re-encryption, and retention.

## 23. Observing Key Usage Without Exposing Keys

A rotation plan is blind unless it answers:

- How many objects remain wrapped under v7?
- Are any writers still producing ciphertexts or tokens under old keys?
- Are unexpected `Decrypt` KMS calls being denied?
- Which regions or backups lack v8?
- Has any workload begun invoking `Decrypt` outside its purpose/tenant?
- Before disabling an old key, do any workloads or restore paths still rely on it?

### 23.1. Telemetry Signals

| Metric / Event | Meaning | Action on Anomaly |
|---|---|---|
| `new_encrypts_by_key_version` | Verifies writers use active key | If v7 persists, hunt legacy writers or config drift |
| `objects_by_wrapping_key` | Migration backlog | Execute controlled rewrap/re-encryption |
| `kms_decrypt_denied` | Bad permissions or out-of-scope access | Investigate principal, key/context, and caller |
| `integrity_verification_failed` | AAD/tag/ciphertext mismatch | Quarantine object; investigate corruption or tampering |
| `rotation_conflicts` | Contention between writers and migration | Inspect OCC, retries, consistency |
| `backup_restore_success` | Recoverability under proper permissions | If failing, block retirement of dependent keys |
| `signatures_by_kid` | Tracks legacy signer/verifier key usage | Remove K1 once policy allows |
| `key_policy_changes` | Control-plane privilege shifts | Alert, change review, drift detection |
| `key_age/expiry/deletion_scheduled` | Lifecycle tracking | Alert before data availability impacts occur |
| `unexpected_key_region_use` | Locality/scope violation detection | Investigate failover, IAM, or credential compromise |

Not all providers expose every metric natively; combine application metadata, KMS audits, and rotation-job metrics. Avoid scanning full sensitive datasets for dashboards when trusted key catalogs and metadata exist.

### 23.2. Minimal Audit Record

```json
{
  "event": "crypto.key_rewrap_completed",
  "operation_id": "rotation-A-2026-42",
  "workload_principal": "rotation-worker-cell-1",
  "tenant_reference": "tenant-A",
  "source_kek_ref": "document-kek-v7",
  "destination_kek_ref": "document-kek-v8",
  "object_reference": "doc-A-17",
  "outcome": "committed",
  "approval_reference": "change-482"
}
```

Never log **raw private keys, root secrets, plaintext DEKs, full ciphertexts, session credentials, or object plaintext**. Even key IDs and tenant/object references can be sensitive; minimize details and bound read permissions and retention.

### 23.3. Key Usage Audits Do Not Replace Authorization

A successful KMS `Decrypt` audit confirms only that KMS permitted the operation under key policy and context; it never proves the end user was authorized to read the document. Correlate correlation IDs/operation IDs, resource policy decisions, and data-access audits. Auditors must not hold decryption rights over the contents they audit unless explicitly granted via governance.

## 24. Architecture Review: Key Boundaries and Tough Questions

Reviews must begin from **assets, adversaries, and plaintext/key touchpoints**, not "did we turn on KMS?":

1. **Diagram data flows:** Objects, metadata, ciphertexts, wrapped DEKs, key services, queues, backups, exports, and restores.
2. **Inventory key purposes:** Data encryption, DEK wrapping, token signing, webhook MACs, TLS keys, backups, and audits.
3. **Mark trust domains:** Tenants, cells, environments, regions, classifications, and services authorized to read/write/unwrap.
4. **Assign owners and key catalogs:** Key IDs, aliases, material/versions, statuses, retention, and issuance sources.
5. **Audit IAM:** Who can call `GenerateDataKey`, `Encrypt/Decrypt`, `Sign/Verify`, update policies, issue grants, or disable/delete?
6. **Map plaintext boundaries:** Where do plaintext DEKs live, for how long; who can read process memory and backups?
7. **Specify AAD and crypto formats:** Context bindings, nonce uniqueness, tag verification, algorithm allowlists, and decoders.
8. **Verify pre-key AuthZ:** Where do principal/action/resource/tenant/owner come from; can key IDs be injected?
9. **Describe concrete rotation:** Rewrap or re-encrypt? Which key handles new writes? Which versions can readers use? When do old keys retire?
10. **Account for concurrency and replay:** Conditional metadata updates, idempotent migrations, checkpoints, and scoped retries.
11. **Inspect data longevity:** Archives, object versions, replication, backups, key escrow, retention, and crypto-erasure.
12. **Simulate compromises:** Exposed DEK, exposed KEK, exposed KMS role, exposed signer key; how does containment differ?
13. **Test failures and recovery:** KMS timeouts, wrong AAD, disabled keys, old restores, policy/alias drift.
14. **Document ADR:** Chosen architecture, costs, residual risks, owners, and deployment evidence.

### 24.1. Boundary-by-Boundary Architecture Matrix

| Boundary | Verification Target | Risk If Wrong | Evidence |
|---|---|---|---|
| User → API | User AuthN, resource AuthZ, trusted tenant | API picks another tenant's key for user | Cross-tenant negative tests |
| API → KMS | Workload identity and purpose-scoped key policy | Platform-wide decryption oracle | KMS usage audits / effective IAM permissions |
| KMS → application memory | Plaintext DEK lifecycle | RCE/dump exposes many DEKs | Role isolation / cache / TTL tests |
| Application → storage | AEAD tag/nonce/AAD + metadata version | Tampering, key substitution, cross-object swap | Integrity / metadata mismatch tests |
| API → Queue → Worker | Valid job authority and scope | Worker decrypts wrong-tenant data | Replay/expired/forged job tests |
| Rotation worker → metadata | Conditional updates, idempotency | Lost wrapped DEKs, stale overwrites | Concurrent migration tests |
| Key admin → KMS policy | SoD, approvals, audits, and IAM | Admin self-grants decrypt or deletes keys | Privilege-abuse simulations |
| CI/CD → Runtime | Env/role/key separation | Staging decrypts production | Cross-environment IAM tests |
| Backup/DR → KMS | Old keys retained per policy; narrow restore roles | Unrestorable data or exposed archives | Restore rehearsals |
| Region A → Region B | Key availability, data locality, and versions | Wrong keys or residency violations | Failover tests |
| Signer → Verifier | JWKS/trust, `kid`, issuer/audience/TTL | Accepts forged tokens or causes outage | Old/new/unknown key tests |
| Partner → Webhook | Per-partner HMAC keys, replay defense | Forges another partner's messages | Rotation/replay tests |

### 24.2. Performance and Cost Tradeoffs

| Choice | Benefit | Cost / Risk to Manage |
|---|---|---|
| KEK per tenant | Clear key lifecycle isolation | KMS key count, IAM/quotas, config drift |
| KEK per cell + DEK per object | Balances cost and blast radius | Requires tight object + cell policy mapping |
| KMS unwrap per read | Minimizes DEK lifetime in memory | KMS latency/cost/throttling and availability |
| TTL-bounded DEK cache | Cuts KMS calls | RCE blast radius, invalidation, stale revocation |
| Rewrap wrapped DEKs | Minimal payload I/O; suits scheduled KEK rotation | Does not address compromised DEKs or stolen old copies |
| Re-encrypt entire payload | Rotates DEK/algorithm/AAD context | High I/O/CPU, plaintext migration, concurrency |
| New writes active key, old reads allowed | Low-downtime migration | Coexistence risk; requires retirement evidence |
| Immediate old-key shutdown | Minimizes compromise window | Outage/data loss if dependencies remain unaddressed |
| Asymmetric token signer | Verifiers need no private signing material | JWKS lifecycle, crypto ops, cache management |
| Key destruction for tenant data | Supports crypto-shredding per threat model | Accidental loss risk and surviving copies/escrow |

Optimizing only **cost per key operation** ignores breach impact, while creating billions of keys invites availability and recovery failures. Measure **p95/p99 latency, key usage, restore success, rotation backlog, and privilege breadth**, rather than optimizing one dimension blindly.

## 25. Testing: Proving Clean Separation and Lossless Rotation

Never claim key separation is complete because three key IDs exist, or rotation succeeded because `RotateKey` returned 200. Tests must prove:

- Valid data **still decrypts and passes integrity checks** after rotation or restore.
- Low-privilege callers **cannot use keys outside tenant/purpose or exceed allowed operations**.
- Tampered or swapped data/metadata **fails decryption under mismatched contexts**.
- Multi-version writers, readers, and workers obey contracts mid-migration.
- Legacy keys **stop handling new writes** post-switch and retire safely per policy.
- All invalid accesses/side effects are blocked with zero plaintext fallback.

### 25.1. Cryptography and IAM Test Matrix

| # | Test | Pass Criteria |
|---|---|---|
| 1 | Encrypt/decrypt document A with right DEK and AAD | Plaintext recovers cleanly; tag valid |
| 2 | Flip one byte of ciphertext | Decryption/tag verification fails; no plaintext used |
| 3 | Alter authentication tag | Integrity failure; no content returned |
| 4 | Supply document B's AAD with ciphertext A | Authentication fails; never retries other AADs |
| 5 | Change `tenant_id` in metadata to B | Cannot access/decrypt using self-asserted metadata |
| 6 | Request `kek_ref` outside namespace allowlist | Out-of-scope key blocked; no brute-force across keys |
| 7 | Attempt nonce reuse in test mode | Generator invariant catches flaw; never emits mode-violating ciphertext |
| 8 | Submit weak or unsupported algorithm identifier | Decoder rejects; no downgrade |
| 9 | Document reader A calls `Decrypt` on KEK B | Denied by IAM/KMS or service PEP per scope |
| 10 | Document writer authorized to create keys tries `Sign` JWT | Lacks signing capability |
| 11 | Auth issuer tries unwrapping document DEK | Lacks data-decryption permission |
| 12 | Rotation worker attempts modifying key policy | Runtime role cannot alter policies |
| 13 | Key administrator tries reading customer plaintext | Lacks content access per design |
| 14 | Staging workload presents production key | Rejected across environment boundaries |
| 15 | Export worker executes unauthorized Tenant B job | Zero out-of-scope KMS usage or object results |
| 16 | Partner A HMAC secret used to forge Partner B message | Verification fails with proper key scoping |
| 17 | Valid JWT with unknown/untrusted `kid` | Never loads arbitrary token-specified trust anchors |
| 18 | JWKS rotates K1→K2 and K1 tokens expire | New K2 tokens validate; K1 retired per policy |
| 19 | Signing K1 suspected compromised while cached by verifier | Trust/revocation updates per incident plan |
| 20 | Worker loses KMS access | Never switches to hardcoded keys, plaintext mode, or admin roles |

### 25.2. Rotation, Storage, and Recovery Matrix

| # | Test | Pass Criteria |
|---|---|---|
| 21 | New writes after v7→v8 switch | All designated writers use v8, never v7 |
| 22 | Reader loads v7 ciphertext during overlap | Decrypts under valid key/context and role |
| 23 | Rewrap DEK from KEK v7 to v8 | Data decrypts cleanly; ciphertext payload unchanged per rewrap mode |
| 24 | Re-encrypt with fresh DEK | Ciphertext/tag/nonce/metadata updated; plaintext and invariants preserved |
| 25 | Rewrap job executes twice | No double-migration metadata corruption; idempotent |
| 26 | Two workers concurrently rewrap one object | Version guard blocks stale overwrite |
| 27 | User updates document mid-re-encryption | Updates preserved; old ciphertext never paired with new metadata |
| 28 | KMS times out between rewrap and metadata commit | Record remains decryptable or cleanly recoverable; safe retry |
| 29 | Object holds corrupt wrapped DEK | Object quarantined, job reports failure, integrity never skipped |
| 30 | Key v7 disabled before migration finishes | Tests detect dependency; rotation never marked DONE |
| 31 | Restore legacy backup holding old DEK version | Restores cleanly under restore rights without widening ACLs |
| 32 | Object version history still references v7 | Catalog tracks versions; retention/retirement valid |
| 33 | Multi-region failover before v8 propagates | Fails cleanly; never switches to arbitrary key or plaintext |
| 34 | Rotation worker credentials revoked mid-job | Cannot continue out-of-policy operations |
| 35 | Inspect KMS audit exports/logs | Zero raw keys, DEKs, plaintext, or session tokens |
| 36 | Approved-scope crypto-erasure test | No stray key/data copies outside policy; retained data intact |
| 37 | Restore after tenant offboarding | Stale grants/sessions stay inactive per current policy |
| 38 | Key alias repointed while stored version unchanged | Readers select exact material without misreading objects |
| 39 | Unsupported legacy format data | Never decrypted in unapproved weak modes |
| 40 | Workload issues new valid operation | Encrypts/decrypts under exact key/resource with audit |

**Never destroy real production keys or leak real private keys for testing.** Use dedicated test keys/datasets, isolated accounts/roles, controlled backups, simulated KMS errors, and production-like approvals. Cutting KMS rights on live assets during testing can trigger outages or data loss.

### 25.3. Concurrent Rewrap Test Specification

```text
TEST: rewrap-keeps-data-readable-and-avoids-stale-overwrite
Given:
  Object D, tenant A, content_version=13, crypto_version=4.
  Ciphertext C13 is AEAD-encrypted by DEK_1.
  DEK_1 is wrapped under KEK_v7.
  Tenant A activated KEK_v8; v7 decrypt remains enabled for the job.
When:
  1. Rotation worker reads metadata crypto_version=4.
  2. Another writer updates D or rewraps first, committing a new version.
  3. Worker attempts rewrap DEK_1 v7->v8 and conditional update version=4.
Then:
  - Conditional update refuses to overwrite the newer version.
  - Worker reloads/skips/retries cleanly.
  - D always retains a consistent wrapped DEK + keyRef + context pair.
  - Authorized readers decrypt current content with valid AAD.
  - Unauthorized readers or Tenant B cannot decrypt D.
Evidence:
  - Object metadata/version, encryption tags,
    KMS operation audit, DB rows, rotation job state,
    key policies, API authorization logs.
PASS:
  - No data loss, no plaintext fallback, no cross-tenant side effects.
```

### 25.4. Key-Compromise Incident Test

```text
TEST: revoked-service-credential-does-not-become-key-admin
Given:
  Worker W holds job-scoped data-key decryption rights in cell A.
  W's token/credential is flagged compromised.
When:
  - Attempt KMS calls using the revoked credential.
  - Attempt key-policy updates or Tenant B decryption using W's role.
Expected:
  - Out-of-scope or post-revocation calls are denied per contract.
  - No new IAM grants, key exports, or Tenant B plaintext.
  - No fallback to `global-service-key`.
  - Audit records principal, key reference, reason code; zero secrets.
  - Other valid jobs proceed using uncompromised identities/plans.
```

### 25.5. Restore Tests Are a Precondition for Key Retirement

Before marking `v7 retired`, test backups/archives across actual retention windows, including old object versions and DR regions. A query showing "zero old keys in live database" is **insufficient** if backups still depend on v7. Only then execute approved disable/delete workflows with rollback or recovery evidence. For **compromised keys**, retention decisions must prioritize containment rather than keeping keys alive blindly for restores.

## 26. Illustrative ADR: Key Separation and Rotation Strategy

**Context:** Document SaaS used one `MASTER_SECRET` across tokens, object encryption, and backups; workers held broad decryption rights. Customers demand bounded cross-tenant blast radius, scheduled rotation, and KEK-incident handling without losing retained data.

| ADR Section | Content |
|---|---|
| **Title** | Separate key purposes and apply versioned envelope encryption |
| **Assets** | Customer documents, wrapped DEKs, KEKs, token signing keys, backups, API keys |
| **Threat model** | Worker RCE, exposed storage snapshots, IAM admin abuse, metadata tampering, KMS outages, botched rotations |
| **Invariants** | Key compromise in scope A/purpose P never opens all tenants/purposes; no plaintext fallback; no loss of retained data |
| **Option A** | Keep single `MASTER_SECRET`, prefix keys in code, rotate variable on schedule |
| **Option B** | Independent keys per purpose/environment and tenant/cell, per-object DEKs, KMS KEKs, resource PEP, separate signer/backup policies |
| **Option C** | Immediate BYOK/HYOK or per-object customer-controlled keys everywhere |
| **Illustrative decision** | Select Option B as baseline; evaluate C when customer requirements, threat model, and operational readiness justify |
| **Rationale** | Cuts unsafe reuse, bounds KMS permissions, enables scoped rotation and versioned recovery |
| **Key boundaries** | Dedicated token signing; per-partner webhook HMAC; tenant/cell document KEKs; dedicated backup KEKs; no key-admin rights on runtimes |
| **Crypto format** | Approved AEAD, mode-safe nonces, tenant/resource/purpose AAD, integrity-protected key ID/version and wrapped DEK |
| **Rotation** | New writes use new key; bounded overlap for old reads; rewrap for scheduled KEK rotation; re-encrypt on DEK/format changes or incidents |
| **Revocation** | Revoke key-usage grants/sessions; move old keys to decrypt-only/disabled per policy; never auto-re-enable on error |
| **Recovery** | Backup inventory, encrypted data + metadata restore drills, retention-aligned key versions, separate DR roles |
| **IAM / SoD** | Key admins lack default content reads; runtime roles cannot edit key policies; deletions require approvals |
| **Failure policy** | KMS timeouts, unknown keys, bad tags, wrong AAD, or authz denials never yield protected plaintext |
| **Migration** | Key/object catalog, conditional metadata updates, checkpoints/idempotency, progress metrics, legacy-version tracking |
| **Tradeoffs** | KMS call overhead, per-tenant key costs, metadata/versioning, latency, cache risk, migration I/O, restore complexity |
| **Evidence** | Cross-tenant key usage, purpose isolation, rewrap/re-encrypt, AAD tampering, stale writes, restores, signer rollovers |
| **Residual risks** | Super-privileged key admins, compromised decrypt-authorized processes, DEK caches, root compromise, legacy copies, policy bugs |
| **Owners** | Security architecture, PKI/KMS, document domain, data/storage, IAM, SRE/DR, and compliance |
| **Review triggers** | Higher tenant isolation needs, BYOK demands, retention changes, KMS provider/region shifts, key compromises, or rotation failures |

### 26.1. Why "Multiple Key Names from One Secret Variable" Fails

If keys are derived via concatenation or ad-hoc hashing from a single `MASTER_SECRET` deployed to every process, worker RCE exposes the root and yields every key. Standardized HKDF purpose separation adds cryptographic hygiene within protocols, yet **creates no inter-process isolation** when the root is widely distributed. Option B enforces both **key custody and usage privileges**.

### 26.2. Why Not Per-Object KMS Keys Immediately?

Dedicated KMS keys for every object complicate policies, quotas, rotations, and recovery beyond the security gain in many workloads. Per-object DEKs wrapped under scoped KEKs fit most cases well; objects with exceptional sensitivity or customer-controlled key mandates can still adopt dedicated keys.

### 26.3. Phased Transition Plan

```text
Phase 1: Classify data, discover secrets, key uses, owners, dependencies.
Phase 2: Separate token signer, webhook MAC, backup and document purposes.
Phase 3: Introduce KMS/IAM and versioned envelope-encryption metadata.
Phase 4: New writes use DEKs + KEKs; protect readers with dual-version support.
Phase 5: Migrate old ciphertext via approved decrypt-and-reencrypt.
Phase 6: Test restore, old token/webhook compatibility and multi-region DR.
Phase 7: Remove shared MASTER_SECRET from workloads and old credentials.
Phase 8: Retire old material after dependency and incident-risk assessment.
```

For legacy data encrypted directly under a `MASTER_SECRET`, **DEK rewrapping cannot replace re-encryption** if no separate DEKs existed. Run a controlled migration decrypting legacy blobs in an approved environment, generating fresh DEKs/metadata, re-encrypting, verifying integrity, and retiring legacy material per retention.

## 27. Practice Exercise: Designing Key Separation and Rotation for a Data Platform

Consider a multi-tenant transaction analytics platform serving three tenants:

```text
Browser -> Gateway -> Analytics API -> Shared Metadata DB
                                 |
                                 +-> Object Storage: encrypted datasets
                                 +-> Search/Vector Index
                                 +-> Job Queue -> Export Worker -> Result Bucket
                                 +-> KMS/Secret Service

Partner Webhook -> Ingestion Service
Identity Provider -> JWT Signing Service
Operator / CI-CD -> IAM / KMS / Policy / Deployment
Backup Service -> Archive + DR Region
```

Current state:

1. One `MASTER_SECRET` sits in configs for the API, worker, webhook service, and auth signer.
2. Documents and exports are encrypted directly under that same key; no DEKs, no stored key version on objects.
3. Tenants A and B share a bucket; object key prefixes use client-supplied tenant IDs.
4. Report worker holds `kms:Decrypt` on all keys and can edit KMS policies.
5. JWTs include `kid`, yet the verifier fetches keys from a URL inside the token header.
6. Partner webhooks A and B share the same HMAC key with no timestamp/nonce anti-replay.
7. Metadata contains `tenant_id`, and an endpoint allows `PATCH` on that field.
8. Encryptor uses AES-GCM with an in-memory counter nonce that resets to 0 on restart.
9. A new KMS KEK was provisioned, yet the team only flipped an alias and declared all objects "rotated."
10. Rotation worker loads v7 objects and blind-saves metadata; concurrent user updates cause key-version mismatches.
11. Legacy backups still hold ciphertexts under the master key; no restore rehearsals have run.
12. Export keys can appear in debug logs; exported objects are served via long-lived signed URLs.
13. On KMS timeout, workers fall back to plaintext exports "to avoid missing SLAs."
14. Support agents can read any tenant's data via export jobs because the network is internal.
15. KMS audits record only key IDs, lacking workload principal/operation correlation.
16. CI/CD roles can grant IAM, edit key policies, disable auditing, and delete production keys unreviewed.

### 27.1. Analysis Tasks

1. **Classify assets and key purposes:** Separate document encryption, result exports, backups, JWT signing, webhook MACs, TLS/mTLS credentials, and audit integrity.
2. **Identify trust boundaries:** Browser/API, worker, KMS, object storage, IdP, partner webhooks, backup/DR, and control plane.
3. **Design key scopes:** Choose per-tenant vs. per-cell KEKs, per-object/batch DEKs, prod/staging separation, and backup isolation; explain tradeoffs.
4. **Design data records:** Specify `keyRef`/version, wrapped DEK, AEAD nonce, tag, AAD schema, and trusted resource metadata.
5. **Fix nonce lifecycles:** Prevent reuse under the same key across multiple writers, restarts, and retries.
6. **Fix authorization:** Define which principals/users/workers decrypt which datasets, issue grants, and rotate keys.
7. **Select legacy migration:** Explain why `MASTER_SECRET`-encrypted data needs direct decrypt-and-reencrypt, batched rollouts, and safe rollback.
8. **Select standard rotation:** For envelope-encrypted data, distinguish KEK rewrap, DEK re-encrypt, and signer/webhook rollovers.
9. **Design concurrency:** Specify crypto metadata version guards, idempotent rotation jobs, and crash resumption.
10. **Handle backups:** Inventory legacy key refs, restore rehearsals, DR permissions, and pre-retirement retention checks.
11. **Design incident response:** If `MASTER_SECRET` leaks, plan rotation across token trust, webhook MACs, data encryption, worker/CI-CD credentials, and copy audits.
12. **Design key IAM/SoD:** Prevent workers from editing policies and key admins from routinely decrypting customer data.
13. **Replace fail-open paths:** Handle KMS timeouts, unknown keys, and tag mismatches without emitting plaintext.
14. **Design observability:** Track writers still using old keys, KMS denials, rotation backlogs, corrupt objects, restore success, and policy drift.
15. **Write tests:** At least 10 negative and 5 positive tests covering wrong tenant/purpose, nonce reuse, key ID injection, stale rewrap, backup restore, signer rollover, and KMS timeout.
16. **Write an ADR:** Compare single master key, purpose separation + envelope encryption, and per-tenant BYOK with lossless migration.

### 27.2. Solution Framework

| Issue | Remediation Direction |
|---|---|
| Single `MASTER_SECRET` across protocols | Independent keys per purpose; separate material and IAM across signer/webhook/data/backup |
| Missing DEKs on legacy data | Migrate via authorized decryption and AEAD re-encryption with new DEKs wrapped by scoped KEKs |
| Client-selected tenant keys | Resolve owner/tenant from authoritative metadata + PEP before selecting keys |
| Worker global decrypt / policy admin | Runtime role limited to job/cell key usage; control-plane roles separated and reviewed |
| Nonce reset on restart | Replace with mode-compliant unique generators/coordinators; test collisions and failover |
| Alias changed while data stayed old | Store explicit key versions; track old refs; rewrap or re-encrypt actual material |
| Blind-saving metadata | Conditional updates keyed by object/tenant/cryptoVersion, checkpoints, and idempotency |
| Backups under old keys | Inventory and restore-test before retirement; incident containment differs from scheduled rotation |
| JWKS `kid` injection | Verifier selects exclusively from trusted store matching valid issuer/audience and allowed algorithms |
| Shared webhook secret | Split secrets per partner, bound overlaps, add timestamp/message-ID anti-replay |
| KMS timeout → plaintext | Block protected actions, apply safe retries/backpressure, never downgrade |
| Support reading any tenant | Enforce workload identity and ticket/tenant/resource AuthZ independent of decryption rights |
| IAM admin self-granting access | Least privilege, separation of duties, approvals, monitoring, and control-plane auditing |

### 27.3. Example Redesigned Key Policy Table

```text
Role document-api-prod-cell1:
  may generate/wrap for approved document KEK in cell1
  may decrypt only through authorized document use cases
  cannot sign JWT or manage key policy

Role export-worker-prod-cell1:
  may unwrap permitted document/result keys under bounded job scope
  cannot read unrelated cell data or create IAM grants

Role auth-issuer-prod:
  may sign tokens with auth signing key, not decrypt customer documents

Role backup-restorer:
  may restore approved archives through separately audited workflow
  cannot bypass customer data authorization casually

Role key-admin:
  may request/approve rotation and policy changes according to SoD
  cannot routinely obtain plaintext document content
```

**Note:** These policies are **logical contracts**; a KMS may have no awareness of business `job scope`. The application PEP and workload roles must collaborate so only approved resources reach KMS. Never write tidy policies without verifying actual **effective permissions**.

### 27.4. Advanced Questions

Suppose a worker can decrypt Tenant A's DEKs and a storage bug lets it read Tenant B's ciphertext. If A and B share the cell-1 KEK, has key separation fully protected them? **Not necessarily.** If the worker can unwrap under the shared KEK, rely on AAD/resource bindings, application PEPs, and IAM/storage segmentation. Where process-compromise isolation is mandatory, per-tenant KEKs with tenant-scoped grants or narrower cell/worker isolation further shrink blast radius.

Another scenario: all legacy wrapped DEKs have been rewrapped under a new KEK, yet an attacker holds the old KEK and an old backup ciphertext. Can you claim legacy data is now safe from that attacker? **No.** Rewrapping does not erase copies already held by the attacker; triage the compromise and address exposed copies independently.

## 28. Architecture and Operations Checklist

- [ ] Secrets and key usages are cataloged, with no shared master secret reused across unrelated protocols?
- [ ] Key ownership, purpose, algorithm, material/version, and lifecycle/retention are clearly defined?
- [ ] Encryption keys, HMAC keys, signing keys, TLS keys, and backup keys are separated per needs and trust boundaries?
- [ ] DEK, KEK, root/master key, key ID, alias, and wrapped DEK are properly distinguished?
- [ ] Key separation across tenant/cell/environment/classification has clear threat models and tradeoffs?
- [ ] Production, staging, and test never reuse key material or privileges out of policy?
- [ ] Root/KDF material is withheld from workloads needing only derived child keys?
- [ ] If HKDF/KDF is used, purpose/tenant/version labels are unambiguous and implemented via standard libraries?
- [ ] Passwords or raw password hashes are never used directly as high-entropy keys?
- [ ] Approved AEAD, mode-safe nonce uniqueness/limits, authentication tags, and safe integrity error handling are enforced?
- [ ] AAD/encryption context binds resource/tenant/purpose from trusted sources?
- [ ] KMS encryption context omits secrets/unneeded PII and is never treated as standalone AuthZ?
- [ ] `KeyRef`/algorithm/AAD schemas are versioned, allowlisted, and derived from trusted metadata?
- [ ] Client-supplied Key IDs cannot trick services into out-of-scope decryption or key probing?
- [ ] Callers are authenticated and authorized per action/resource before KMS decryption runs?
- [ ] KMS/IAM roles are bounded by principal, key resource, operation, purpose, and context?
- [ ] Key administrators and runtime key users hold separate privileges without arbitrary self-grants?
- [ ] A compromised workload cannot read all tenants' keys or mint issuer tokens?
- [ ] Plaintext DEKs live in memory for bounded scopes/lifetimes; caches enforce TTLs and invalidation?
- [ ] Logs, traces, events, queues, images, and crash dumps contain zero raw keys, DEKs, private keys, or secrets?
- [ ] Clear workflows exist to issue, activate, switch writes, decrypt/verify old keys, retire, disable, and destroy keys?
- [ ] Scheduled rotation is distinguished from compromise rotation, never keeping compromised keys unnecessarily?
- [ ] `RotateKey` or alias swaps are never misreported as data re-encryption when payloads didn't change?
- [ ] Rewrapping updates only DEK wrappers and is never claimed to rotate data DEKs or ciphertexts?
- [ ] Data re-encryption workflows exist for DEK/format/AAD changes or compromises?
- [ ] Legacy data encrypted under master secrets has dedicated decrypt-and-reencrypt migrations?
- [ ] New writes strictly use approved active keys; legacy writers are blocked from indefinite old-key usage?
- [ ] Old reads are bounded by data/incident policies with explicit TTLs and retirement criteria?
- [ ] Metadata updates use OCC/conditional writes rather than blind-saving across concurrency or retries?
- [ ] Rotation jobs are idempotent, checkpointed, report success/conflict/failure counts, and quarantine corrupt objects?
- [ ] Old keys are never disabled/destroyed based solely on live DB counts while backups/archives/versions depend on them?
- [ ] Restore rehearsals and separate recovery roles exist for retained data, including legacy formats?
- [ ] Multi-region/DR key material, identities, policies, replication, and data residency are verified?
- [ ] KMS/key-store outage recovery plans avoid plaintext emissions or privilege escalation?
- [ ] Signing key rotations define trust/JWKS versions, issuer/audience/algorithm checks, and cache lifetimes?
- [ ] On signing private-key compromise, verifiers drop trust per incident plan rather than keeping leaked keys for login convenience?
- [ ] Webhook HMAC keys are separated per partner/purpose with bounded overlaps and anti-replay?
- [ ] Cryptographic erasure accounts for key replicas, escrow, plaintext copies, backups, and retention?
- [ ] KMS policy/grant/alias changes require approvals, auditing, and drift detection?
- [ ] Zero fallbacks from `AccessDenied` → global admin, unknown key → try all keys, or bad tag → return plaintext?
- [ ] Tests cover wrong key/purpose/tenant, AAD mismatches, tag tampering, nonce lifecycles, stale rewraps, and signer rollovers?
- [ ] Tests verify real DB/object/queue/KMS/IAM state rather than merely KMS API `success` responses?
- [ ] Evidence proves live post-rotation flows, legacy reads, restores/DR, and approved key destruction?
- [ ] ADRs capture threat model, key scopes, rotation plans, ownership, performance, residual risks, and re-review triggers?

## 29. Summary: Separate to Contain Impact, Rotate to Govern Lifecycle

**Key separation** answers: *Why should one key protect only the right data, right purpose, right tenant/trust domain, and right operation type?* **Key rotation** answers: *How do we replace encryption, signing, and authentication material without losing valid data or leaving legacy access open too long?*

```text
Verified principal + resource authorization
    -> Resolve trusted tenant/purpose/data classification
    -> Select authorized KMS key/reference
    -> Generate/unwrap DEK under key usage policy
    -> AEAD encrypt/decrypt with nonce + authenticated context
    -> Store ciphertext, wrapped DEK, format/key metadata version
    -> Rotate new writes and migrate old material safely
    -> Verify restore, revocation, logs, data copies, residual risks
```

To apply effectively:

1. **Never reuse one shared secret across encryption, HMAC, token signing, backups, and workload authentication** merely for convenience.
2. **Never just rename keys.** Distinguish key aliases, material versions, rewrapping, re-encryption, and old-key acceptance bounds.
3. **Never equate encryption with authorization.** KMS keys may stay physically secure while a `Decrypt`-authorized service gets abused via overly broad PEPs or IAM.
4. **Never delete keys on instinct.** Backups, archives, object versions, data retention, and DR may depend on old keys; compromises may demand faster cutoff than scheduled plans.
5. **Never assume rotation undoes leaks.** Attackers holding stolen keys, ciphertexts, or plaintext retain what they took even after new keys issue.
6. **Measure real outcomes:** zero cross-tenant leaks, zero plaintext fallbacks, zero data loss post-migration, zero legacy writers lingering past cutoff, and verified restores under approved permissions.

Secure design principles reinforce each other: **least privilege** bounds KMS/IAM operations; **secure defaults** block decryption when provenance/metadata/permissions are missing; **defense in depth** pairs application PEPs, KMS, AEAD, isolation, and audits; **fail secure** blocks plaintext fallbacks on KMS errors; **separation of duties** guards key control planes; and **attack surface reduction** shrinks where plaintext keys, secret copies, and wildcard grants live.

**Key takeaway:** *Key separation* **bounds blast radius when a key, service, or trust domain is compromised**; *key rotation* **replaces material/versions and revokes usage along a controlled lifecycle**. Both principles protect data only when key material, usage rights, ciphertexts, metadata, legacy versions, backups, and recovery workflows stay aligned. **Purpose separation, bounded privileges, version governance, and tested restores** are far stronger evidence than a "Rotate" button or an "Encryption enabled" badge on a dashboard.
